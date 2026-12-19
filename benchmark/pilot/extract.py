"""Convert the original synthetic OCR pilot JSONL to portable, verified call records."""
import argparse
import json
from pathlib import Path

from .audit import SOURCES, summarize
from .replay import STRATEGIES, digest

# The interrupted run has three additional invoice trials. No other trailing
# records are accepted. The released 40-document block can also be used alone.
INTERRUPTED = "23724829d9890cb393f8daed6e131d26693409108875d765fd647d0331432af0"


def convert(size, text):
    if size == "1.5B" and digest(text) == INTERRUPTED:
        text = "".join(text.splitlines(keepends=True)[:40])
    if digest(text) != SOURCES[size]:
        raise ValueError(f"unrecognized {size} pilot source")
    for line in text.splitlines():
        record = json.loads(line)
        calls = [
            {"step": step, "role": role, "input_tokens": n, "sha256": digest(prompt),
             "output": output}
            for step, role, n, prompt, output in record["log"]
        ]
        yield {"size": size, "case": record["case"],
               "strategy": STRATEGIES[record["policy"]], "calls": calls}


def extract(small, large, ocr_path, destination):
    data = []
    for size, path in (("0.5B", small), ("1.5B", large)):
        data.extend(convert(size, path.read_text(encoding="utf-8")))
    ocr = json.loads(ocr_path.read_text(encoding="utf-8"))
    table, _ = summarize(data, ocr)
    destination.mkdir(parents=True, exist_ok=False)
    lines = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in data)
    (destination / "trials.jsonl").write_bytes(lines.encode("utf-8"))
    (destination / "summary.csv").write_bytes(table.encode("utf-8"))
    text = json.dumps(ocr, ensure_ascii=False, indent=2) + "\n"
    (destination / "ocr.json").write_bytes(text.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("small", "large", "ocr", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    try:
        extract(args.small, args.large, args.ocr, args.out)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print("Verified and exported 160 fixed-screen pilot trials.")


if __name__ == "__main__":
    main()
