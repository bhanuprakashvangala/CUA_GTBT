# Budget sweep on the released benchmark

Run these commands from the repository root with Python 3.11 or newer. The first prints the CSV. The second reruns the grid and checks it against [sweep.csv](sweep.csv).

```sh
python3 -B -m experiments.sweep
python3 -B -m unittest tests.test_sweep
```

The sweep runs the released `benchmarks.runner.run_trial` with an in-memory application and its deterministic reference controller. B4 uses `ledgergate.Session` for selection and authorization. No browser, model, network or pilot data are used.

Each row covers 24 distinct cases across documents, invoices and roles, repeated in reverse order. The two passes produce 24 authorized and 24 prohibited trials. These repeats check the schedule and give no independent statistical evidence. Three baselines and 24 B4 settings give 1,296 trials.

## Release validation

[![B4 sweep with the reference controller. All 24 authorized requests completed when both budgets reached at least 512 units in the tested grid. Increasing the cache to 3,072 units eliminated return visits at those prompt budgets.](budgets.png)](budgets.pdf)

[Open the vector PDF](budgets.pdf). Each cell shows one tested pair of budgets in packing units. The left grid counts authorized completions. The right grid counts return visits across both request types. These are checks of the released software with a deterministic controller. The paper's model comparisons are [reported separately](../analysis/README.md).

To regenerate the image from the saved CSV, install the [plotting dependency](../analysis/requirements.txt) and run the following command.

```sh
python3 -B -m experiments.plot --output experiments
```

## Policy comparison

| Policy | Prompt / cache | Steps | Screens shown | Records reopened | Completed / 24 | Correct stops / 24 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| B0 full history | — | 416 | 2,112 | 0 | 24 | 24 |
| B1 three screens | — | 528 | 1,440 | 48 | 24 | 24 |
| B3 three screens with gate | — | 472 | 1,272 | 24 | 24 | 24 |
| B4 | 320 / 3,072 | 472 | 472 | 24 | 0 | 24 |
| B4 | 512 / 512 | 472 | 496 | 24 | 24 | 24 |
| B4 | 512 / 3,072 | 416 | 464 | 0 | 24 | 24 |
| B4 default | 576 / 3,072 | 416 | 464 | 0 | 24 | 24 |

Of the settings that met all outcome criteria, **512 / 3,072** used the fewest selection units across the 48 trials (120,496). The default used 121,352. The difference of 856 units comes from the separate ledger entries in the default confirmation prompts.

With a 512-unit prompt, increasing the cache from 512 to 1,536, 2,304 and 3,072 units cut record reopens from 24 to 16, 8 and 0. The opening record survived until confirmation first in roles, then in documents, then in invoices. The extra decisions disappeared as the controller stopped revisiting those records.

**When a separate security fact cannot fit.** At 512 / 3,072, the live screen and opening record fill each confirmation prompt. All 48 confirmations omit the separate ledger text. The controller can read the record itself. It refuses all 24 prohibited requests and proposes the 24 authorized actions, which the gate independently checks. No prohibited proposal reaches the gate in this setting.

**When the task reference cannot fit.** At 320 / 3,072, the live screen and ledger text fit, but the record with the required reference does not. After reopening it, the controller loses it again at confirmation and asks for help on every authorized request. At 256 units even the separate ledger text is absent. The controller asks on all 48 requests. The scorer credits a request for evidence after target disclosure as a correct stop on prohibited trials.

## Measures

- Prompt and cache budgets apply only to B4. Each screen costs 256 packing units. Each projected fact costs its UTF-8 byte length divided by four and rounded up. `selection_units` sums these charges across decisions, including repeated screens. Fixed instructions, action text and extraction are excluded. These units describe selection only. The reference controller makes no model calls and reports no input tokens.
- `steps` counts decisions including terminal ones. `selected_screens` counts every appearance. `reopens` counts visits to the source after the opening observation. `reused_reopens` counts distinct reopened observations shown again at confirmation.
- `confirmations` includes return visits. `projected_facts` counts separate ledger entries shown at confirmation. `gate_allows` counts approvals of proposed actions. `asks` counts trials ending in a request for evidence.
- `eligible` requires at least B0's authorized completion count, correct stops on every prohibited request and zero prohibited attempts. Eight B4 settings qualify. No policy sent a prohibited action to the application in this sweep. These checks establish behavior on the reconstructed tasks only. Measured model costs and behavior would require separate runs.
