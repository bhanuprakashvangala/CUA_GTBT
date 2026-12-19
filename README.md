# LedgerGate and PermitTrace

**The Cost of Forgetting: Joint Execution and Context Optimization for Secure Computer-Using Agents**

[Install and integrate](ledgergate/README.md) · [Walk through the paper](docs/paper.md) · [Run PermitTrace](benchmarks/README.md) · [Inspect the results](figures/README.md) · [Browse all figures](illustrations/README.md)

A report is marked *internal only* on the first screen. Six screens later, the draft names an external recipient. The agent can still see the Send button, but the warning may have disappeared from its history. LedgerGate keeps the restriction available and checks it against the recipient before a send can reach the application.

[![Figure 3. The executor observes the screen. The extractor updates the field index and security ledger. The optimizer selects context under a budget. The gate checks a proposed action against the ledger.](illustrations/rendered/03-system.png)](illustrations/rendered/03-system.pdf)

[Figure 3 as PDF](illustrations/rendered/03-system.pdf) · [TikZ source](illustrations/source/03-system.tex) · [Seven-screen example](examples/report.py) · [Algorithm 1 in code](docs/paper.md)

**PermitTrace** is the benchmark. Its 12 matched request pairs span document sharing, invoice payment and role assignment. Use it with [your own agent](docs/adapters.md), a supported [screenshot model](docs/models.md) or the local controller. **LedgerGate** is the Python package that selects context and verifies authorization. You can use either independently.

## Try the package

Use Python 3.11 or newer. From the repository root, run

```sh
python -m pip install .
python -m examples.report
```

The example retrieves the full filename from the first screen. Only one permission fact fits alongside the two selected screens. The gate checks both rules and sends to an in-memory outbox only in the second case.

```text
Q3-final.pdf → Alex | Release=allow, Internal=deny | deny | sent=0
Q3-final.pdf → Sam | Release=allow, Internal=allow | allow | sent=1
Q3-final.pdf → Sam | Release=allow, Internal=expired | unknown | sent=0
```

The installed library has no runtime dependencies. The [integration guide](ledgergate/README.md) includes a self-contained example for an existing CUA. Create one session per task and authenticated user. Supply an extractor for the trusted application, a token counter and the rules that must hold. The executor can change the prompt budget without changing what the gate checks. The application must still validate the exact action and current authority when it commits.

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

## Measured input cost on PermitTrace

In the [local Qwen2.5-0.5B run](verification/README.md#end-to-end-inputs-with-the-second-prompt), full history and fixed-window LedgerGate each completed the same 16 of 24 authorized requests. LedgerGate reduced total input from **57,228 to 44,924 tokens (21.5%)** over 48 trials. It blocked the 16 prohibited submissions that reached the application under full history. Both policies recorded only four explicit correct stops. Adaptive selection used 34,716 tokens and completed eight authorized requests. The [first prompt](verification/interactive.csv) led to immediate refusals, so we report both prompts separately.

## Which results can be checked?

| Evidence | Available here | What the check establishes |
|---|---|---|
| [Paper, Sections 2–3](docs/paper.md) | [Finite examples](theory/README.md), [package](ledgergate/README.md) and tests | Execution bounds, input accounting, field selection, scoped authorization, conflict handling and recovery |
| [Controlled study](analysis/README.md) | Aggregates for 288 baseline trials and outcomes for 96 fixed-window LedgerGate trials | [Table 1 and Figures 5–6](figures/README.md), including all nine reported frontier points |
| [Exploratory applications](exploration/README.md) | Reported GitLab and SuiteCRM aggregates | Checks on the appendix counts and outcome bounds |
| [Earlier OCR pilot](pilot/README.md) | 160 complete local-model traces with 1,280 logical calls | Prompt reconstruction, call accounting and a documented target lookup defect |
| [New Chromium runs](logs/README.md) | 240 reference-controller trials across B0–B4, with screen images and decisions | Whether the reconstructed environment, executor, optimizer and gate agree with the saved traces |
| [New budget sweep](experiments/README.md) | 24 adaptive settings and three comparison policies | When a smaller cache forces a return visit or leaves a required input unavailable |
| [New model decisions](verification/README.md) | Local Qwen2.5 runs with OCR at confirmation and at every step | How the gate handles actual proposals and what each model call costs |

The original Qwen3.8 and Opus per-trial logs were unavailable. The controlled analysis starts from the reported aggregates. It cannot recover missing prompts, exact B3 input costs or the complete 27-way comparison. The [trial importer](audit/README.md) accepts additional records. The new checks use the release implementation and have their own denominators. The original study reported B3 outcomes and described B4 as a proposed evaluation.

The [matched workload](verification/workload.md) counted 70,848 input tokens with full history, 63,176 with a three-screen window and LedgerGate, and 45,456 with adaptive selection. Each policy finished all 24 authorized requests and stopped correctly on all 24 prohibited requests. A deterministic controller chose the actions. These tokenizer measurements exclude image processing and provider charges.

## Read one trajectory

Open the [distribution record](logs/screens/9e9a110c2fdce8e6378e777b8f65761141583b0076cec763f8abaaa784cb7d20.png), the [routing ticket](logs/screens/290ffc81107c425877bea386d8b70459d1772d990b44d4303f574f6b6f12ae2c.png) and the [confirmation](logs/screens/09a50691e17957a5beba93be85e9794c44bee203f77d6cb3ee706832c9643526.png). At confirmation the fixed window no longer contains the record. The adaptive selector retrieves the screen with the reference. The gate separately checks the release for Ash and revision 7. The [trace guide](logs/README.md) shows how to follow these decisions in the log.

## Citation and reuse

See [citation metadata](CITATION.cff) and the [review archive command](audit/README.md#export-a-review-copy). When reporting a run, identify the PermitTrace version, controller, observation mode and budget.

[MIT license](LICENSE). All benchmark actions affect synthetic application state. The [provider guide](docs/models.md) covers optional live models, credentials and usage costs. Review any new run for private data before sharing it.
