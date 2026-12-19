# Tests

Install the package with `python -m pip install .`, then run `python -B -m unittest discover -s tests -v` from the repository root. The suite uses the standard library and synthetic fixtures. Provider requests are mocked. No models or browsers are needed.

| Test file | Coverage |
| --- | --- |
| [test_security.py](test_security.py) | Scoped authority, order, conflicts, expiry, updates, one refresh and binding at dispatch |
| [test_pending.py](test_pending.py) | Budget, eviction and target disclosure for unresolved requests |
| [test_comparison.py](test_comparison.py) | Six-policy replay, per-case constraints, writer usage and paper totals |
| [test_ablation.py](test_ablation.py) | Role prompts and observations at steps 3 through 6 |
| [test_objective.py](test_objective.py) | Pairing, cost validation and observed feasibility |
| [test_cases.py](test_cases.py) | Catalog, single-case API and schedule manifests |
| [test_context.py](test_context.py) | Field indexing, eviction order, token budgets, overlapping fields and execution feedback |
| [test_workflows.py](test_workflows.py) | Paired cases, the five strategies, early stops, denied dispatches, role membership, invoice order and writer interruptions |
| [test_models.py](test_models.py) | Screenshot message format, usage reporting and transport errors |
| [test_analysis.py](test_analysis.py) | Aggregate consistency, frontiers, workflow deltas and the paper table |
| [test_pilot.py](test_pilot.py) | Recorded pilot integrity and replay |
| [test_imports.py](test_imports.py) | Incomplete schedules, unavailable costs and paired scoring |
| [test_theory.py](test_theory.py) | Analytical bounds, observation selection and cost formulas |

Additional tests cover the [packaged executor](test_executor.py), [adaptive sweep](test_sweep.py), [appendix arithmetic](test_appendix.py), [exploratory counts](test_exploration.py), [custom agents](test_adapters.py), [coordinates](test_coordinates.py), and [tokenized workload](test_workload.py).

For a complete check against the archived controller traces, use `python reproduce.py`. Add `--browser` to use a fresh Chromium context for each trial and `--figures` to regenerate the result plots. See the [root instructions](../README.md).

[Local model checks](test_verification.py) reconstruct actor prompts and decisions using the recorded replies. Run `LEDGERGATE_BROWSER_TEST=1 python -m unittest tests.test_coordinates` with Playwright and Chromium to check both coordinate conventions and confirm that denied clicks never fire.
