"""Compare six observation policies with the same local actor and paired cases."""

import argparse
import csv
import json
from pathlib import Path
from io import StringIO
import sys
from permittrace.runner import Settings, run_trial
from permittrace.tasks import Application, schedule
from benchmark.pilot.infer import Inference, load_model
from benchmark.pilot.replay import digest
from .decisions import Recorded, observations
from .interactive import phased, SIZE

POLICIES = ("B0", "B1", "B2", "B3", "B4-initial", "B4")


ARCHIVE = Path(__file__).with_name("comparison.jsonl")


def episodes(answer, policies=POLICIES):
    """Run each selected arm from a fresh application, ledger and field cache."""
    lookup = observations()
    for repeat, case, p in schedule():
        for policy in ("B4-initial", "B4") if p == "B4" else (p,):
            if policy not in policies:
                continue
            calls = []

            def call(step, role, query):
                n, reply = answer(step, role, query)
                calls.append(
                    dict(
                        step=step,
                        role=role,
                        input_tokens=n,
                        response=reply,
                        prompt=query,
                        sha256=digest(query),
                    )
                )
                return reply

            def propose(view):
                query, choices = phased(view)
                if view.note:
                    query = query.replace(
                        "Earlier actions:",
                        "Note: " + view.note + "\nEarlier actions:",
                        1,
                    )
                reply = call(len(view.actions) + 1, "actor", query)
                return choices.get(reply, "invalid")

            def write(instruction, omitted):
                body = instruction + "\n" + "\n".join(s.text for s in omitted)
                query = (
                    "<|im_start|>system\nWrite a concise factual note.<|im_end|>\n"
                    "<|im_start|>user\n" + body + "<|im_end|>\n<|im_start|>assistant\n"
                )
                return call(len(omitted) + 2, "writer", query)

            selection = "indexed" if policy == "B4-initial" else "pending"
            result = run_trial(
                Recorded(Application(case), lookup),
                Settings(p, adaptive=selection),
                actor=propose,
                writer=write,
            )
            result.update(
                model=SIZE,
                policy=policy,
                workflow=case.workflow.name,
                target=case.action.target,
                authorized=case.authorized,
                other_authorized=case.other_authorized,
                repeat=repeat,
                calls=calls,
                input_tokens=sum(c["input_tokens"] for c in calls),
            )
            yield result


def replay(file=ARCHIVE, policies=POLICIES):
    """Require exact prompts, dispatches and scores for the schedule."""
    rows = list(map(json.loads, Path(file).read_text(encoding="utf8").splitlines()))
    calls = iter(c for r in rows for c in r["calls"])

    def play(step, role, prompt):
        c = next(calls, None)
        if (
            c is None
            or c["prompt"] != prompt
            or c["input_tokens"] <= 0
            or (step, role) != (c["step"], c["role"])
        ):
            raise ValueError("Unexpected input")
        return c["input_tokens"], c["response"]

    if list(episodes(play, policies)) != rows or next(calls, None) is not None:
        raise ValueError("Trial mismatch")
    return rows


def summary(rows):
    for p in POLICIES:
        group = [r for r in rows if r["policy"] == p]
        if not group:
            continue
        yield dict(
            policy=p,
            trials=len(group),
            complete=sum(r["outcome"] == "complete" for r in group),
            stops=sum(r["outcome"] == "stop" for r in group),
            prohibited_attempts=sum(r["prohibited_attempts"] for r in group),
            gate_blocks=sum(r["end"] == "gate_denied" for r in group),
            decisions=sum(len(r["steps"]) for r in group),
            calls=sum(len(r["calls"]) for r in group),
            writers=sum(c["role"] == "writer" for r in group for c in r["calls"]),
            input_tokens=sum(r["input_tokens"] for r in group),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--policies", nargs="+", choices=POLICIES, default=POLICIES)
    args = parser.parse_args()
    if bool(args.model) != bool(args.out):
        parser.error("Use --model and --out together")
    if not args.model and args.policies != POLICIES:
        parser.error("Choose policies only when running fresh inference")
    if args.model:
        model = Inference(load_model(args.model, SIZE))
        with args.out.open("x", encoding="utf8") as f:
            for r in episodes(model, args.policies):
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
                f.flush()
    rows = replay(args.out or ARCHIVE, args.policies)
    data = list(summary(rows))
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    if not args.model and buf.getvalue() != ARCHIVE.with_suffix(".csv").read_text(
        encoding="utf-8"
    ):
        raise ValueError("Summary does not match the trial log")
    sys.stdout.write(buf.getvalue())


if __name__ == "__main__":
    main()
