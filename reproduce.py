"""Run the review checks from a source checkout. No API credentials required."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "benchmark/logs"
os.environ["PYTHONPATH"] = os.pathsep.join(
    [str(ROOT / "src"), str(ROOT / "benchmark"), os.getenv("PYTHONPATH", "")]
)


def run(*args):
    subprocess.run([sys.executable, "-B", *args], cwd=ROOT, check=True)


def identical(a, b):
    if a.read_bytes().replace(b"\r\n", b"\n") != b.read_bytes().replace(b"\r\n", b"\n"):
        raise ValueError(f"Reproduced output differs from {a.name}")


def without_images(row):
    """Browser builds and host fonts can change pixels, not these decisions."""
    for step in row["steps"]:
        step.pop("image", None)
    return row


def verify_trials(fresh):
    """Check archived pixels, every interaction and the scored CSV independently."""
    identical(LOGS / "trials.csv", fresh / "trials.csv")
    saved = (LOGS / "events.jsonl").read_text(encoding="utf8").splitlines()
    actual = (fresh / "events.jsonl").read_text(encoding="utf8").splitlines()
    expected = json.loads((LOGS / "manifest.json").read_text(encoding="utf8"))
    manifest = json.loads((fresh / "manifest.json").read_text(encoding="utf8"))
    for key in (
        "configuration",
        "scheduled",
        "controller",
        "seed",
        "passes",
        "workflow",
        "max_trials",
    ):
        if expected[key] != manifest[key]:
            raise ValueError(f"Incompatible manifest field {key}")
    if len(saved) != expected["scheduled"] or len(saved) != len(actual):
        raise ValueError("Incomplete episode archive")
    hashes = {
        p.stem
        for p in (LOGS / "screens").glob("*.png")
        if sha256(p.read_bytes()).hexdigest() == p.stem
    }
    by_policy = Counter()
    for i, (record, output) in enumerate(zip(saved, actual, strict=True), 1):
        row = json.loads(record)
        if any(s.get("image") not in hashes for s in row["steps"]):
            raise ValueError(f"Missing or changed screenshot in trial {i}")
        if without_images(row) != without_images(json.loads(output)):
            raise ValueError(f"Changed trace at trial {i}")
        by_policy[row["policy"]] += len(row["steps"])
    print(
        f"Matched {len(saved)} controller trials, {sum(by_policy.values())} steps and {len(hashes)} unique screens."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--figures",
        action="store_true",
        help="Regenerate result and budget plots using Matplotlib",
    )
    p.add_argument(
        "--browser",
        action="store_true",
        help="Use Chromium instead of the in-memory UI",
    )
    p.add_argument("--output", type=Path, help="Keep new results in a fresh directory")
    args = p.parse_args()
    run("-m", "unittest", "discover", "-s", "tests", "-q")
    run("-m", "examples.report")
    run("-m", "examples.delayed_target")
    run("-m", "benchmark.verification.workload", "--adaptive", "pending")
    run("-m", "benchmark.verification.ablation")
    run("-m", "benchmark.experiments.delay", "--check")
    run("-m", "benchmark.verification.compare")
    for mode in ("indexed", "pending"):
        run("-m", "benchmark.experiments.sweep", "--adaptive", mode, "--check")
    run("-m", "paper.theory.check")
    run("-m", "benchmark.pilot.audit")
    run("-m", "paper.analysis.appendix")
    run("-m", "paper.exploration.check")
    run("-m", "benchmark.verification.workload")
    run("-m", "benchmark.verification.decisions")
    run("-m", "benchmark.verification.interactive")
    run("-m", "benchmark.verification.interactive", "--phased")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        if args.output:
            out = args.output.resolve()
            out.mkdir(parents=True, exist_ok=False)
        reports = out / "results"
        run(
            "-m",
            "paper.analysis.reproduce",
            "--output",
            str(reports),
            *([] if args.figures else ["--tables-only"]),
        )
        for name in ["assignments.csv", "table-1.csv", "table-1.tex", "frontier.csv"]:
            identical(ROOT / "paper/figures" / name, reports / name)
        if args.figures:
            run("-m", "benchmark.experiments.plot", "--output", str(reports))
            run(
                "-m",
                "benchmark.experiments.plot",
                "--adaptive",
                "pending",
                "--output",
                str(reports),
            )
            run(
                "-m",
                "paper.figures.plot_comparison",
                "--input",
                "benchmark/verification/comparison.jsonl",
                "--output",
                str(reports),
                "--require-complete",
            )
            for name in [
                "fig-execution",
                "fig-cost-frontier",
                "budgets",
                "budgets-pending",
                "fig-comparison",
            ]:
                for ext in [".pdf", ".png"]:
                    path = reports / (name + ext)
                    if not path.is_file() or path.stat().st_size < 1000:
                        raise ValueError(f"Incomplete plot {path.name}")
                    same = (
                        path.read_bytes()
                        == (
                            ROOT
                            / (
                                "benchmark/experiments"
                                if name.startswith("budgets")
                                else "paper/figures"
                            )
                            / path.name
                        ).read_bytes()
                    )
                    print(
                        path.name,
                        "byte match"
                        if same
                        else "rendering differs; check fonts and plotting versions",
                    )
        fresh = out / "run"
        run(
            "-m",
            "permittrace",
            "--mode",
            "dom" if args.browser else "memory",
            "--output",
            str(fresh),
        )
        verify_trials(fresh)
        print("All offline checks passed.")


if __name__ == "__main__":
    main()
