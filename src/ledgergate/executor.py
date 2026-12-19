"""One task's observation, selection, proposal and guarded dispatch loop."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .context import Screen, Selection
from .security import Action, Decision, Observation, Verdict
from .session import Session


@dataclass(frozen=True, slots=True)
class Step:
    """A proposal can be blocked or dispatched without completing the task."""

    selection: Selection
    decision: Decision | None = None
    outcome: str | None = None

    @property
    def dispatched(self) -> bool:
        return self.outcome is not None


class Executor:
    """Drive a Session using adapter-supplied observations and application effects.

    The actor sees only the selected prompt. The trusted application supplies
    the current transaction and the observed outcome. A missing task input is
    returned to the caller for a read-only lookup on a later step.
    """

    def __init__(self, session: Session, *, clock: Callable[[], int]):
        self.session = session
        self.clock = clock

    def begin(self, subtask: str, expected: str) -> None:
        self.session.optimizer.record.begin(subtask, expected)

    def step(
        self,
        observation: Observation,
        *,
        budget: int,
        current: Callable[[], Action | None],
        propose: Callable[[Selection], Action | None],
        dispatch: Callable[[Action], str],
        required: Iterable[str] = (),
        optional: Iterable[str] = (),
        pending: Iterable[str] = (),
        release: Iterable[str] = (),
        compact: Callable[[Screen], Screen] | None = None,
        refresh: Callable[[Decision], None] | None = None,
    ) -> Step:
        """Observe one screen. Only dispatch a complete, current, allowed request.

        Return None from propose to keep reading. A dispatch callback must
        return the observed application outcome. Bind this callback to one
        checked operation and validate everything again at the service.
        """
        session = self.session
        record = session.optimizer.record
        if not record.subtask or record.complete:
            raise RuntimeError("Begin an unfinished subtask before stepping")
        session.optimizer.release(release)
        session.observe(observation, compact=compact)
        bound = current()
        visible = session.context(
            budget=budget,
            now=self.clock(),
            action=bound,
            required=required,
            optional=optional,
            pending=pending,
        )
        if visible.missing:
            # Do not request an extra lookup if a policy already rules it out.
            if bound is not None:
                decision = session.gate.check(bound, now=self.clock())
                if decision.verdict is Verdict.DENY:
                    return Step(visible, decision)
            return Step(visible)
        proposed = propose(visible)
        if proposed is None:
            return Step(visible)
        if not isinstance(proposed, Action):
            raise TypeError("An actor must return an Action or None")
        if proposed != bound:
            return Step(
                visible, Decision(proposed, Verdict.UNKNOWN, (), "action changed")
            )

        def recover(reason: Decision) -> None:
            if refresh is not None:
                refresh(reason)
                record.feedback("read", revisit=True)

        decision, outcome = session.gate.guard(
            proposed,
            clock=self.clock,
            current=current,
            refresh=recover if refresh is not None else None,
            dispatch=dispatch,
        )
        if decision.permitted:
            if not isinstance(outcome, str) or not outcome.strip():
                raise TypeError("Dispatch must return an observed application outcome")
            record.feedback(outcome)
        return Step(visible, decision, outcome)
