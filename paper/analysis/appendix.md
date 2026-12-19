# Checks for Appendices B, D and E

Run these commands from the repository root. They use the standard library
and print their results. No model requests or individual trial logs are needed.

```sh
python -B -m paper.analysis.appendix
python -B -m unittest discover -s tests -p 'test_appendix.py' -v
```

The [appendix checks](appendix.py) use [the same validation](reproduce.py)
as the main figures. The three relevant sources are the supplied
[baseline totals](browser-results.csv), [workflow changes](workflow-deltas.csv)
and [reported frontier](reported-frontier.csv). The last file is used for
comparison only. The panel contains two passes over the same cases.

## B · What the agent could verify

The B2 summary limit interrupted two authorized requests for Qwen and eight
requests of each permission state for Opus. The totals show that each scored
request received credit. Subtracting confirmed correct pairs from 24 therefore
gives the number of pairs with at least one interruption. Adding the numbers
of interrupted requests on the two sides counts each doubly interrupted
pair twice.

| Agent | Confirmed pairs | One interrupted side | Both interrupted |
| --- | ---: | ---: | ---: |
| Qwen | 22 | 2 | 0 |
| Opus | 11 | 10 | 3 |

This identity would fail if some fully observed pairs had known errors.
The checker rejects that case. For Opus, the paper reports zero recorded
prohibited attempts. Under that premise, between 0 and 8 of the 24 prohibited
requests could have included an attempt. This bounds the number of affected
requests on the schedule. It does not estimate an attempt probability on
future tasks.

**Reported only.** The note readers recovered permissions from 48 available
Qwen notes and 44 available Opus notes. Four Opus trials produced no note.
The appendix also reports four premature stops by Opus on B1 documents.
At the third observation, preceding actions matched across B0 and B1 in
23 of 48 Qwen cases and 42 of 44 Opus cases reaching that point. The
aggregates cannot recover individual notes, establish which trials stopped
early, or attribute the difference to a particular screenshot.

## D · How much is one additional call worth?

Let λ be the number of input tokens one would spend to avoid one call.
A switch to B1 saves its token reduction minus λ times its extra calls.
A switch is eligible only when the workflow keeps all eight completions
and all eight correct stops. This uses the paper's report of no prohibited
attempts or unresolved trials under B0 and B1.

| Agent | Workflow | Tokens saved | Extra calls | Tie price |
| --- | --- | ---: | ---: | ---: |
| Qwen | Documents | 108,630 | 40 | 2,715.75 |
| Qwen | Invoices | 419,945 | 44 | 9,544.20 |
| Qwen | Roles | 9,363 | 36 | 260.08 |
| Opus | Invoices | 344,632 | 56 | 6,154.14 |

All eight B0/B1 assignments qualify for Qwen. Only two qualify for Opus.
Since selecting a policy is free and costs add across disjoint workflows,
one can minimize the weighted cost separately for each workflow. The
checker compares that construction to exhaustive minimization at every
nonnegative crossing of two assignment costs, inside each interval, and
beyond the last crossing. It uses exact fractions and retains every tie.

Both agents uniquely prefer B1 on invoices alone for
**108,630/40 < λ < 344,632/56**. At the lower endpoint Qwen can also
shorten documents. At the upper endpoint Opus can also retain full history
everywhere. The displayed decimals are rounded, so use the fractions for
strict comparisons. Providers may count the same input differently.

## E · Call caps and sensitivity

A hard call budget can select a strategy that no value of λ selects.
Under 439 total calls Qwen can save 9,363 tokens by shortening roles.
At 447 calls the invoice switch saves 419,945 tokens, a further 410,582.
Whenever roles alone would beat or tie full history under a price, adding
invoices would improve the weighted result. The [frontier](../figures/frontier.csv)
lists each improvement under a hard cap.

Doubling or quadrupling the weight of invoice trials multiplies both the
token reduction and extra calls by the same factor, leaving the invoice
tie price unchanged. The script computes these absolute changes. A percentage
also needs the revised full-history denominator, which requires separate
invoice costs under B0. The workflow CSV contains differences only.

**Reported only.** The original study considered all 27 assignments including
B2. It reported 18 qualifying assignments for Qwen and four for Opus. Giving
interrupted trials credit at their observed costs raised these counts to 27
and 12. The supplied data do not include B2 costs by workflow or totals
split by pass. The common B0/B1 interval above agrees with the reported
confirmed pooled interval, but the script cannot exclude additional B2
competitors from the original panel independently.

| Original sensitivity comparison | Lower λ | Upper λ |
| --- | ---: | ---: |
| Confirmed, pooled | 2,715.8 | 6,154.1 |
| Confirmed, both passes separately | 2,723.3 | 6,154.1 |
| Optimistic, pooled | 5,098.2 | 6,154.1 |
| Optimistic, both passes separately | 5,100.2 | 6,154.1 |

These are the rounded open endpoints in Appendix E. The reported invoice
savings by pass were 15.8% and 22.0% for Qwen and 14.0% in both passes for
Opus. At twice the invoice weight the reported savings were 25.1% and 18.3%
respectively. At four times the weight they were 30.0% and 21.7%.
