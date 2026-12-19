#!/usr/bin/env python3
"""Render selected illustrations as single-page PDFs and PNGs."""

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
EXPORTS = HERE / "exports"
PREBUILT = HERE / "rendered"
FIGURES = {
    1: "01-crop",
    2: "02-techniques",
    3: "03-system",
    4: "04-scenarios",
    7: "07-confirmation",
    8: "08-screens",
    9: "09-method",
    10: "10-history",
    11: "11-applications",
}
PDF_EXPORTS = {1, 8, 11}


def run(command, cwd):
    """Report the useful end of a build failure without retaining logs."""
    try:
        result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
    except FileNotFoundError:
        raise SystemExit(f"{command[0]} is unavailable. See paper/illustrations/README.md.")
    if result.returncode:
        raise SystemExit("\n".join(result.stdout.splitlines()[-25:]))


def compile_pdf(number, work):
    """Typeset one TikZ source, or place the original screenshot at print width."""
    for name in ("standalone.tex", "styles.tex"):
        shutil.copyfile(SOURCE / name, work / name)
    if number == 7:
        shutil.copyfile(EXPORTS / "07-confirmation.png", work / "screen.png")
        (work / "artwork.tex").write_text(
            r"\includegraphics[width=7in]{screen.png}%", encoding="ascii")
    else:
        shutil.copyfile(SOURCE / (FIGURES[number] + ".tex"), work / "artwork.tex")
    run(["pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode",
         "standalone.tex"], work)
    return work / "standalone.pdf"


def render(number, destination, dpi, prebuilt, pdf_only):
    stem = FIGURES[number]
    with tempfile.TemporaryDirectory(dir=destination) as scratch:
        work = Path(scratch)
        if number in PDF_EXPORTS:
            pdf = EXPORTS / (stem + ".pdf")
        elif prebuilt:
            pdf = PREBUILT / (stem + ".pdf")
        else:
            pdf = compile_pdf(number, work)
        if not pdf_only:
            if number == 7:
                png = EXPORTS / (stem + ".png")
            else:
                run(["pdftoppm", "-singlefile", "-png", "-r", str(dpi),
                     str(pdf), "preview"], work)
                png = work / "preview.png"
            shutil.copyfile(png, destination / (stem + ".png"))
        shutil.copyfile(pdf, destination / (stem + ".pdf"))
    print(stem)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numbers", type=int, nargs="*", metavar="N",
                        help="Figure numbers (default 1 2 3 4 7 8 9 10 11)")
    parser.add_argument("--output", type=Path, default=Path("build/illustrations"),
                        help="Destination directory (default build/illustrations)")
    parser.add_argument("--dpi", type=int, default=240, help="PNG resolution (default 240)")
    parser.add_argument("--prebuilt", action="store_true",
                        help="Use supplied PDFs without invoking pdfLaTeX")
    parser.add_argument("--pdf-only", action="store_true",
                        help="Skip PNG rendering and the need for pdftoppm")
    args = parser.parse_args()
    invalid = set(args.numbers) - FIGURES.keys()
    if invalid:
        parser.error("Supported figures are 1–4 and 7–11.")
    if args.dpi <= 0:
        parser.error("DPI must be positive.")
    dest = args.output.resolve()
    if dest in {SOURCE, EXPORTS, PREBUILT}:
        parser.error("Choose a separate output directory to preserve the supplied files.")
    dest.mkdir(exist_ok=True, parents=True)
    for number in dict.fromkeys(args.numbers or FIGURES):
        render(number, dest, args.dpi, args.prebuilt, args.pdf_only)


if __name__ == "__main__":
    main()
