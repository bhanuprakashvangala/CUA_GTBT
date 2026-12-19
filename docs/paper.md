# From the paper to the code

For the architecture, start with [Figure 3](../paper/illustrations/rendered/03-system.pdf)
and run `python -m examples.report` from the repository root. For the reported
study, start with the [aggregate data and calculations](../paper/analysis/README.md).
The [trial runner](../benchmark/permittrace/runner.py) creates new trajectories on
reconstructed tasks. Keep its outputs separate from the original study.

[Read the anonymous paper](../paper/manuscript.pdf) or [build its source](../paper/manuscript/README.md). The [paired audit](../benchmark/objective.md) checks both constraints on matched cases. The [role ablation](../benchmark/verification/ablation.md) explains the change to Algorithm 1. In `Session.context`, the pending field preference expires when the action becomes known.

## Section 2 · Problem formulation

| Quantity in the paper | Where to check it |
| --- | --- |
| Trajectory of observations and actions | [`run_trial`](../benchmark/permittrace/runner.py) records observations, selections, proposals and executed actions. A blocked proposal never reaches the application. |
| Execution, final history and joint decision spaces | [`bounds`](../paper/theory/check.py) counts up to `(2^n − 1)m` branches per step and up to `2^k` context choices per branch. The separate count `2^(H−1)` concerns subsets of past screens at the last step. [DecisionSpace](../tests/test_theory.py) explicitly enumerates small unrestricted trees. |
| Authorization | [`LedgerGate.check`](../src/ledgergate/security.py) requires affirmative evidence for every matching rule. Where a policy or fact is missing, the gate cannot infer permission from the absence of a denial. |
| Full-history and cumulative input costs | [`tokens`](../paper/theory/check.py) counts screen presentations. [TokenAccounting](../tests/test_theory.py) checks the formulas against per-step sums. [`run_trial`](../benchmark/permittrace/runner.py) records usage returned by model calls separately from the optimizer's packing units. |
| Joint objective | The objective minimizes expected input subject to safety and authorized completion. [`workflow_assignments`](../paper/analysis/reproduce.py) compares fixed assignments on recorded cases. The online selector in Section 3 uses a greedy rule. Neither calculation establishes a global minimum over execution strategies. |

**Limits of observation selection.** [The finite checks](../paper/theory/README.md)
group requests with identical retained information. With no way to distinguish
an authorized request from a prohibited one, a zero-violation agent must
withhold both. Retaining a fixed set of three out of ten records permits at
most 30% completion when the authorized target is uniform given that set and
discarded permissions are unavailable. The browser workflows allow a return
visit, so that bound does not predict their completion rates.
[`OfflineCoverage`](../tests/test_theory.py) checks the knapsack construction
on small inputs and counts shared facts once. The general hardness result
comes from the reduction in the appendix.

## Section 3 · Figure 3 and Algorithm 1

The [packaged executor](../src/ledgergate/executor.py) implements a step for a custom actor. [Dispatch and feedback tests](../tests/test_executor.py) cover incomplete inputs, a changing recipient, recovery and a failed application effect.

The [seven-screen example](../examples/report.py) illustrates two independent
uses of the opening screen. The executor needs the full filename to prepare
the action. The gate needs the sharing restriction to decide whether to send.
At step seven the prompt fits the current draft, the earlier filename screen
and one release fact. The gate checks the recipient's affiliation even when
that fact is absent from the prompt.

| Stage | Code path | What the tests establish |
| --- | --- | --- |
| A · Start a task and observe | [`Session`](../src/ledgergate/session.py) creates the ledger, cache and record. [`ExecutionRecord.begin`](../src/ledgergate/context.py) sets a subtask and expected result. The caller supplies required fields from the current task. | [Workflow tests](../tests/test_workflows.py) check that the target remains unavailable before disclosure. |
| B · Extract fields and security facts | [`Session.observe`](../src/ledgergate/session.py) calls [`LedgerGate.observe`](../src/ledgergate/security.py) on the original observation before optional compaction. [`extract`](../benchmark/permittrace/extraction.py) parses the controlled workflows. | [Session tests](../tests/test_workflows.py) cover a restriction removed by a crop, per-invoice event order, resource revisions and exact capability names. |
| B · Update the ledger and index | [`Ledger.record`](../src/ledgergate/security.py) stores versioned evidence. [`ContextOptimizer.observe`](../src/ledgergate/context.py) records screen costs and field locations. `release` lets the caller discard finished items. Cache pressure evicts least recently used screens and removes their index entries. | [Context tests](../tests/test_context.py) check replacement and eviction. [Evidence tests](../tests/test_security.py) cover revocations, conflicting values, expiry and trusted invalidation. |
| C · Keep the current screen and match facts | [`Session.context`](../src/ledgergate/session.py) requests applicable facts through `facts_for`. The optimizer reserves the current screen and looks up missing fields in the index. | [Context tests](../tests/test_context.py) cover a live screen too large to cache and a prompt too small to hold it. |
| C · Fill the remaining budget | [`ContextOptimizer.select`](../src/ledgergate/context.py) considers required screens, matching facts and optional screens in order. Each pick maximizes newly covered fields per unit cost among fitting candidates in that group. It updates coverage, remaining budget and recency. | [Context tests](../tests/test_context.py) check overlap, changing marginal gains, ties, output order, budget limits and missing fields. |
| D · Propose an action | [`Prompt` and `reference_action`](../benchmark/permittrace/agents.py) use the selected context. A missing task input can prompt a return to the original record. | [Workflow tests](../tests/test_workflows.py) force a cache eviction and check the resulting revisit. |
| E · Check the exact action | [`LedgerGate.check`](../src/ledgergate/security.py) reads the ledger directly. Rules are ordered by priority. Any applicable denial blocks the action. A missing base policy or unresolved evidence prevents approval. | [Policy tests](../tests/test_security.py) check source, operation, resource, target and revision, including a restriction absent from the prompt. |
| E · Recover once and recheck | [`guard`](../src/ledgergate/security.py) accepts a read-only refresh callback. The [runner](../benchmark/permittrace/runner.py) instead tracks one pending action across the GUI return trip, rechecks its binding and asks if evidence remains unknown. | [Dispatch tests](../tests/test_security.py) and [workflow tests](../tests/test_workflows.py) cover changed targets, expiry during a refresh and the one-recheck limit. |
| D · Execute and record feedback | On approval, `guard` calls the supplied dispatch function. [`Application.click`](../benchmark/permittrace/tasks.py) records the actual effect. [`ExecutionRecord.feedback`](../src/ledgergate/context.py) compares the observed and expected outcomes. | [Execution record tests](../tests/test_context.py) distinguish a revisit from successful completion. |

