"""Build the anonymous manuscript with pdfLaTeX and BibTeX in a temporary directory."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parent
LATEX = [
    "pdflatex", "-no-shell-escape", "-file-line-error", "-interaction=nonstopmode",
    "-halt-on-error", "main.tex",
]


def run(command: list[str], directory: Path) -> None:
    try:
        process = subprocess.run(command, cwd=directory, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, errors="replace")
    except FileNotFoundError:
        raise SystemExit(f"Missing {command[0]}. Install a full TeX Live distribution.") from None
    if process.returncode:
        tail = "\n".join(process.stdout.splitlines()[-40:])
        raise SystemExit(f"{command[0]} failed.\n{tail}")


def build(output: Path) -> None:
    output = output.expanduser().resolve()
    if output.suffix.lower() != ".pdf" or (SOURCE / "sections") in output.parents:
        raise SystemExit("Choose a PDF output path outside the source sections.")
    with tempfile.TemporaryDirectory() as path:
        work = Path(path)
        for filename in ("main.tex", "numbers.tex", "refs.bib"):
            shutil.copyfile(SOURCE / filename, work / filename)
        for item in (SOURCE / "sections").rglob("*"):
            if item.is_file() and item.suffix in {".tex", ".pdf", ".png"}:
                target = work / item.relative_to(SOURCE)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(item, target)
        run(LATEX, work)
        run(["bibtex", "main"], work)
        for _ in range(3):
            run(LATEX, work)
        log = (work / "main.log").read_text(errors="replace")
        failures = re.findall(
            r"^.*(?:undefined (?:references|citations)|multiply defined|"
            r"Rerun to get|Overfull .[hv]box|destination with the same identifier).*$",
            log, flags=re.MULTILINE | re.IGNORECASE,
        )
        if failures:
            raise SystemExit("\n".join(failures))
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / "main.pdf", output)
    print(f"Wrote {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SOURCE.parent / "manuscript.pdf",
                        help="Output PDF (default ../manuscript.pdf relative to this script)")
    build(parser.parse_args().output)
