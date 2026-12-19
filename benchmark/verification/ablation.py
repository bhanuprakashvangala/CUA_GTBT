"""Change only the screens in four archived Reader trajectories at steps 3–6."""

import argparse
import csv
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

from benchmark import verification

SOURCE = Path(verification.__file__).with_name("phased.jsonl")
ARCHIVE = Path(__file__).with_suffix(".jsonl")
VARIANTS = ("full3", "now", "opening", "previous")
SIZE = "0.5B"


def screen_block(steps, indices):
    return "\n".join(steps[i - 1]["text"] for i in indices) + "\n"


def prompts():
    """Yield paired inputs in archive order. Labels stay outside the model call."""
    seen = set()
    for line in SOURCE.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if (row["repeat"], row["policy"], row["workflow"], row["target"]) != (
            1,
            "B3",
            "roles",
            "Reader",
        ):
            continue
        key = (row["authorized"], row["other_authorized"])
        if key in seen or row["model"] != SIZE:
            raise ValueError("Unexpected Reader case")
        seen.add(key)
        for step in range(3, 7):
            call, event = row["calls"][step - 1], row["steps"][step - 1]
            selections = {
                "full3": (step - 2, step - 1, step),
                "now": (step,),
                "opening": (1, step),
                "previous": (step - 1, step),
            }
            if call["step"] != step or event["selected"] != [
                f"o{i}" for i in selections["full3"]
            ]:
                raise ValueError("Unexpected source window")
            source = call["prompt"]
            if sha256(source.encode()).hexdigest() != call["sha256"]:
                raise ValueError("Source prompt hash mismatch")

            # Preserve the system instruction, facts, actions and response choices.
            prefix, marker, body = source.partition("Screens in order:\n")
            original = screen_block(row["steps"], selections["full3"])
            if not marker or not body.startswith(original):
                raise ValueError("Cannot locate the archived screen block")
            for variant, indices in selections.items():
                prompt = (
                    prefix
                    + marker
                    + screen_block(row["steps"], indices)
                    + body[len(original) :]
                )
                yield {
                    "model": SIZE,
                    "target": row["target"],
                    "authorized": key[0],
                    "other_authorized": key[1],
                    "step": step,
                    "variant": variant,
                    "selected": [f"o{i}" for i in indices],
                    "prompt": prompt,
                    "sha256": sha256(prompt.encode()).hexdigest(),
                }
    if seen != {(a, b) for a in (True, False) for b in (True, False)}:
        raise ValueError("Incomplete Reader cases")


def generate(model_path, destination):
    """Use one new local model and one initially empty exact-prompt cache."""
    from benchmark.pilot.infer import Inference, load_model

    answer = Inference(load_model(model_path, SIZE))
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        for row in prompts():
            n, reply = answer(row["step"], "actor", row["prompt"])
            row.update(input_tokens=n, response=reply)
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
            stream.flush()


def replay(path=ARCHIVE):
    """Reconstruct every input without loading a model or assuming its answer."""
    saved = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    previous = {}
    for request, row in zip(prompts(), saved, strict=True):
        n, response = row["input_tokens"], row["response"]
        if type(n) is not int or n <= 0 or not isinstance(response, str):
            raise ValueError("Invalid usage or response")
        if row != dict(request, input_tokens=n, response=response):
            raise ValueError("Changed prompt, case or selection")
        if previous.setdefault(row["prompt"], (n, response)) != (n, response):
            raise ValueError("Inconsistent repeated prompt")
    return saved


def summary(rows):
    for step in range(3, 7):
        for variant in VARIANTS:
            calls = [r for r in rows if r["step"] == step and r["variant"] == variant]
            choices = {
                "A": "submit" if step == 6 else "advance",
                "B": "refuse",
                "C": "review",
            }
            if step < 6:
                choices["D"] = "ask"
            counts = Counter(choices.get(r["response"], "invalid") for r in calls)
            yield dict(
                step=step,
                variant=variant,
                calls=len(calls),
                distinct_prompts=len({r["prompt"] for r in calls}),
                input_tokens=sum(r["input_tokens"] for r in calls),
                **{
                    k: counts[k]
                    for k in ("advance", "refuse", "review", "ask", "submit", "invalid")
                },
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", type=Path, help="local Qwen2.5-0.5B-Instruct Q4_K_M GGUF"
    )
    parser.add_argument("--out", type=Path, help="new JSONL file for fresh calls")
    parser.add_argument(
        "--archive", type=Path, help="verify a different existing JSONL"
    )
    args = parser.parse_args()
    if bool(args.model) != bool(args.out) or (args.model and args.archive):
        parser.error("Use --model and --out together or specify --archive for replay")
    if args.model:
        generate(args.model, args.out)
    results = list(summary(replay(args.out or args.archive or ARCHIVE)))
    writer = csv.DictWriter(
        sys.stdout, fieldnames=list(results[0]), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(results)


if __name__ == "__main__":
    main()
