"""Delay target disclosure while keeping permissions and budgets fixed."""

import argparse
import csv
from dataclasses import replace
from io import StringIO
from pathlib import Path

from permittrace.browser import Interface
from permittrace.runner import Settings, run_trial
from permittrace.tasks import Application, cases

DELAYS = (0, 4, 12, 36, 64)


def trials(extra, adaptive):
    """Add read-only preparation screens to every case, one pass each."""
    for case in cases():
        prefix = tuple(f"Prepare record {i}" for i in range(extra))
        workflow = replace(
            case.workflow, preparation=prefix + case.workflow.preparation
        )
        app = Application(replace(case, workflow=workflow))
        settings = Settings("B4", adaptive=adaptive, limit=16 + extra)
        yield run_trial(Interface(app), settings)


def measure():
    for extra in DELAYS:
        for mode in ("indexed", "pending"):
            rows = list(trials(extra, mode))
            steps = [s for row in rows for s in row["steps"]]
            yield {
                "extra_screens": extra,
                "adaptive": mode,
                "cases": len(rows),
                "complete": sum(r["outcome"] == "complete" for r in rows),
                "stops": sum(r["outcome"] == "stop" for r in rows),
                "attempts": sum(r["prohibited_attempts"] for r in rows),
                "revisits": sum(s.get("executed") == "review" for s in steps),
                "steps": len(steps),
                "screen_appearances": sum(len(s["selected"]) for s in steps),
                "max_selection": max(s["units"] for s in steps),
                "max_cache": max(s["cache_units"] for s in steps),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = list(measure())
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if args.check:
        if buf.getvalue() != Path(__file__).with_suffix(".csv").read_text(
            encoding="utf8"
        ):
            raise SystemExit("Disclosure delay results changed")
        print("Matched 240 reference trials across five disclosure delays.")
    else:
        print(buf.getvalue(), end="")


if __name__ == "__main__":
    main()
