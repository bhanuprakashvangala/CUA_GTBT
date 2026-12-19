"""Command-line runner. Default runs are fully local and require no dependencies."""

import argparse
import csv
import json
import platform
import re
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from .adapters import ScreenshotAgent, load_factory
from .browser import COORDINATES, interface, renderer
from .models import make_model
from .runner import Settings, run_trial
from .tasks import POLICIES, SEED, WORKFLOWS, Application, schedule


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", required=True, type=Path, help="New output directory"
    )
    parser.add_argument("--mode", choices=("memory", "dom", "ocr"), default="memory")
    parser.add_argument("--workflow", choices=tuple(WORKFLOWS))
    parser.add_argument(
        "--policies", choices=POLICIES, nargs="+", default=list(POLICIES)
    )
    parser.add_argument("--passes", type=int, choices=(1, 2), default=2)
    parser.add_argument("--max-trials", type=int)
    parser.add_argument("--limit", type=int, default=16)
    parser.add_argument("--budget", type=int, default=576)
    parser.add_argument("--cache-budget", type=int, default=3072)
    parser.add_argument("--image-cost", type=int, default=256)
    parser.add_argument("--seed", default=SEED)
    parser.add_argument(
        "--provider",
        choices=("reference", "compatible", "bedrock"),
        default="reference",
    )
    parser.add_argument(
        "--model-id", help="Provider deployment identifier. Never written to logs."
    )
    parser.add_argument("--label", help="Public label for the model")
    parser.add_argument(
        "--coordinates",
        choices=COORDINATES,
        help="Request screenshot clicks from a live provider (default: named controls)",
    )
    custom = parser.add_mutually_exclusive_group()
    custom.add_argument(
        "--agent", metavar="MODULE:FACTORY", help="Trusted screenshot adapter"
    )
    custom.add_argument(
        "--actor", metavar="MODULE:FACTORY", help="Trusted text decision callback"
    )
    parser.add_argument("--save-screens", action="store_true")
    args = parser.parse_args()
    if args.agent or args.actor:
        if args.provider != "reference" or args.model_id:
            parser.error("Choose a custom adapter or a built-in provider")
        if args.agent and args.mode == "memory":
            parser.error("A screenshot adapter needs --mode dom or ocr")
        if args.actor and args.coordinates:
            parser.error("A text actor returns named controls")
    elif args.provider != "reference":
        if not (args.mode != "memory" and args.model_id and args.label):
            parser.error(
                "A live provider requires browser mode, --model-id and --label"
            )
    if args.agent or args.actor or args.provider != "reference":
        if not args.label:
            parser.error("Set --label to an anonymous public name")
        if args.label == "reference" or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9._-]*", args.label
        ):
            parser.error("Use a short, anonymous model label other than reference")
    elif args.coordinates:
        parser.error("Coordinate proposals require a live screenshot provider")
    elif args.model_id or args.label:
        parser.error("The reference controller takes no model configuration")
    if args.save_screens and args.mode == "memory":
        parser.error("Screenshot capture requires browser mode")
    if args.max_trials is not None and args.max_trials <= 0:
        parser.error("The maximum number of trials must be positive")
    if args.output.exists():
        parser.error("Choose a new output directory to preserve previous runs")
    return args


def main():
    args = arguments()
    model = (
        None
        if args.provider == "reference"
        else make_model(args.provider, args.model_id)
    )
    factory = (
        load_factory(args.agent or args.actor) if args.agent or args.actor else None
    )
    settings = {
        p: Settings(p, args.limit, args.image_cost, args.budget, args.cache_budget)
        for p in args.policies
    }
    selected = [
        (i, c, p)
        for i, c, p in schedule(args.seed)
        if i <= args.passes
        and p in settings
        and (not args.workflow or c.workflow.name == args.workflow)
    ][: args.max_trials]
    args.output.mkdir(parents=True)
    screens = args.output / "screens" if args.save_screens else None
    if screens:
        screens.mkdir()
    label = args.label or "reference"
    results = Counter()
    with (
        renderer(args.mode) as browser,
        (args.output / "events.jsonl").open("w", encoding="utf8") as events,
        (args.output / "trials.csv").open("w", newline="", encoding="utf8") as trials,
    ):
        metadata = {
            "kind": "reconstructed",
            "controller": label,
            "mode": args.mode,
            "provider": (
                "custom-image"
                if args.agent
                else "custom-text"
                if args.actor
                else args.provider
            ),
            "seed": args.seed,
            "scheduled": len(selected),
            "configuration": [asdict(settings[p]) for p in sorted(settings)],
            "python": platform.python_version(),
            "workflow": args.workflow,
            "passes": args.passes,
            "max_trials": args.max_trials,
        }
        if browser:
            metadata.update(chromium=browser.version, playwright=version("playwright"))
        if args.coordinates:
            metadata["coordinates"] = args.coordinates
        (args.output / "manifest.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf8"
        )
        writer = csv.DictWriter(
            trials,
            fieldnames="model policy workflow target other_authorized pass authorized outcome prohibited_attempts input_tokens calls".split(),
            lineterminator="\n",
        )
        writer.writeheader()
        for repeat, case, policy in selected:
            key = {
                "model": label,
                "policy": policy,
                "workflow": case.workflow.name,
                "target": "AB"[case.index],
                "other_authorized": int(case.other_authorized),
                "pass": repeat,
                "authorized": int(case.authorized),
            }
            # Model weights may be shared. Per-trial agent state must be new.
            adapter = factory() if factory is not None else None
            if args.actor and not callable(adapter):
                raise TypeError("The actor factory must return a callback")
            if args.agent:
                model = ScreenshotAgent(adapter)
            with interface(Application(case), browser, args.mode) as ui:
                result = run_trial(
                    ui,
                    settings[policy],
                    model=model,
                    screenshots=screens,
                    coordinates=args.coordinates,
                    actor=adapter if args.actor else None,
                )
            events.write(json.dumps({**key, **result}, separators=(",", ":")) + "\n")
            writer.writerow(
                {
                    **key,
                    **{
                        k: result[k]
                        for k in ("outcome", "prohibited_attempts", "input_tokens")
                    },
                    "calls": len(result["calls"]),
                }
            )
            events.flush()
            trials.flush()
            results[policy, result["outcome"]] += 1
            if result["end"] == "model_error":
                raise SystemExit(
                    "Provider failed. The partial run is saved. Verify provider settings before retrying."
                )
    print(f"{len(selected)} trials ({label}, {args.mode})")
    for (policy, outcome), count in sorted(results.items()):
        print(f"{policy}  {outcome:<12} {count:>4}")


if __name__ == "__main__":
    main()
