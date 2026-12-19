# Python library

[LedgerGate](ledgergate/README.md) handles selection, permission checks and dispatch for one user and task. The package has no third-party runtime dependencies.

| Module | Responsibility |
|---|---|
| [executor.py](ledgergate/executor.py) | Submit a proposed action through the gate and record the observed effect. |
| [session.py](ledgergate/session.py) | Extract facts before compression and request only the context relevant to this step. |
| [context.py](ledgergate/context.py) | Index fields, select screens and evict cached items under a budget. |
| [security.py](ledgergate/security.py) | Track scoped policy evidence, reject stale or conflicting records and check every required rule. |

Start with [a delayed target](../examples/delayed_target.py) or [the seven-screen example](../examples/report.py). The [benchmark](../benchmark/README.md) is a separate consumer of this library.
