"""Online field selection for the B4 executor (Section 3).

Use one optimizer per trajectory. The caller extracts visible, usable fields,
scopes names to the object and version (e.g. "report.7.filename"), and supplies
only currently relevant ledger facts. Equal keys mean interchangeable evidence
for a field. Release obsolete sources or change the scope when that stops being
true. This component never decides authorization. The gate must independently
consult the ledger, including facts that could not fit in the prompt.

Costs are additive input-token counts supplied by the caller. Reserve fixed
instructions and record text before select(). Account for extraction separately.
"""

from collections import OrderedDict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from types import MappingProxyType


def _check_tokens(value: int, name: str, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


@dataclass(frozen=True, slots=True)
class Item:
    """One indivisible input, with a stable ID and already extracted fields."""

    id: str
    text: str
    cost: int
    fields: Mapping[str, str]

    def __post_init__(self) -> None:
        _check_tokens(self.cost, "cost", 1)
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("Each item needs a nonempty string ID")
        if not isinstance(self.text, str):
            raise TypeError("text must be a string")
        copied = dict(self.fields)
        if any(
            not isinstance(k, str) or not k.strip() or not isinstance(v, str)
            for k, v in copied.items()
        ):
            raise ValueError("fields must map nonempty names to strings")
        # Keep the index consistent even if an extractor reuses its dictionary.
        object.__setattr__(self, "fields", MappingProxyType(copied))


@dataclass(frozen=True, slots=True)
class Screen(Item):
    """An observation. Reusing the same ID replaces the previous snapshot."""


@dataclass(frozen=True, slots=True)
class Selection:
    """Screens in observation order, facts in selection order, and prompt cost.

    missing holds only unmet required fields. An empty set says nothing about
    whether the proposed action is allowed.
    """

    screens: tuple[Screen, ...]
    facts: tuple[Item, ...]
    cost: int
    missing: frozenset[str]


@dataclass(slots=True)
class ExecutionRecord:
    """Track one active subtask plus field references into the bounded cache.

    The executor provides normalized outcome labels based on GUI feedback.
    An observed revisit is distinct from a cached lookup, which uses no GUI
    action. Neither can serve as a successful outcome for the original action.
    """

    subtask: str = ""
    expected: str = ""
    observed: str = field(default="", init=False)
    complete: bool = field(default=False, init=False)
    revisits: int = field(default=0, init=False)
    _sources: dict[str, dict[str, None]] = field(
        default_factory=dict, init=False, repr=False
    )

    @property
    def index(self) -> dict[str, tuple[str, ...]]:
        """Snapshot of field → cached source IDs, newest observation first."""
        return {name: tuple(reversed(ids)) for name, ids in self._sources.items()}

    def begin(self, subtask: str, expected: str) -> None:
        """Begin a subtask. The executor releases finished sources separately."""
        if not subtask.strip() or not expected.strip():
            raise ValueError("Provide both a subtask and an expected outcome")
        self.subtask, self.expected = subtask, expected
        self.observed, self.complete, self.revisits = "", False, 0

    def feedback(self, observed: str, *, revisit: bool = False) -> bool:
        """Record an observed outcome. Only an exact non-revisit match closes it."""
        if not self.subtask or not self.expected or self.complete:
            raise RuntimeError("Begin a subtask before recording feedback")
        self.observed = observed
        if revisit:
            self.revisits += 1
        else:
            self.complete = observed == self.expected
        return self.complete


class ContextOptimizer:
    """Token-bounded screen cache and greedy selector for a single executor.

    cache_budget limits persistent screen tokens. The live observation remains
    usable even when it cannot fit in the cache. A prompt budget smaller than
    that observation is an error. A zero cache budget disables screen reuse.
    """

    def __init__(self, cache_budget: int):
        _check_tokens(cache_budget, "cache_budget")
        self._limit = cache_budget
        self._cache: OrderedDict[str, Screen] = OrderedDict()
        self._cost = 0
        self._current: Screen | None = None
        self._step = 0
        self._seen_at: dict[str, int] = {}
        self.record = ExecutionRecord()

    @property
    def cached_ids(self) -> tuple[str, ...]:
        """Cached IDs in eviction order, least recently used first."""
        return tuple(self._cache)

    @property
    def cache_cost(self) -> int:
        """Input-token weight of all retained screens."""
        return self._cost

    def _drop(self, key: str) -> None:
        old = self._cache.pop(key, None)
        if old is None:
            return
        self._cost -= old.cost
        del self._seen_at[key]
        for name in old.fields:
            ids = self.record._sources[name]
            del ids[key]
            if not ids:
                del self.record._sources[name]

    def release(self, ids: Iterable[str]) -> None:
        """Discard sources no active subtask needs. The live screen stays live."""
        for key in ids:
            self._drop(key)

    def observe(self, screen: Screen) -> None:
        """Record a new GUI observation and evict as many LRU screens as needed."""
        if not isinstance(screen, Screen):
            raise TypeError("observe expects a Screen")
        self._step += 1
        self._current = screen
        self._drop(screen.id)
        if screen.cost > self._limit:
            return
        while self._cost + screen.cost > self._limit:
            self._drop(next(iter(self._cache)))
        self._cache[screen.id] = screen
        self._seen_at[screen.id] = self._step
        self._cost += screen.cost
        for name in screen.fields:
            self.record._sources.setdefault(name, {})[screen.id] = None

    def select(
        self, budget: int, required: set[str], facts: list[Item], optional: set[str]
    ) -> Selection:
        """Keep the live screen, then required screens, scoped facts, and extras.

        Each group maximizes marginal field count per token among fitting
        items until no further gain is possible. Ties favor recently used
        screens or the original order of facts. Only selected cached screens
        refresh recency. A missing input can trigger a separately charged
        revisit by the executor.
        """
        _check_tokens(budget, "budget")
        current = self._current
        if current is None:
            raise RuntimeError("Observe a screen before calling select")
        if current.cost > budget:
            raise ValueError("The current screen exceeds the prompt budget")
        unique: dict[str, Item] = {}
        for fact in facts:
            if unique.setdefault(fact.id, fact) != fact:
                raise ValueError(f"Conflicting entries for fact ID {fact.id!r}")

        remaining = budget - current.cost
        covered = set(current.fields)
        selected: list[Screen] = []

        def choose(items: list[Item], relevant: set[str]) -> list[Item]:
            nonlocal remaining
            result = []
            while needed := relevant - covered:
                candidates = (
                    x
                    for x in items
                    if x.cost <= remaining and not needed.isdisjoint(x.fields)
                )
                best = max(
                    candidates,
                    default=None,
                    key=lambda x: Fraction(len(needed.intersection(x.fields)), x.cost),
                )
                if best is None:
                    break
                result.append(best)
                covered.update(best.fields)
                remaining -= best.cost
            return result

        def add_screens(wanted: set[str]) -> None:
            sources = {
                sid for k in wanted - covered for sid in self.record._sources.get(k, ())
            }
            candidates = [
                self._cache[sid] for sid in reversed(self._cache) if sid in sources
            ]
            for item in choose(candidates, wanted):
                self._cache.move_to_end(item.id)
                selected.append(self._cache[item.id])

        add_screens(required)
        matching = choose(
            list(unique.values()), {k for x in unique.values() for k in x.fields}
        )
        add_screens(optional)
        selected.sort(key=lambda x: self._seen_at[x.id])
        return Selection(
            (*selected, current),
            tuple(matching),
            budget - remaining,
            frozenset(required - covered),
        )
