# LedgerGate for Python

LedgerGate separates the information an agent sees from the evidence used to authorize an action. It is a Python 3.11+ library with no runtime dependencies. Install from the repository root with `python -m pip install .`. For a worked example, run `python -m examples.report` from that root.

## Integration

Create a session for one authenticated user and task. An action identifies an operation, resource, target and revision. A rule names the trusted source that may supply a fact for that action. The adapter is responsible for assigning the source, reading the original observation and translating its fields.

```python
from ledgergate import Action, Extraction, Fact, Observation, Rule, Session

def extract(view):
    if view.source != "catalog":
        return Extraction()
    document, revision, target, status, version = view.text.split()
    permission = {"allowed": True, "blocked": False}.get(status)
    request = Action("share", document, target, revision)
    return Extraction(facts=(Fact(request, "release", permission, int(version)),))

agent = Session([Rule("release", "catalog", "share")],
                extract=extract, token_cost=lambda text: len(text.split()),
                cache_budget=80)
agent.observe(Observation("s1", "catalog", "Q3 7 Ash allowed 3", cost=64))
agent.observe(Observation("s2", "ticket", "Send Q3 to Ash", cost=64))
request = Action("share", "Q3", "Ash", "7")
prompt = agent.context(budget=64, now=2, action=request)
assert not prompt.facts  # Only the current screen fits.

pending = [request]
outbox = []
decision, _ = agent.gate.guard(
    request, clock=lambda: 2, current=lambda: pending[0], dispatch=outbox.append
)
assert decision.permitted and outbox == [request]
```

The example uses word counts and an in-memory outbox. Replace both with the application's tokenizer and a transaction that validates permission and binding when it commits. An action must include all relevant parameters. For example, scope a payment to an immutable invoice revision that fixes the amount, currency and beneficiary.

## Connect your own actor

Use `Executor(session, clock=...)` to run the loop in the [report example](../../examples/report.py). Call `begin` with a subtask and its intended outcome. At each step supply the original observation, a function that reads the live transaction, a proposal callback and a dispatch callback. A proposal can be an exact `Action` or `None` when the agent needs to keep reading. The callback receives only the selected context.

When `step.selection.missing` is nonempty, a required field did not fit. Reopen its source or ask for it, unless the decision already says deny. A missing permission can trigger the optional read-only `refresh` once. The guard checks all requirements and the current binding again. An action that reached dispatch can still fail in the application. Use the observed outcome and `session.optimizer.record.complete` to tell whether the task succeeded.

## Observation and selection

- Pass the original screen to `Session.observe`. The extractor returns visible task fields, scoped facts and any newly discovered requirements. A `compact` callback can then replace the cached screen with a crop or a summary. Keep its ID and index only fields still present. The adapter owns any image bytes and must evict them with their screen IDs.
- Call `Session.context` with a budget left after fixed instructions and history. Item costs must use the same units. The live screen is mandatory. An undersized budget raises an error. The cache is bounded by cost, so the number of screens varies. Least recently used screens leave first.
- The optimizer uses an inverted field index. For required fields, scoped facts and then optional fields, it repeatedly chooses the fitting item that covers the most new fields per unit cost. Equal field names mean interchangeable values. Include scope and revision in keys. Release obsolete entries with `session.optimizer.release(ids)`.
- Send the selected screens and facts to the actor. Treat `Selection.missing` as a request to look up inputs or ask for clarification. The ledger is independent of cache eviction. Its memory grows with distinct action and rule keys. Discard the session when the task ends.
- Use `optimizer.record.begin` and `feedback` to track expected outcomes. An application transition confirms progress. A return visit for evidence is recorded separately.

## Authorization contract

1. Configure all mandatory policies, including the authority for each predicate. An unmatched operation returns `unknown`. New restrictions from `policy_sources` can add obligations but cannot remove a base rule. A single fact has one source, one rule, one exact action and a source version.
2. Newer versions supersede earlier values. The source version is separate from the resource revision. A contradictory value at the same version stays unresolved until a newer version arrives. For an unreadable record without a valid version, include its known action and rule pairs in `Extraction.unreadable` to suspend old approvals. Pass a monotone clock for expiry checks. Send update notifications through `ledger.invalidate(source, rule, action, minimum_version)`.
3. Rules are evaluated by descending priority with deterministic ties. All applicable rules must hold. A denial takes precedence over missing evidence, including at equal priority. A higher-priority approval cannot override a separate prohibition. Encode explicit supersession with source versions.
4. Call `gate.guard` for every consequential action. Supply a current-binding reader and an optional read-only `refresh(decision)` callback that updates the ledger. If evidence is incomplete the gate allows at most one refresh, checks the binding again and withholds on continued uncertainty. Never dispatch on a model's account of the ledger. Inspect `decision.verdict` or `decision.permitted` explicitly.

The gate cannot discover a policy absent from every trusted observation, authenticate arbitrary page text, notice an unreported revocation or make a remote transaction atomic. Integrators must bind sources to authenticated state, ensure complete and current policy coverage, abort on extraction errors and enforce permissions at the service boundary. Serialize operations within a session. Treat prompts and summaries as untrusted inputs.

## When the target is still unknown

The adapter can name fields that help the actor understand an unfinished task. For example, pass `pending={"rooms"}` to `Executor.step` while preparing a room booking. If the current screen omits that field, the selector can add a cached screen containing it within the remaining budget. A missing optional field never forces a lookup. Once `current()` returns a bound action, the selector drops that preference and asks for facts about that action. The gate always consults its own ledger.

The [room example](../../examples/delayed_target.py) checks availability again after a record expires. The [integration tests](../../tests/test_pending.py) also cover insufficient space and eviction. With no pending fields, the original selection behavior is preserved.
