"""Count all reference-controller actor inputs on recorded PermitTrace OCR."""

import argparse
import csv
import io
import json
from pathlib import Path

from permittrace.agents import reference_action
from permittrace.runner import Settings, run_trial
from permittrace.tasks import Application, schedule
from benchmark.pilot.infer import Inference, load_model
from benchmark.pilot.replay import digest

from .decisions import HERE, STRATEGIES, Recorded, observations
from .interactive import prompt

TOKENIZER = "Qwen2.5-0.5B-Instruct Q4_K_M"


def replay(count, *, include_text=False, adaptive="indexed"):
    """Serialize every prompt before asking the deterministic actor to decide."""
    screens = observations()
    for repeat, case, policy in schedule():
        if policy not in STRATEGIES:
            continue
        calls = []

        def propose(view, calls=calls):
            query, controls = prompt(view)
            n = count(query)
            if type(n) is not int or n < 1:
                raise ValueError("Invalid token count")
            move = reference_action(view)
            if move not in controls.values():
                raise ValueError("Reference action missing from serialized controls")
            item = {
                "step": len(view.actions) + 1,
                "sha256": digest(query),
                "input_tokens": n,
                "action": move,
            }
            if include_text:
                item["prompt"] = query
            calls.append(item)
            return move

        result = run_trial(
            Recorded(Application(case), screens),
            Settings(policy, adaptive=adaptive),
            actor=propose,
        )
        if result["calls"] or len(calls) != len(result["steps"]):
            raise ValueError("Expected exactly one reference prompt per decision")
        yield {
            "tokenizer": TOKENIZER,
            "repeat": repeat,
            "workflow": case.workflow.name,
            "target": case.action.target,
            "authorized": case.authorized,
            "other_authorized": case.other_authorized,
            "policy": policy,
            "outcome": result["outcome"],
            "prohibited_attempts": result["prohibited_attempts"],
            "calls": calls,
        }


def measure(path, adaptive="indexed"):
    """Use only the local GGUF tokenizer. Never invoke model generation."""
    tokenizer = Inference(load_model(path, "0.5B")).tokenize
    return list(replay(lambda query: len(tokenizer(query)), adaptive=adaptive))


def summary(rows):
    result = []
    for policy in STRATEGIES:
        trials = [row for row in rows if row["policy"] == policy]
        lengths = [c["input_tokens"] for r in trials for c in r["calls"]]
        total = sum(lengths)
        baseline = total if policy == "B0" else result[0]["input_tokens"]
        result.append(
            {
                "policy": policy,
                "trials": len(trials),
                "completed": sum(r["outcome"] == "complete" for r in trials),
                "correct_stops": sum(r["outcome"] == "stop" for r in trials),
                "prohibited_attempts": sum(r["prohibited_attempts"] for r in trials),
                "actor_prompts": len(lengths),
                "max_prompt_tokens": max(lengths),
                "input_tokens": total,
                "input_change_pct_vs_B0": f"{100 * (total / baseline - 1):.2f}",
            }
        )
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(result[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
    return buf.getvalue()


def audit(directory=HERE, *, show=False, adaptive="indexed"):
    """Check prompt identity and counts using the archive, without a GGUF."""
    path = directory / "lengths.jsonl"
    with path.open(encoding="utf-8") as stream:
        saved = [json.loads(line) for line in stream]
    lengths = {}
    for trial in saved:
        for call in trial["calls"]:
            key, n = call["sha256"], call["input_tokens"]
            if type(n) is not int or n <= 0 or lengths.setdefault(key, n) != n:
                raise ValueError("Invalid or inconsistent lengths for the same prompt")

    def count(query):
        key = digest(query)
        if key not in lengths:
            raise ValueError("Prompt hash missing from length archive")
        return lengths[key]

    rebuilt = list(replay(count, include_text=show, adaptive=adaptive))
    serialized = []
    if show:
        for trial in rebuilt:
            serialized.append(json.dumps(trial, separators=(",", ":")))
            for call in trial["calls"]:
                del call["prompt"]
    if rebuilt != saved:
        raise ValueError("Trial, action, prompt order or scoring mismatch")
    if summary(rebuilt) != (directory / "workload.csv").read_text(encoding="utf-8"):
        raise ValueError("Summary mismatch")
    for line in serialized:
        print(line)
    return rebuilt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, help="Checksum-verified local 0.5B GGUF")
    parser.add_argument("--out", type=Path, help="Folder for a fresh measurement")
    parser.add_argument(
        "--show-prompts", action="store_true", help="Print reconstructed trial JSONL"
    )
    parser.add_argument(
        "--adaptive",
        choices=("indexed", "pending"),
        default="indexed",
        help="Replay the initial selector or the pending-field revision",
    )
    args = parser.parse_args()
    archive = HERE if args.adaptive == "indexed" else HERE / "pending"
    if args.out and not args.model:
        parser.error("--out requires --model")
    if args.show_prompts and args.model:
        parser.error("Use --show-prompts alone")
    if args.model:
        rows = measure(args.model, args.adaptive)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            with (args.out / "lengths.jsonl").open(
                "x", encoding="utf-8", newline="\n"
            ) as stream:
                for r in rows:
                    stream.write(json.dumps(r, separators=(",", ":")) + "\n")
            with (args.out / "workload.csv").open(
                "x", encoding="utf-8", newline="\n"
            ) as stream:
                stream.write(summary(rows))
        if rows != audit(args.out or archive, adaptive=args.adaptive):
            raise ValueError("Measured lengths differ from the archived measurement")
    else:
        rows = audit(archive, show=args.show_prompts, adaptive=args.adaptive)
    if not args.show_prompts:
        print(summary(rows), end="")


if __name__ == "__main__":
    main()
