"""Check complete pilot blocks, reconstruct prompts and compare the recorded totals."""
import argparse
from collections import Counter
import csv
from io import StringIO
from itertools import product
import json
from pathlib import Path

from .replay import (ROOT, ROWS, RULES, STRATEGIES, TARGETS, digest, parse, read_logs,
                     read_ocr, replay, screens)

# SHA-256 of the original UTF-8 JSONL, one object per line with LF terminators.
# The larger model's entry covers its only complete workflow, documents.
SOURCES = {
    "0.5B": "4fefc090e0984e47579c245e03c9fef29f69744f7f5d45fdd1a24a228125ac89",
    "1.5B": "e5e95121a063e11ebe89c19de3192f0998f2d46b2ed90a1e3b7d06775f470b58",
}
OCR_DIGEST = "38339b670d8aaa5c361806b3bac95716b413f539c651fe840517382ac3527608"
SCOPE = {"0.5B": tuple(RULES), "1.5B": ("docs",)}
PAIRS = ("00", "01", "10", "11")


def validate_ocr(ocr):
    expected = set()
    for w, pair, t in product(RULES, PAIRS, range(2)):
        names = list(screens(w, pair, t))
        expected.update(names)
        facts = parse(w, ocr[names[0]])
        if "".join(str(int(facts[k][1])) for k in ROWS[w]) != pair:
            raise ValueError("OCR disagrees with the permission fixture")
        # Independently read the target field, skipping the title line.
        field = ocr[names[-1]].splitlines()[1].split(" ", 1)[-1]
        if field != TARGETS[w][t]:
            raise ValueError("OCR disagrees with the selected target")
    text = json.dumps(ocr, ensure_ascii=False, indent=2) + "\n"
    if set(ocr) != expected or digest(text) != OCR_DIGEST:
        raise ValueError("OCR file differs from the original 33 screen readings")


def summarize(trials, ocr):
    """Check provenance and coverage before aggregating any outcome."""
    validate_ocr(ocr)
    expected = [(size, w, pair, t, strategy)
                for size, workflows in SCOPE.items()
                for w, pair, t, strategy in product(workflows, PAIRS, range(2), STRATEGIES.values())]
    index = {}
    for trial in trials:
        key = (trial["size"], *trial["case"], trial["strategy"])
        if key in index:
            raise ValueError(f"duplicate pilot case {key}")
        index[key] = trial
    if set(index) != set(expected):
        raise ValueError("missing or unexpected pilot case")
    totals = {}
    cache = {}
    sources = {size: StringIO() for size in SCOPE}
    for key in expected:
        size, w, pair, t, strategy = key
        source, score = replay(index[key], ocr)
        for step, role, count, prompt, answer in source["log"]:
            if cache.setdefault((size, prompt), (count, answer)) != (count, answer):
                raise ValueError("inconsistent count or output for cached prompt")
        sources[size].write(json.dumps(source) + "\n")
        totals.setdefault((size, w, strategy), Counter()).update(score)
    for size, source in sources.items():
        if digest(source.getvalue()) != SOURCES[size]:
            raise ValueError(f"{size} replay differs from the source transcript")
    table = StringIO()
    out = csv.writer(table, lineterminator="\n")
    out.writerow(["size", "workflow", "strategy", *next(iter(totals.values()))])
    for key, row in totals.items():
        out.writerow([*key, *row.values()])
    return table.getvalue(), Counter(size for size, _ in cache)


def audit(directory=ROOT):
    summary, distinct = summarize(read_logs(directory), read_ocr(directory))
    if summary != (directory / "summary.csv").read_text(encoding="utf-8"):
        raise ValueError("summary.csv differs from the verified replay")
    return summary, distinct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT)
    parser.add_argument("--summary", action="store_true", help="also print the verified CSV")
    args = parser.parse_args()
    try:
        summary, distinct = audit(args.directory)
    except (OSError, TypeError, ValueError, KeyError, IndexError) as error:
        parser.error(str(error))
    print("Verified fixed-screen OCR pilot. Only document cases overlap across sizes.")
    rows = list(csv.DictReader(StringIO(summary)))
    for size in SCOPE:
        group = [r for r in rows if r["size"] == size]
        cases = sum(int(r["cases"]) for r in group)
        calls = sum(int(r["logical_calls"]) for r in group)
        print(f"{size}  {cases} trials  {calls} logical calls  {distinct[size]} distinct prompts")
    missing = sum(int(r["missing_record"]) for r in rows)
    print(f"Diagnostic only: {missing} invoice/role trials lacked a retrieved permission.")
    if args.summary:
        print(summary, end="")


if __name__ == "__main__":
    main()
