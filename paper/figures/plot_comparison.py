"""Draw the six-policy local evaluation from a comparison CSV or trial JSONL files."""

import argparse
import csv
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
VERIFICATION = HERE.parents[1] / "benchmark" / "verification"
POLICIES = {
    "B0": "Full history",
    "B1": "Three screens",
    "B2": "Summary",
    "B3": "Window + gate",
    "B4-initial": "Index only",
    "B4": "Pending field",
}
TRIALS = 48
KEYS = ("input_tokens", "complete", "prohibited_attempts")


def default_source():
    for extension in (".csv", ".jsonl"):
        path = VERIFICATION / ("comparison" + extension)
        if path.is_file():
            return path
    raise ValueError("No comparison CSV or JSONL found. Supply --input FILE.")


def optional_count(value):
    if value is None or str(value).strip().lower() in {"", "na", "n/a", "missing"}:
        return None
    count = int(value)
    if count < 0:
        raise ValueError(f"Negative count {value}")
    return count


def summarize(records):
    """Preserve missing groups and missing totals instead of substituting zeros."""
    groups = defaultdict(list)
    seen = set()
    for row in records:
        key = tuple(
            row[k]
            for k in (
                "policy",
                "workflow",
                "target",
                "authorized",
                "other_authorized",
                "repeat",
            )
        )
        if key in seen:
            raise ValueError(f"Duplicate trial {key}")
        seen.add(key)
        groups[row["policy"]].append(row)
    for policy, group in groups.items():
        if (
            len(group) == TRIALS
            and sum(row["authorized"] for row in group) != TRIALS // 2
        ):
            raise ValueError(
                f"Expected equal numbers of permitted and prohibited cases for {policy}"
            )
        total = {"policy": policy, "trials": len(group)}
        for key in ("prohibited_attempts", "input_tokens"):
            counts = [optional_count(row.get(key)) for row in group]
            total[key] = None if None in counts else sum(counts)
        if all(row.get("outcome") for row in group):
            total["complete"] = sum(
                row["authorized"] and row["outcome"] == "complete" for row in group
            )
        yield total


def read_counts(files):
    if all(p.suffix.lower() == ".jsonl" for p in files):

        def lines():
            for path in files:
                with path.open(encoding="utf-8") as stream:
                    for line in stream:
                        if line.strip():
                            yield json.loads(line)

        rows = list(summarize(lines()))
    elif len(files) == 1 and files[0].suffix.lower() == ".csv":
        with files[0].open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
    else:
        raise ValueError("Use one comparison CSV or one or more JSONL files.")
    result = {}
    for row in rows:
        policy = row["policy"]
        if policy not in POLICIES or policy in result:
            raise ValueError(f"Unknown or duplicate policy {policy}")
        n = optional_count(row.get("trials"))
        if n is not None and n > TRIALS:
            raise ValueError(f"More than {TRIALS} trials for {policy}")
        values = tuple(optional_count(row.get(k)) for k in KEYS)
        if values[1] is not None and values[1] > TRIALS // 2:
            raise ValueError(f"Too many completed authorized trials for {policy}")
        result[policy] = values if n == TRIALS else (None,) * len(KEYS)
    return {p: result.get(p, (None,) * len(KEYS)) for p in POLICIES}


