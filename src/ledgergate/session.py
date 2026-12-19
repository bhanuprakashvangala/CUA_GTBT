"""An optional per-task adapter joining observation, selection and authorization."""

from collections.abc import Callable, Iterable

from .context import ContextOptimizer, Screen, Selection
from .security import Action, Extraction, LedgerGate, Observation, Rule


class Session:
    """Own a gate and a bounded observation index for one actor and task.

    Supply a trusted extractor and a text token counter for the chosen model.
    Screen costs are passed in Observation. Reserve fixed input costs before
    calling context(). A query may return fewer facts than the gate checks.
    """

    def __init__(
        self,
        rules: Iterable[Rule],
        *,
        extract: Callable[[Observation], Extraction],
        token_cost: Callable[[str], int],
        cache_budget: int,
        policy_sources: Iterable[str] = (),
    ):
        self.gate = LedgerGate(rules, policy_sources=policy_sources)
        self.optimizer = ContextOptimizer(cache_budget)
        self.extract = extract
        self.token_cost = token_cost

    def observe(
        self,
        observation: Observation,
        *,
        compact: Callable[[Screen], Screen] | None = None,
    ) -> None:
        """Extract before optional cropping, field filtering or summarization.

        The callback must retain the observation ID and report only fields
        still visible in the reduced screen. Images are owned by the caller.
        """
        screen = self.gate.observe(observation, self.extract)
        if compact is not None:
            screen = compact(screen)
            if screen.id != observation.id:
                raise ValueError("Compaction must preserve the observation ID")
        self.optimizer.observe(screen)

    def context(
        self,
        *,
        budget: int,
        now: int,
        action: Action | None = None,
        required: Iterable[str] = (),
        optional: Iterable[str] = (),
        pending: Iterable[str] = (),
    ) -> Selection:
        """Select scoped inputs. Pending fields are useful until the target is known.

        Only consider a pending field while no action is bound. A pending
        screen is optional and never supplies permission to the gate.
        """
        optional = set(optional)
        if action is None:
            optional.update(pending)
        items = (
            []
            if action is None
            else self.gate.facts_for(action, now=now, cost=self.token_cost)
        )
        return self.optimizer.select(budget, set(required), items, set(optional))
