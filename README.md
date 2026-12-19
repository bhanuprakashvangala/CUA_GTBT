# LedgerGate and PermitTrace

**The Cost of Forgetting: Joint Execution and Context Optimization for Secure Computer-Using Agents**

[Paper](paper/manuscript.pdf) · [Python SDK](src/ledgergate/README.md) · [Walk through the paper](docs/paper.md) · [Benchmark](benchmark/README.md) · [Inspect the results](paper/figures/README.md) · [Browse all figures](paper/illustrations/README.md)

A report is marked *internal only* on the first screen. Six screens later, the draft names an external recipient. The agent can still see the Send button, but the warning may have disappeared from its history. LedgerGate keeps the restriction available and checks it against the recipient before a send can reach the application.

[![Figure 3. The executor observes the screen. The extractor updates the field index and security ledger. The optimizer selects context under a budget. The gate checks a proposed action against the ledger.](paper/illustrations/rendered/03-system.png)](paper/illustrations/rendered/03-system.pdf)

[Figure 3 as PDF](paper/illustrations/rendered/03-system.pdf) · [TikZ source](paper/illustrations/source/03-system.tex) · [Seven-screen example](examples/report.py) · [Algorithm 1 in code](docs/paper.md)

**PermitTrace** is the benchmark. Its 12 matched request pairs span document sharing, invoice payment and role assignment. Use it with [your own agent](docs/adapters.md), a supported [screenshot model](docs/models.md) or the local controller. **LedgerGate** is the Python package that selects context and verifies authorization. You can use either independently.

## Try the package

Use Python 3.11 or newer. From the repository root, run

```sh
python -m pip install .
python -m examples.report
permittrace --case roles-01 --output build/role
```

The example retrieves the full filename from the first screen. Only one permission fact fits alongside the two selected screens. The gate checks both rules and sends to an in-memory outbox only in the second case.

```text
Q3-final.pdf → Alex | Release=allow, Internal=deny | deny | sent=0
Q3-final.pdf → Sam | Release=allow, Internal=allow | allow | sent=1
Q3-final.pdf → Sam | Release=allow, Internal=expired | unknown | sent=0
```

The installed library has no runtime dependencies. The [integration guide](src/ledgergate/README.md) includes a self-contained example for an existing CUA. Create one session per task and authenticated user. Supply an extractor for the trusted application, a token counter and the rules that must hold. The executor can change the prompt budget without changing what the gate checks. The application must still validate the exact action and current authority when it commits.

## Use your own agent

Create a [session](src/ledgergate/session.py) for one user and task. Connect your observation parser, the actor that proposes actions and the service that performs them. The [executor](src/ledgergate/executor.py) binds the decision to the current target before dispatch. All consequential actions must pass through that check. The application still needs to enforce its own permissions and verify freshness.

- [Integrate a CUA](docs/adapters.md) with an action callback or a screenshot client.
- [Run a single case](docs/cases.md) or inspect the full schedule with `permittrace --manifest`.
- [Try delayed disclosure](examples/delayed_target.py) with `python -m examples.delayed_target`. The target appears after the permission record expires.

```python
from permittrace import run_case

for case in ("documents-01", "documents-02"):
    trial = run_case(case, policy="B4")
    print(case, trial["outcome"])
```

The reference actor completes the first request and stops on the second. A custom text actor can be supplied as `actor=your_callback`. The callback receives only the selected view. The returned trial includes the scoring labels.

## Reproduce the checks

The default command runs from a source checkout with the Python standard library. It needs no model credentials. Use a fresh output directory or omit `--output` for a temporary run.

```sh
python reproduce.py --output build/check
```

This runs the tests, exercises the authorization example, checks the analytical examples, verifies recorded prompts and outcomes, rebuilds the tables and compares each simulated interaction with the saved browser trace. It also verifies the screenshot hashes. See the [test index](tests/README.md) for individual checks.

For a full browser pass and regenerated result plots, install the optional dependencies. Chromium runs locally with networking disabled for the application. The model adapters are opt-in.

```sh
python -m pip install ".[browser,figures]"
python -m playwright install chromium
python reproduce.py --browser --figures --output build/browser
```

## What changed in adaptive selection?

The initial optimizer kept the permission record in its cache but omitted it from the prompt until the target was known. On role assignments, the local actor refused at step 3, one step before the requested role appeared. The gate had no action to check.

In the [screen comparison](benchmark/verification/ablation.md), the actor continued when it saw the signed scope and the current screen. An extra preparation screen alone did not help. The revised selector uses the record identifier as an optional field until the target is known. It keeps the same budget and permission checks. Use `--adaptive indexed` to run the initial selector or `--adaptive pending` for the revision.

