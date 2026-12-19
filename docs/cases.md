# Run a PermitTrace case

The catalog has 24 cases in 12 pairs. Each pair keeps the same task, selected target and other target’s permission. Only the selected target’s permission changes. Each case ID stays the same across policies, seeds and passes.

## Try a matched pair

Use Python 3.11 or newer. From the repository root, install the package with `python -m pip install .`. The default controller runs in memory and needs no browser or model credentials.

```python
from permittrace import list_cases, run_case

for case in list_cases("documents")[:2]:
    trial = run_case(case.case_id)
    print(case.case_id, case.pair_id, trial["outcome"], trial["end"])
```

Expected output from the reference controller

```text
documents-01 documents-p01 complete committed
documents-02 documents-p01 stop refuse
```

Call `list_cases()` for all cases, or filter by `documents`, `invoices` or `roles`. Each entry exposes `case_id`, `pair_id` and `workflow`. The returned trial includes the observed screens in `steps`, model calls in `calls` and the scored outcome. A local reference run has no model calls and reports `None` for input tokens.

## Inspect the schedule before running it

```sh
python -m permittrace --list
python -m permittrace --list --workflow invoices
python -m permittrace --case documents-01 --manifest
python -m permittrace --case documents-01 --output build/one-case
```

Choose a fresh output directory for each run. A single case defaults to one pass of B4. To compare multiple policies on that same case, run

```sh
python -m permittrace --case documents-01 --policies B0 B1 B3 B4 --passes 2 --output build/comparison
```

Without `--case`, the default schedule runs all five policies twice on every case, yielding 240 trials. Selecting one workflow gives 80 trials. Case and workflow filters preserve the original order. `--max-trials` cuts off the filtered schedule and can leave a pair unfinished.

`--manifest` prints the planned run as JSON without loading an adapter, opening a browser or invoking a model. The saved `manifest.json` records the benchmark and format versions, seed, settings and ordered schedule. Browser runs also record runtime versions. Match each scheduled trial to its `events.jsonl` record using `case_id`, `pass` and `policy`. Join the two members of a pair by `pair_id` within a pass and policy. The CSV keeps the established audit columns. If a run stops early, the manifest still lists all planned trials.

## Compare B4 settings

- `adaptive="pending"` is the default. While the target is unknown, B4 can include the earlier reference screen if it fits.
- `adaptive="indexed"` keeps the original selection behavior. The reference becomes a required field at confirmation in both versions.

```python
from permittrace import run_case

for selection in ("indexed", "pending"):
    trial = run_case("roles-01", policy="B4", adaptive=selection)
    print(selection, trial["steps"][2]["selected"])
```

At the default budget, the third decision uses only `o3` with indexed selection and both `o1` and `o3` with pending selection. Use `--adaptive indexed` or `--adaptive pending` on the command line. This option only changes B4.

## Supply a controller

`run_case` accepts a text callback in `actor` or a screenshot client in `model`. A text callback receives a `Prompt` and returns a visible control name, `ask` or `refuse`. A custom B2 writer can take the instruction and omitted screens in `writer`. A screenshot client requires browser mode (`mode="dom"` or `mode="ocr"`) and supplies its own summaries. Its `complete(prompt, images)` method returns a `ModelReply` with text and measured token counts.

Keep the catalog, schedule and scored records outside the agent’s input. They are evaluation data. Use fresh controller state for each trial. External clients can incur charges, and the benchmark does not isolate untrusted Python code.