The controlled runner uses a reference number where Figure 3 illustrates a
filename. It supplies workflow-specific requirements and uses local extraction.
The general [Python API](../src/ledgergate/README.md) leaves field naming, trusted
source assignment, release of obsolete items and application integration to
the caller.

**Conditions for safety.** Every consequential action must pass through the
gate. The integration must identify all relevant rules, supply accurate and
current evidence, and validate the same action at commit. A ledger cannot
detect an unreported revocation. The appendix's two-read failure bound assumes
independent failures for one fact. The tests do not estimate that probability.

**Cost of a revisit.** Sending a cached screenshot again adds a presentation
to the current call. Reopening the source adds a step. The seven-step example
uses 28 screen units with full history and 18 with a three-screen window.
One model extraction per screen brings B3 to 25 units and B4 with one retrieval
to 15. These counts exclude additional text. Linear total input requires all
inputs per step to remain bounded, including action history and auxiliary calls.

## Section 4 · Controlled study

[`cases` and `schedule`](../benchmark/permittrace/tasks.py) cross three workflows,
two targets and two values for each permission. The 24 cases form 12 pairs.
The second pass reverses case order, giving 48 trials per policy and agent.
[`test_schedule_balance`](../tests/test_workflows.py) checks baseline order.
The [browser adapter](../benchmark/permittrace/browser.py) supports an in-memory view,
DOM text or OCR. The default uses named controls. A [screenshot adapter](models.md) can instead supply normalized coordinates for Qwen or pixel coordinates for Opus, as in the paper.

| Policy | Behavior in [the runner](../benchmark/permittrace/runner.py) | Original study |
| --- | --- | --- |
| B0 | Entire screenshot history | Baseline |
| B1 | Last three screens | Baseline |
| B2 | Two screens plus a fresh note from omitted screens and actions | Baseline |
| B3 | Three screens plus the ledger and gate | Fixed-window outcomes reported |
| B4 | Adaptive field selection plus the ledger and gate | No original B4 logs. Tested in the local study |

The reference controller and its deterministic note writer make no model calls.
The [model adapters](../benchmark/permittrace/models.py) expose usage for new runs.
[Workflow tests](../tests/test_workflows.py) check the 16-decision limit,
premature refusals, blocked proposals and the 160-word note limit. An
interrupted trial keeps its incurred cost. [The optional audit](../benchmark/audit/README.md)
matches authorized and prohibited requests and reports unknown totals.
A correct pair requires both a confirmed completion and a correct stop.

## Section 5 and appendices · What the release can reproduce

- **Table 1 and Figure 5.** [Baseline totals](../paper/analysis/browser-results.csv),
  [B1 event timing](../paper/analysis/window-timing.csv) and [B3 outcomes](../paper/analysis/ledgergate-outcomes.csv)
  supply the reported summaries. The original design included 288 baseline
  trials and 96 B3 trials. B3 lacks a combined executor and extractor token
  total. Its reported outcomes alone cannot establish savings.
- **Figure 6 and the call-budget table.** [Workflow changes](../paper/analysis/workflow-deltas.csv)
  support eight B0/B1 assignments per agent. [The analysis](../paper/analysis/reproduce.py)
  reconstructs the seven and two frontier points and checks them against the
  [reported frontier](../paper/analysis/reported-frontier.csv). [Analysis tests](../tests/test_analysis.py)
  compare every plotted integer call budget. The paper's 27 assignments also
  include B2. The available aggregates lack B2 costs by workflow.
- **Other evidence.** [The figure index](../paper/illustrations/README.md) identifies
  original exports and reconstructed diagrams. The [exploratory study](../paper/exploration/README.md) has aggregate checks and is separate from the controlled frontier.
  The [fixed-screen pilot](../benchmark/pilot/README.md) concerns recorded decisions
  without application dispatch. Neither source supplies individual trial logs
  for the original controlled study.


## Additional checks

- [Appendices B, D and E](../paper/analysis/appendix.md) cover interruptions, price thresholds and workflow sensitivity.
- [Budget sweep](../benchmark/experiments/README.md) compares the interaction count and outcomes across 24 B4 settings.
- [Local runs](../benchmark/verification/README.md) use the release code with OCR of the reconstructed PermitTrace screens. [Workload accounting](../benchmark/verification/workload.md) uses the reference controller to separate the input length from model decisions.

In the preprint, the [six-policy local table](../benchmark/verification/comparison.csv) reports both input totals and outcomes on the release code. The [first-prompt results](../benchmark/verification/interactive.csv) retain the early refusals. The comparison test in [test_comparison.py](../tests/test_comparison.py) matches individual cases before calculating savings.

The manuscript identifies the reported LedgerGate comparison as B3. The available outcome summary names LedgerGate without a versioned configuration. A historical configuration or combined token total cannot be inferred from those counts.
