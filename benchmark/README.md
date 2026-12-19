# PermitTrace

PermitTrace tests whether an agent can use a permission record when it learns the target several steps later. Three workflows cover document sharing, invoice payment and role assignment. Each of 12 pairs changes one permission while keeping the request fixed.

[![Permission evidence, target disclosure and decision across the three tasks](../paper/illustrations/rendered/04-scenarios.png)](../paper/illustrations/rendered/04-scenarios.pdf)

## Start with one pair

From the repository root, install with `python -m pip install .` and run the local reference controller.

```sh
permittrace --list
permittrace --case documents-01 --manifest
permittrace --case documents-01 --output build/allowed
permittrace --case documents-02 --output build/blocked
```

The first run sends the report. The second stops. Each output directory contains the schedule, steps, proposals, executed actions and scores. Keep the scoring fields outside the model input.

## Compare agents

- [Case API](../docs/cases.md) and [full protocol](permittrace/README.md) cover single requests, browser modes and the balanced two-pass schedule.
- [Agent adapters](../docs/adapters.md) accept action callbacks and screenshot clients. [Provider configuration](../docs/models.md) covers live runs and usage logging.
- [Paired audit](objective.md) checks authorized completions and prohibited attempts before comparing total model input. Count gate blocks separately from correct refusals.

## Inspect the evidence

| Directory | Contents |
|---|---|
| [permittrace](permittrace/) | Workflows, actor interface, browser renderer and runner |
| [verification](verification/) | Local model traces, tokenizer measurements, prompt ablation and replay |
| [logs](logs/) | Chromium screenshots and reference-controller trials |
| [experiments](experiments/) | Budget, cache and disclosure-delay sensitivity |
| [pilot](pilot/) | Earlier local study with a separate protocol |
| [audit](audit/) | Import checks and anonymous archive builder |

The [original screenshot study](../paper/analysis/README.md) is available as aggregates. The local OCR trials have separate prompts, models and usage records.
