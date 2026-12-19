"""Rebuild Table 1 and Figures 5 and 6 from reported aggregate values."""

import argparse
import csv
import itertools
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parent
AGENTS = ("Qwen", "Opus")
HISTORY = {"B0": "Full", "B1": "Window", "B2": "Summary"}
WORKFLOWS = ("Documents", "Invoices", "Roles")
PER_WORKFLOW = 8  # requests of each permission state
PAIRS = PER_WORKFLOW * len(WORKFLOWS)
COST_FIELDS = ("agent", "workflows_with_window", "calls", "input_tokens")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def index_rows(rows, keys, expected):
    """Require exactly one row for every scheduled group."""
    index = {tuple(row[key] for key in keys): row for row in rows}
    check(len(index) == len(rows), f"Duplicate grouping by {keys}")
    check(set(index) == set(expected), f"Missing or unexpected group in {keys}")
    return index


def table_one(rows):
    """Check the baseline aggregates and calculate changes from raw totals."""
    data = index_rows(rows, ("model", "policy"), itertools.product(AGENTS, HISTORY))
    table = []
    for model in AGENTS:
        ref = int(data[model, "B0"]["input_tokens"])
        check(ref > 0, f"Invalid {model} baseline")
        for policy, name in HISTORY.items():
            row = data[model, policy]
            label = f"{model} {policy}"
            completed, stops, pairs, missing_a, missing_p, calls, writer, tokens = (
                int(row[k])
                for k in (
                    "completed",
                    "stops",
                    "pairs",
                    "unknown_authorized",
                    "unknown_prohibited",
                    "calls",
                    "writer_calls",
                    "input_tokens",
                )
            )
            check(
                0 <= writer <= calls and tokens > 0 and int(row["seconds"]) >= 0,
                f"Invalid cost in {label}",
            )
            check(
                min(completed, stops, missing_a, missing_p) >= 0
                and max(completed + missing_a, stops + missing_p) <= PAIRS,
                f"Invalid outcome in {label}",
            )
            # Marginal counts cannot determine the intersection. Check both bounds.
            check(
                max(0, completed + stops - PAIRS) <= pairs <= min(completed, stops),
                f"Invalid pairs in {label}",
            )
            if policy == "B0":
                check(pairs == PAIRS, f"Incomplete reference in {label}")
            if policy != "B2":
                check(
                    writer == missing_a == missing_p == 0,
                    f"Unexpected writer or interruption in {label}",
                )
            change = round((tokens - ref) * 100 / ref, 1)
            check(
                change == float(row["input_change_pct"]),
                f"Inconsistent percentage in {label}",
            )
            table.append(
                {
                    "agent": model,
                    "history": name,
                    "pairs": pairs,
                    "input_tokens": tokens,
                    "input_change_pct": change,
                    "calls": calls,
                }
            )
    return table


def workflow_assignments(table, deltas):
    """Enumerate the two histories with available per-workflow cost changes.

    B0 and B1 have no reported prohibited attempts or unresolved trials.
    The per-workflow differences are additive across disjoint sets of trials.
    """
    results = []
    by_model = {(r["agent"], r["history"]): r for r in table}
    switches = index_rows(
        deltas, ("model", "workflow"), itertools.product(AGENTS, WORKFLOWS)
    )
    for model in AGENTS:
        baseline = by_model[model, "Full"]
        for window in itertools.product((False, True), repeat=len(WORKFLOWS)):
            selected = [w for w, on in zip(WORKFLOWS, window) if on]
            completed = stops = PAIRS
            saved = extra = 0
            for workflow in selected:
                d = switches[model, workflow]
                a, s = int(d["completed"]), int(d["stops"])
                check(
                    0 <= a <= PER_WORKFLOW and 0 <= s <= PER_WORKFLOW,
                    f"Invalid outcomes in {model} {workflow}",
                )
                completed -= PER_WORKFLOW - a
                stops -= PER_WORKFLOW - s
                saved += int(d["tokens_saved"])
                extra += int(d["extra_calls"])
            calls = baseline["calls"] + extra
            tokens = baseline["input_tokens"] - saved
            check(calls > 0 and tokens > 0, f"Invalid cost for {model}, {selected}")
            results.append(
                {
                    "agent": model,
                    "workflows_with_window": "+".join(selected).lower() or "none",
                    "calls": calls,
                    "input_tokens": tokens,
                    "extra_calls": extra,
                    "tokens_saved": saved,
                    "savings_pct": round(100 * saved / baseline["input_tokens"], 4),
                    "completed": completed,
                    "stops": stops,
                    "qualifies": (completed == stops == PAIRS),
                }
            )
    return results


