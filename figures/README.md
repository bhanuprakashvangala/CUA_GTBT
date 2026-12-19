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
