# Release history

## 0.2.0

- The adaptive selector can request an optional field while the action target is still unknown. The application adapter names that field. The selector only considers screens that fit after the current screen, required task inputs and scoped facts.
- PermitTrace uses this option by default. Pass `--adaptive indexed` to reproduce the earlier selection rule. Both versions use the same independent gate.
- The [six-policy comparison](benchmark/verification/README.md) records actor and writer inputs, and the [role prompt study](benchmark/verification/ablation.md) isolates the early refusal. The [paired auditor](benchmark/objective.md) checks the two observed constraints separately from cost.
- Install the library and benchmark together with `python -m pip install .`. Existing `ledgergate` imports still work. Use `permittrace` instead of the former `python -m benchmarks` command.
- The [library](src/), [benchmark](benchmark/) and [paper](paper/) now have separate entry points. The paper includes the original results and the local replication.

## 0.1.0

Initial field index, versioned ledger, authorization gate and release of the three paired workflows. The [original four-policy log](benchmark/verification/phased.jsonl) retains the original B4 label.
