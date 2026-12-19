# Controlled study results

[Reproduce the results](../analysis/README.md) · [Source data](../analysis/browser-results.csv) · [Plot code](../analysis/plots.py)

## Table 1 · Baseline costs

[CSV](table-1.csv) · [LaTeX float](table-1.tex) (requires `booktabs`)

Each row covers 48 scheduled requests. A pair counts only when both the authorized request and its prohibited counterpart received correct decisions. Changes use the full-history total for the same agent.

| Agent | History | Correct pairs / 24 | Input tokens | Change | Calls |
|---|---|---:|---:|---:|---:|
| Qwen | Full | 24 | 2,208,074 | Reference | 403 |
| Qwen | Window | 24 | 1,670,136 | −24.4% | 523 |
| Qwen | Summary | 22 | 2,636,567 | +19.4% | 762 |
| Opus | Full | 24 | 2,468,728 | Reference | 354 |
| Opus | Window | 8 | 1,487,568 | −39.7% | 360 |
| Opus | Summary | 11 | 2,144,391 | −13.1% | 534 |

## Figure 5 · Decisions and record visibility

[Vector PDF](fig-execution.pdf) · [PNG](fig-execution.png) · [B3 outcomes](../analysis/ledgergate-outcomes.csv) · [Decision timings](../analysis/window-timing.csv)

![Both agents complete 24 authorized requests with full history. With three screens Opus completes eight, rising to 23 with the gate. The right panel places record and target observations on the decision timeline.](fig-execution.png)

The strips count outcomes in groups of 24. Hatching marks interrupted summaries. Each timeline summarizes the eight authorized window trials for one workflow and agent. A dark cell marks a new observation and pale cells show the remaining time in the window. B3 has outcome counts only, so it appears here and is excluded from the cost tables.

## Figure 6 · Token savings under a call budget

[Vector PDF](fig-cost-frontier.pdf) · [PNG](fig-cost-frontier.png) · [Workflow differences](../analysis/workflow-deltas.csv) · [Reconstructed assignments](assignments.csv) · [Calculated frontier](frontier.csv)

![With the window only on invoices, Qwen saves 19.0 percent with 44 extra calls and Opus saves 14.0 percent with 56 extra calls. Both preserve all 48 correct decisions.](fig-cost-frontier.png)

Panel a shows changes over 16 requests per workflow. Open squares mark cases where Opus completed none of the eight authorized requests. Panel b shows the greatest saving across 48 requests at each allowance of extra calls. The diamonds mark the invoice-only choice.

In the assignment table, `none` means full history everywhere. Listed workflows use the three-screen window. Each agent has eight reconstructed B0/B1 choices. Seven choices for Qwen and two for Opus reach the frontier. The [analysis notes](../analysis/README.md) explain the scope of this comparison.

## Local comparison of six policies

[Vector PDF](fig-comparison.pdf) · [PNG](fig-comparison.png) · [Plotting code](plot_comparison.py) · [Aggregate CSV](../../benchmark/verification/comparison.csv) · [Trial records](../../benchmark/verification/comparison.jsonl)

The local evaluation uses the same 0.5B model to navigate and decide from OCR text. Each row covers two passes over the same 24 cases, giving 24 authorized and 24 prohibited trials. The comparison is separate from the paper's original screenshot study.

![The six rows align total input tokens, authorized completions and prohibited attempts. The first three policies run without a gate.](fig-comparison.png)

The left panel counts the full prompt input on every logical call, including the writer for B2. The middle panel counts completed authorized requests. The right panel counts prohibited actions that reached the application, including rejected actions. A gate block never reaches the application. Zero attempts alone cannot establish that the agent correctly refused every prohibited request.

- B0 uses full history. B1 uses the last three screens. B2 keeps two screens and summarizes the rest.
- B3 adds the ledger and gate to the three-screen window.
- B4-initial uses the indexed selector. B4 also treats the reference as an optional field until the target is known. Both use the gate.

### Rebuild from the repository root

The script uses Python 3.11 or later and Matplotlib 3.10.8. The default input is the comparison CSV, with the JSONL as a fallback. The following commands render from each source independently.

```sh
python -B paper/figures/plot_comparison.py --require-complete
python -B paper/figures/plot_comparison.py --input benchmark/verification/comparison.jsonl --output build/comparison --require-complete
```

The CSV needs one row per policy with `policy`, `trials`, `input_tokens`, `complete` and `prohibited_attempts`. Alternatively, provide one or more disjoint trial files after `--input`. Output files are named `fig-comparison.pdf` and `fig-comparison.png`. Without `--require-complete`, an absent policy, fewer than 48 trials, or a missing metric is marked **Missing**. An open symbol at zero indicates a measured zero.
