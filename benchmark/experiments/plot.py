"""Plot the deterministic B4 release check from the saved budget sweep."""

import argparse
import csv
import os
import tempfile
from itertools import product
from pathlib import Path
from unittest.mock import patch

from .sweep import CACHE_BUDGETS, PROMPT_BUDGETS, SCREEN_COST, SNAPSHOTS


def load_grid(adaptive="indexed"):
    grid = {}
    with (
        Path(__file__)
        .with_name(SNAPSHOTS[adaptive])
        .open(encoding="utf-8", newline="") as f
    ):
        for row in csv.DictReader(f):
            if row["policy"] != "B4":
                continue
            key = int(row["prompt_budget"]), int(row["cache_budget"])
            if key in grid:
                raise ValueError(f"Duplicate budget pair {key}")
            authorized, prohibited = int(row["authorized"]), int(row["prohibited"])
            completed, reopens = int(row["completed"]), int(row["reopens"])
            if (authorized, prohibited) != (24, 24):
                raise ValueError(f"Unexpected trial schedule at {key}")
            if not (
                0 <= completed <= authorized and 0 <= reopens <= authorized + prohibited
            ):
                raise ValueError(f"Unexpected counts at {key}")
            grid[key] = completed, reopens
    if set(grid) != set(product(PROMPT_BUDGETS, CACHE_BUDGETS)):
        raise ValueError("The saved sweep does not match the B4 budget grid.")
    return grid


def draw(output: Path, grid: dict, adaptive="indexed") -> None:
    from matplotlib import pyplot as plt
    from matplotlib.patches import Rectangle

    from paper.analysis.plots import canvas, gray, ink, light, save, text

    fig = plt.figure(figsize=(7, 2.18))
    page = canvas(fig, [0, 0, 1, 1], 504, 157)
    text(
        page,
        3,
        147,
        "B4 release check with the reference controller"
        if adaptive == "indexed"
        else "B4 pending selector with the reference controller",
        10.4,
        weight="bold",
    )
    text(
        page,
        501,
        147,
        f"One screen uses {SCREEN_COST} packing units",
        8.4,
        color=gray,
        ha="right",
    )
    page.plot([3, 501], [137, 137], color=light, lw=0.7)

    panels = [
        ("a    Authorized requests completed out of 24", "Blues", 24),
        ("b    Record reopens across 48 trials", "Oranges", 48),
    ]
    for index, (title, palette, maximum) in enumerate(panels):
        left = 38 + 257 * index
        bottom, width, height = 34, 206, 78
        cell_w = width / len(CACHE_BUDGETS)
        cell_h = height / len(PROMPT_BUDGETS)
        text(page, left - 35, 124, title, 9.2, weight="bold")
        text(
            page,
            left - 30,
            bottom + height / 2,
            "Prompt budget",
            8.5,
            rotation=90,
            ha="center",
        )
        text(page, left + width / 2, 8, "Cache budget", 8.5, ha="center")
        color = plt.get_cmap(palette)
        for j, cache in enumerate(CACHE_BUDGETS):
            x = left + j * cell_w
            text(page, x + cell_w / 2, bottom - 10, f"{cache:,}", 8, ha="center")
            for i, prompt in enumerate(PROMPT_BUDGETS):
                y = bottom + i * cell_h
                if j == 0:
                    text(page, left - 5, y + cell_h / 2, str(prompt), 8, ha="right")
                value = grid[prompt, cache][index]
                level = value / maximum
                page.add_patch(
                    Rectangle(
                        (x, y),
                        cell_w,
                        cell_h,
                        facecolor=color(0.07 + 0.83 * level),
                        edgecolor="white",
                        linewidth=1.05,
                    )
                )
                text(
                    page,
                    x + cell_w / 2,
                    y + cell_h / 2,
                    str(value),
                    9,
                    weight="bold",
                    color="white" if level >= 0.72 else ink,
                    ha="center",
                )
    save(output, fig, "budgets" if adaptive == "indexed" else "budgets-pending")


def render(output: Path, adaptive="indexed") -> None:
    grid = load_grid(adaptive)
    output.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=output) as cache,
        patch.dict(
            os.environ,
            {"MPLCONFIGDIR": cache, "XDG_CACHE_HOME": cache, "MPLBACKEND": "Agg"},
        ),
    ):
        draw(output, grid, adaptive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Directory for the PDF and PNG budget grids",
    )
    parser.add_argument("--adaptive", choices=tuple(SNAPSHOTS), default="indexed")
    args = parser.parse_args()
    try:
        render(args.output, args.adaptive)
    except ImportError as error:
        parser.error(
            f"{error}. Install paper/analysis/requirements.txt to generate the figure."
        )