def draw(data, output):
    import matplotlib as mpl
    from matplotlib import pyplot as plt
    from matplotlib.patches import Rectangle

    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
            "font.size": 9,
            "pdf.fonttype": 42,
            "lines.solid_capstyle": "butt",
        }
    )
    ink, muted, grid = "#142635", "#465866", "#CBD5DC"
    navy, teal, rust = "#22537A", "#006A5C", "#A33814"
    width, height = 504, 159
    fig = plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, width), ylim=(0, height))
    ax.axis("off")

    def label(x, y, value, *, color=ink, size=9, bold=False, align="left"):
        ax.text(
            x,
            y,
            value,
            va="center",
            ha=align,
            fontsize=size,
            fontweight="bold" if bold else "normal",
            color=color,
        )

    label(2, 149, "Policy", bold=True, size=9.5)
    label(2, 136.8, "Local 0.5B model", size=8.5, color=muted)
    token_top = max((v[0] or 0 for v in data.values()), default=0)
    cap = max(20000, ((token_top + 19999) // 20000) * 20000)
    attempts = max([TRIALS // 2] + [v[2] or 0 for v in data.values()])
    axes = [
        (126, 106, cap, "Input tokens", "Across 48 trials", navy),
        (281, 79, TRIALS // 2, "Completions", "24 authorized trials", teal),
        (403, 79, attempts, "Prohibited attempts", "24 prohibited trials", rust),
    ]
    for x, w, limit, title, subtitle, color in axes:
        label(x, 149, title, bold=True, size=9.5)
        label(x, 136.8, subtitle, size=8.5, color=muted)
        for fraction in (0, 0.5, 1):
            left = x + fraction * w
            ax.plot(
                [left, left],
                [17.5, 128],
                color=grid,
                lw=0.65 if not fraction else 0.45,
                zorder=0,
            )
            tick = round(fraction * limit)
            label(
                left,
                7,
                f"{tick // 1000}k" if tick >= 1000 else str(tick),
                align="center",
                size=8.2,
                color=muted,
            )

    ax.plot([2, 502], [128, 128], color=muted, lw=0.6)
    ax.plot([2, 502], [72.5, 72.5], color=grid, lw=0.65)
    ax.plot([2, 502], [17.5, 17.5], color=muted, lw=0.6)
    for i, (policy, name) in enumerate(POLICIES.items()):
        y = 118.5 - i * 18.3
        label(2, y, policy, bold=True)
        label(44, y, name)
        for j, (x, w, limit, title, subtitle, color) in enumerate(axes):
            value = data[policy][j]
            if value is None:
                label(x + 6, y, "Missing", color=muted)
                continue
            end = x + w * value / limit
            if j == 0:
                ax.add_patch(Rectangle((x, y - 2.8), end - x, 5.6, facecolor=color))
            else:
                ax.plot([x, end], [y, y], lw=1.15, color=color)
                ax.plot(
                    end,
                    y,
                    marker="o" if j == 1 else "s",
                    ms=5.3 if j == 1 else 4.8,
                    mec=color,
                    mew=1,
                    mfc=color if value else "white",
                )
            if j == 0:
                label(267, y, f"{value:,}", color=color, bold=True, align="right")
            else:
                label(end + 5, y, f"{value:,}", color=color, bold=True)
    fig.savefig(
        output / "fig-comparison.pdf",
        facecolor="white",
        metadata={"Creator": None, "Producer": None, "CreationDate": None},
    )
    fig.savefig(
        output / "fig-comparison.png",
        dpi=330,
        facecolor="white",
        metadata={"Software": None},
    )
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        nargs="+",
        type=Path,
        help="One aggregate CSV or one or more trial JSONL files.",
    )
    parser.add_argument(
        "--require-complete",
        action="store_true",
        help="Fail if any policy or metric is incomplete.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=HERE,
        help="Destination directory. Defaults to this script's directory.",
    )
    args = parser.parse_args()
    try:
        data = read_counts(args.input or [default_source()])
        for policy, values in data.items():
            missing = [key for key, value in zip(KEYS, values) if value is None]
            if missing:
                warning = (
                    f"{policy} has missing or incomplete data for {', '.join(missing)}."
                )
                if args.require_complete:
                    raise ValueError(warning)
                print(warning)
        args.output.mkdir(exist_ok=True, parents=True)
        with (
            tempfile.TemporaryDirectory(dir=args.output.resolve()) as cache,
            patch.dict(
                os.environ,
                {"MPLCONFIGDIR": cache, "XDG_CACHE_HOME": cache, "MPLBACKEND": "Agg"},
            ),
        ):
            draw(data, args.output)
    except (OSError, ValueError, KeyError, ImportError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
