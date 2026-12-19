# Reproduce the controlled study

[View Table 1 and Figures 5–6](../figures/README.md) · [Inspect the calculations](reproduce.py) · [Run the tests](../../tests/test_analysis.py)

This package rebuilds the paper's results from reported aggregates. It makes no model calls. The CSV files contain neither individual trial records nor screenshots, so this analysis cannot independently score actions or reconstruct trajectories.

## Run from the repository root

Use Python 3.10 or later. For the CSV tables and the LaTeX float, the standard library is sufficient.

```sh
python -B -m paper.analysis.reproduce --output ../results-check --tables-only
```

To include both figures, install the [plotting dependency](requirements.txt) in a virtual environment and run the full analysis.

```sh
python -m pip install -r paper/analysis/requirements.txt
python -B -m paper.analysis.reproduce --output ../results-check
python -B -m unittest discover -s tests -p "test_analysis.py" -v
```

Choose any directory for `--output`. The command replaces generated files of the same name there. Matplotlib uses a temporary cache inside that directory. The `-B` flag suppresses Python's bytecode cache. Rendering was checked with Python 3.12.14, Matplotlib 3.10.8, NumPy 2.3.5, Pillow 13.0.0 and Liberation Sans. Other available fonts can change label spacing. [plots.py](plots.py) retains the paper's layout.

## What the inputs measure

The controlled schedule has **48 requests per agent and policy**. Each of three workflows contributes eight authorized and eight prohibited requests. These counts include two passes over the same cases. The baselines account for 288 scheduled trials. B3 adds 96 separately reported trials.

| File | Unit and scope |
|---|---|
| [browser-results.csv](browser-results.csv) | Six aggregate rows for full history (B0), a three-screen window (B1) and two screens plus a summary (B2). Each row records outcomes, model calls, writer calls, input tokens and summed call durations in seconds. |
| [ledgergate-outcomes.csv](ledgergate-outcomes.csv) | One reported row per agent for the fixed-window gate (B3). Each gives authorized completions and correct stops only. |
| [window-timing.csv](window-timing.csv) | One sequence of event positions shared by the eight authorized B1 trials for an agent and workflow. Decision numbers start at one. A blank means the target or return to the record was never observed before the trial ended. |
| [workflow-deltas.csv](workflow-deltas.csv) | Effect of switching one workflow from B0 to B1 over 16 requests. Tokens saved equal B0 minus B1. Extra calls equal B1 minus B0. Completions and stops are B1 counts, each out of eight. |
| [reported-frontier.csv](reported-frontier.csv) | Nine published cost pairs used to check the independently calculated B0/B1 frontier. Each pair covers 48 scheduled requests. |

`completed` and `stops` each have a denominator of 24 in the agent totals. A correct pair requires both outcomes on matched requests. For example, Opus under B2 had 16 completions and 16 correct stops, but only 11 correct pairs. The code checks that the reported pair count is possible given those totals. Exact pairing requires trial records.

The 160-word summary limit interrupted 18 B2 trials. Their costs count, and their unresolved outcomes are recorded separately. Writer calls are already included in total calls. Summed call durations exclude navigation time. Each agent's two calibration calls are excluded.

## What the calculation establishes

1. **Table 1.** Recompute the signed percentage change in input tokens against each agent's own B0 total. Compare it with the reported percentage after rounding to one decimal place.
2. **Workflow choices.** Start at B0 and add the reported differences for workflows assigned B1. Applying B1 everywhere must recover the B1 token, call, completion and stop totals. B0 and B1 had no reported prohibited attempts or interruptions, so a qualifying combination requires all 24 completions and all 24 correct stops.
3. **Figure 6.** Enumerate the eight B0/B1 combinations per agent. In increasing order of calls, retain a qualifying combination only if its input total improves on all cheaper choices. This reproduces all seven Qwen and two Opus points in the appendix. The plotted saving is positive when input decreases. The tests compare this step function against direct minimization at every plotted integer budget.

The paper also examined all 27 assignments including B2. It reports 18 qualifying choices for Qwen and four for Opus. The workflow-level B2 costs are unavailable, so the package checks the nine reported frontier points without repeating the full 27-way comparison. The choices are retrospective combinations of the same recorded trials.

No combined executor and extractor token count or exact call total is available for B3. The figures use its reported outcomes only. The [separate release checks](../../benchmark/verification/README.md) use a local model for B4. [Appendix calculations](appendix.md) cover price thresholds and missing outcomes. The exploratory application trials are outside this analysis.