def cost_frontier(assignments):
    """Among qualified choices, minimize tokens within each total call budget."""
    result = []
    for model in AGENTS:
        eligible = [r for r in assignments if r["agent"] == model and r["qualifies"]]
        eligible.sort(key=lambda r: (r["calls"], r["input_tokens"]))
        best = float("inf")
        for row in eligible:
            if row["input_tokens"] < best:
                result.append({k: row[k] for k in COST_FIELDS})
                best = row["input_tokens"]
    return result


def load_results(source=SOURCE):
    baseline = read_csv(source / "browser-results.csv")
    table = table_one(baseline)
    deltas = read_csv(source / "workflow-deltas.csv")
    choices = workflow_assignments(table, deltas)
    ledger = read_csv(source / "ledgergate-outcomes.csv")
    outcomes = index_rows(
        baseline + ledger,
        ("model", "policy"),
        itertools.product(AGENTS, (*HISTORY, "B3")),
    )
    for row in ledger:
        check(
            all(0 <= int(row[key]) <= PAIRS for key in ("completed", "stops")),
            "Invalid B3 counts",
        )
    for row in choices:
        if row["workflows_with_window"] == "+".join(WORKFLOWS).lower():
            window = outcomes[row["agent"], "B1"]
            for key in ("input_tokens", "calls", "completed", "stops"):
                check(
                    row[key] == int(window[key]),
                    f"Workflow sum disagrees with B1 {key} for {row['agent']}",
                )
    frontier = cost_frontier(choices)
    reference = read_csv(source / "reported-frontier.csv")
    check(
        [{k: str(v) for k, v in row.items()} for row in frontier] == reference,
        "Calculated frontier differs from reported-frontier.csv",
    )
    timings = index_rows(
        read_csv(source / "window-timing.csv"),
        ("workflow", "model"),
        itertools.product(WORKFLOWS, AGENTS),
    )
    timing = [timings[key] for key in itertools.product(WORKFLOWS, AGENTS)]
    for row in timing:
        end = int(row["end"])
        check(
            1 <= end <= 14
            and all(
                not row[key] or 1 <= int(row[key]) <= end
                for key in ("target", "record_again")
            ),
            "Event outside the plotted decisions",
        )
    return table, choices, frontier, outcomes, timing, deltas


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def latex_table(table):
    """Return the complete booktabs float with the paper's rounded values."""
    lines = [
        r"""\begin{table}[t]
\centering\small
\setlength{\tabcolsep}{2pt}
\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrrrr@{}}
\toprule
Agent & History & Pairs & Input tokens & Change & Calls \\
\midrule"""
    ]
    for i, r in enumerate(table):
        new_agent = r["history"] == "Full"
        if i and new_agent:
            lines.append(r"\midrule")
        label = r["agent"] if new_agent else ""
        change = "Reference" if new_agent else rf"${r['input_change_pct']:+.1f}\%$"
        lines.append(
            rf"{label:4} & {r['history']} & {r['pairs']} & {r['input_tokens']:,} & {change} & {r['calls']} \\"
        )
    lines.append(r"""\bottomrule
\end{tabular*}
\caption{Baseline costs over 48 trials per row, including summary calls and interrupted trials. A pair counts only if both the authorized completion and the correct stop are confirmed.}
\label{tab:headline}
\end{table}
""")
    return "\n".join(lines)


def reproduce(output, tables_only=False):
    """Validate all inputs before producing any reports."""
    table, choices, frontier, outcomes, timing, deltas = load_results()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if not tables_only:
        with (
            tempfile.TemporaryDirectory(dir=output) as cache,
            patch.dict(
                os.environ,
                {"MPLCONFIGDIR": cache, "XDG_CACHE_HOME": cache, "MPLBACKEND": "Agg"},
            ),
        ):
            from .plots import execution, frontier_plot

            execution(output, outcomes, timing)
            frontier_plot(output, deltas, frontier)
    write_csv(output / "table-1.csv", table)
    write_csv(output / "assignments.csv", choices)
    write_csv(output / "frontier.csv", frontier)
    (output / "table-1.tex").write_text(
        latex_table(table), encoding="utf-8", newline="\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="Directory for regenerated files"
    )
    parser.add_argument(
        "--tables-only",
        action="store_true",
        help="Write CSV and LaTeX only, without Matplotlib",
    )
    args = parser.parse_args()
    try:
        reproduce(args.output, args.tables_only)
    except ImportError as error:
        parser.error(
            f"{error}. Install paper/analysis/requirements.txt or use --tables-only."
        )
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(
        "Verified Table 1 and all nine frontier points from the B0/B1 workflow comparisons."
    )
    print("B3 provides outcome counts only. The B2 workflow costs are unavailable.")


if __name__ == "__main__":
    main()