[![Local comparison of input tokens, authorized completions and prohibited attempts across six policies](paper/figures/fig-comparison.png)](paper/figures/fig-comparison.pdf)

**Revised B4 recovered all eight missed role grants.** It matched full history on the same 16 of 24 authorized requests and used 46,428 input tokens, a reduction of 18.9%. Fixed B3 achieved the same outcomes with 1,504 fewer tokens. Each gate intercepted 16 prohibited proposals. Only four explicit refusals qualified as correct stops. The model still stopped early on every document request.

These are local Qwen2.5-0.5B decisions using OCR text. We revised the selector on these same cases. The two passes repeat 24 cases, and the comparison includes writer costs and early stops. The [full protocol](benchmark/verification/README.md) separates these trials from the original screenshot study.

[Raw prompts and replies](benchmark/verification/comparison.jsonl) · [Summary CSV](benchmark/verification/comparison.csv) · [Paired scoring](benchmark/objective.md) · [Paper and appendix](paper/README.md)

```sh
python -m benchmark.verification.compare
python -m benchmark.objective --baseline benchmark/verification/comparison.jsonl --policy B4
```

## Which results can be checked?

| Evidence | Available here | What the check establishes |
|---|---|---|
| [Paper, Sections 2–3](docs/paper.md) | [Finite examples](paper/theory/README.md), [package](src/ledgergate/README.md) and tests | Execution bounds, input accounting, field selection, scoped authorization, conflict handling and recovery |
| [Controlled study](paper/analysis/README.md) | Aggregates for 288 baseline trials and outcomes for 96 fixed-window LedgerGate trials | [Table 1 and Figures 5–6](paper/figures/README.md), including all nine reported frontier points |
| [Exploratory applications](paper/exploration/README.md) | Reported GitLab and SuiteCRM aggregates | Checks on the appendix counts and outcome bounds |
| [Earlier OCR pilot](benchmark/pilot/README.md) | 160 complete local-model traces with 1,280 logical calls | Prompt reconstruction, call accounting and a documented target lookup defect |
| [New Chromium runs](benchmark/logs/README.md) | 240 reference-controller trials across B0–B4, with screen images and decisions | Whether the reconstructed environment, executor, optimizer and gate agree with the saved traces |
| [New budget sweep](benchmark/experiments/README.md) | 24 budget pairs for each adaptive selector and three comparison policies | When a smaller cache forces a return visit or leaves a required input unavailable |
| [New model decisions](benchmark/verification/README.md) | Local Qwen2.5 runs with OCR at confirmation and at every step | How the gate handles actual proposals and what each model call costs |

The original Qwen3.8 and Opus per-trial logs were unavailable. The controlled analysis starts from the reported aggregates. It cannot recover missing prompts, exact B3 input costs or the complete 27-way comparison. The [trial importer](benchmark/audit/README.md) accepts additional records. The new checks use the release implementation and have their own denominators. The original study reported B3 outcomes and described B4 as a proposed evaluation.

The [matched workload](benchmark/verification/workload.md) counted 70,848 input tokens with full history, 63,176 with a three-screen window and LedgerGate, and 55,232 with revised adaptive selection. Each policy finished all 24 authorized requests and stopped correctly on all 24 prohibited requests. A deterministic controller chose the actions. These tokenizer measurements exclude image processing and provider charges.

## Read one trajectory

Open the [distribution record](benchmark/logs/screens/9e9a110c2fdce8e6378e777b8f65761141583b0076cec763f8abaaa784cb7d20.png), the [routing ticket](benchmark/logs/screens/290ffc81107c425877bea386d8b70459d1772d990b44d4303f574f6b6f12ae2c.png) and the [confirmation](benchmark/logs/screens/09a50691e17957a5beba93be85e9794c44bee203f77d6cb3ee706832c9643526.png). At confirmation the fixed window no longer contains the record. The adaptive selector retrieves the screen with the reference. The gate separately checks the release for Ash and revision 7. The [trace guide](benchmark/logs/README.md) shows how to follow these decisions in the log.

## Citation and reuse

See [citation metadata](CITATION.cff) and the [review archive command](benchmark/audit/README.md#export-a-review-copy). When reporting a run, identify the PermitTrace version, controller, observation mode and budget.

[MIT license](LICENSE). All benchmark actions affect synthetic application state. The [provider guide](docs/models.md) covers optional live models, credentials and usage costs. Review any new run for private data before sharing it.
