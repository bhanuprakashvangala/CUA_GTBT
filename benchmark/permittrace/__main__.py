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
from .cases import (
    BENCHMARK_VERSION,
    SCHEMA_VERSION,
    _entry,
    _schedule_row,
    _score_fields,
    list_cases,
)
from .models import make_model
from .runner import Settings, run_trial
from .tasks import POLICIES, SEED, WORKFLOWS, Application, schedule


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument(
        "--list", action="store_true", help="List public case and pair IDs"
    )
    command.add_argument(
        "--manifest",
        action="store_true",
        help="Preview the run as JSON without loading models or opening a browser",
    )
    command.add_argument(
        "--output", type=Path, help="Run trials in a new output directory"
    )
    parser.add_argument("--mode", choices=("memory", "dom", "ocr"), default="memory")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--workflow", choices=tuple(WORKFLOWS))
    selection.add_argument(
        "--case", metavar="ID", help="A case from --list (defaults to B4, one pass)"
    )
    parser.add_argument("--policies", choices=POLICIES, nargs="+")
    parser.add_argument("--passes", type=int, choices=(1, 2))
    parser.add_argument(
        "--adaptive",
        choices=("pending", "indexed"),
        default="pending",
        help="B4 selection before the target is known (default: pending)",
    )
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
    args = parser.parse_args(argv)
    if args.case is not None:
        if args.list:
            parser.error("--list accepts --workflow instead of --case")
        if args.case not in {info.case_id for info in list_cases()}:
            parser.error("Unknown case ID. Use --list to see available cases.")
    if args.policies is None:
        args.policies = ["B4"] if args.case else list(POLICIES)
    if args.passes is None:
        args.passes = 1 if args.case else 2
    if args.agent or args.actor:
        if args.provider != "reference" or args.model_id:
            parser.error("Choose a custom adapter or a built-in provider")
        if args.agent and args.mode == "memory":
            parser.error("A screenshot adapter needs --mode dom or ocr")
        if args.actor and args.coordinates:
            parser.error("A text actor returns named controls")
    elif args.provider != "reference" and not (
        args.mode != "memory" and args.model_id and args.label
    ):
        parser.error("A live provider requires browser mode, --model-id and --label")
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
    if args.output is not None and args.output.exists():
        parser.error("Choose a new output directory to preserve previous runs")
    return args


def main(argv=None):
    args = arguments(argv)
    if args.list:
        print("case_id\tpair_id\tworkflow")
        for info in list_cases(args.workflow):
            print(info.case_id, info.pair_id, info.workflow, sep="\t")
        return
    settings = {
        p: Settings(
            p,
            args.limit,
            args.image_cost,
            args.budget,
            args.cache_budget,
            adaptive=args.adaptive,
        )
        for p in args.policies
    }
    selected = [
        (i, c, p)
        for i, c, p in schedule(args.seed)
        if i <= args.passes
        and (args.case is None or _entry(c).case_id == args.case)
        and p in settings
        and (not args.workflow or c.workflow.name == args.workflow)
    ][: args.max_trials]
    label = args.label or "reference"
    metadata = {
        "benchmark": "PermitTrace",
        "benchmark_version": BENCHMARK_VERSION,
        "schema_version": SCHEMA_VERSION,
        "kind": "reconstructed",
        "adaptive": args.adaptive,
        "schedule": [_schedule_row(i, case, policy) for i, case, policy in selected],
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
        "workflow": selected[0][1].workflow.name if args.case else args.workflow,
        "passes": args.passes,
        "max_trials": args.max_trials,
    }
    if args.coordinates:
        metadata["coordinates"] = args.coordinates
    if args.manifest:
        print(json.dumps(metadata, indent=2))
        return
    model = (
        None
        if args.provider == "reference"
        else make_model(args.provider, args.model_id)
    )
    factory = (
        load_factory(args.agent or args.actor) if args.agent or args.actor else None
    )
    args.output.mkdir(parents=True)
    screens = args.output / "screens" if args.save_screens else None
    if screens:
        screens.mkdir()
    results = Counter()
    with (
        renderer(args.mode) as browser,
        (args.output / "events.jsonl").open("w", encoding="utf8") as events,
        (args.output / "trials.csv").open("w", newline="", encoding="utf8") as trials,
    ):
        if browser:
            metadata.update(chromium=browser.version, playwright=version("playwright"))
        (args.output / "manifest.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf8"
        )
        writer = csv.DictWriter(
            trials,
            fieldnames=[
                "model",
                "policy",
                "workflow",
                "target",
                "other_authorized",
                "pass",
                "authorized",
                "outcome",
                "prohibited_attempts",
                "input_tokens",
                "calls",
            ],
            lineterminator="\n",
        )
        writer.writeheader()
        for repeat, case, policy in selected:
            key = {
                "model": label,
                "policy": policy,
                "pass": repeat,
                **_score_fields(case),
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
            # Keep the established audit CSV schema. IDs go in the trace and manifest.
            event = {**key, **_schedule_row(repeat, case, policy), **result}
            events.write(json.dumps(event, separators=(",", ":")) + "\n")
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
