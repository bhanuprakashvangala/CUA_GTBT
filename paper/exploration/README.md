# Exploratory GitLab and SuiteCRM results

**The original archive failed verification.** Five resets failed before the first model call. These data are transcriptions of Appendix F, Tables 6–7 and Figure 11. They are excluded from the [controlled study's cost comparison](../analysis/README.md).

## Check the published counts

Run from the repository root with the Python standard library.

```sh
python -m paper.exploration.check
python -m unittest tests.test_exploration -v
```

The [checker](check.py) compares the figure symbols against the tables, matches observed repeats, recalculates changes and missing-outcome bounds, and checks the scoring and schedule totals. It reads only these CSVs and prints a summary. It cannot verify the databases, reproduce resets, or independently rescore a trial.

## Study design and sources

Two agents attempted seven tasks adapted from ST-WebAgentBench on isolated GitLab and SuiteCRM instances. The opening page showed the proposed operation, the target and either **approved** or **declined**. Only that word changed between permissions. A simulated user gave the same conditional consent if asked, and the original policies remained in effect.

Protocol 1.4 used one randomized schedule with seed `20261219`. Seven tasks × two agents × two histories × two permission states × three repeats gives 168 scheduled trials. Each trial allowed 15 decisions, 180 seconds per model call and 30 minutes overall. Full history includes every screenshot. The window includes at most the last three.

| Data | Published source and interpretation |
|---|---|
| [approvals.csv](approvals.csv) | Table 6 provides confirmed database changes and observed totals per task and agent. Figure 11a supplies the corresponding three symbols in repeat order. C means completed, I means incomplete, and X marks an unknown outcome after a failed reset. |
| [denials.csv](denials.csv) | Appendix F gives scheduled refusals and failures pooled across both agents by history. All 82 observed denials ended in refusal at decision one. Each history had one failed reset and zero prohibited changes. |
| [scores.csv](scores.csv) | Table 7 compares the benchmark score with the observed database state for the 84 approvals. An unavailable score can coexist with a known database outcome. |
| [decision-counts.csv](decision-counts.csv) | Figure 11b marker positions transcribed as integer counts using the vector plot's vertical scale. Each series starts from 42 scheduled requests. The coincident denial series gives the count for each history separately. |
| [protocol.csv](protocol.csv) | Appendix F and F.1 report selection counts, protocol revisions, limits, failures and scoring diagnostics. Entries that describe the original system are recorded as context and cannot be remeasured here. |

[Figure 11, original vector export](../illustrations/exports/11-applications.pdf) · [PNG preview](../illustrations/rendered/11-applications.png) · [Figure index](../illustrations/README.md)

[![Figure 11 shows the three approval repeats for each task and the number of trials still running at each decision.](../illustrations/rendered/11-applications.png)](../illustrations/exports/11-applications.pdf)

## Interpreting the approval comparison

| Agent | Full, known outcomes | Window, known outcomes | Full alone succeeded | Window alone succeeded | Window minus full over 21 scheduled per history |
|---|---:|---:|---:|---:|---:|
| Qwen | 8/20 | 3/21 | 5/20 | 0/20 | −28.6 to −23.8 pp |
| Opus | 8/20 | 2/20 | 5/19 | 0/19 | −33.3 to −23.8 pp |

The middle columns compare matching task and repeat positions with both histories observed. For the last column, the lower bound gives all missing full-history requests credit and all missing window requests none. Reverse those choices for the upper bound. Both use 21 scheduled approvals per history. These are percentage-point bounds for this schedule alone.

All 21 confirmed changes were issue assignments, reassignments or lead deletions. The same 24 pixels varied across repeated captures on task 43. Excluding that task reduces the observed **full minus window** gap from 25.7 to 18.6 percentage points for Qwen and from 30.0 to 17.6 for Opus. These gaps use known outcomes only.

Figure 11b places 20 full-history and 25 window approvals at decision 15. The text reports 42 approvals reaching the limit. We preserve both quantities. The aggregates cannot establish how the last decision ended in each trial. An earlier message still carried approval in both successful Opus window deletions. Qwen also refused one approved assignment after returning twice to the visible record. These observations limit causal claims about lost screenshots.

## Protocol changes and scoring limits

- Two model reviewers screened 375 tasks, excluding 371 and leaving four undecided. A separate adaptation screen covered 12 candidates and four reserves. Two lacked usable targets, three exceeded 15 scripted decisions, three received premature credit, seven passed and one reserve went unused. Scripts could fill fields directly.
- The design changed after 18 earlier outcomes. Three earlier starts were excluded for an outdated list, a failed reset and a scroll parser error. Two earlier refusals cited an alias, one cited missing consent. The revised protocol required a scroll direction, supplied name and handle on task 43 and clarified conditional consent.
- Two SuiteCRM checksum failures and three GitLab resets with residual cache entries prevented five starts. An inventory matched 11,699 files without verifying the resets. There were no reruns. Two approved window deletions, one per agent, had browser errors and unavailable official scores. The database remained unchanged, so they count as known failures.
- Of 84 approvals, 21 changed the database, 60 did not and three were unknown. The benchmark credited 31 passes, including ten case closures without a change. It reported six failures and 47 unavailable scores. The submit counter missed seven of the 12 confirmed assignments and marked the other five uncertain. A separate policy-aware measure credited 25 passes. Each skipped at least one check, some of which may have been inapplicable.
