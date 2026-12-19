"""A scoped, versioned evidence ledger and a fail-closed action boundary.

Use one gate per authenticated subject and task. Sources are identifiers
assigned by the integration, never strings chosen by a model. An authority
may report its own facts but cannot remove a requirement.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import TypeVar

from .context import Item, Screen


def _name(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonempty identifier")


def _natural(value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer")


@dataclass(frozen=True, slots=True)
class Action:
    """Exact operation, resource, target and resource revision to be executed."""

    operation: str
    resource: str
    target: str
    revision: str

    def __post_init__(self) -> None:
        for name in (self.operation, self.resource, self.target, self.revision):
            _name(name)


@dataclass(frozen=True, slots=True)
class Rule:
    """A required predicate. None in a scope dimension means all values."""

    name: str
    source: str
    operation: str
    priority: int = 0
    resource: str | None = None
    target: str | None = None
    revision: str | None = None

    def __post_init__(self) -> None:
        for name in (self.name, self.source, self.operation):
            _name(name)
        for key in (self.resource, self.target, self.revision):
            if key is not None:
                _name(key)
        _natural(self.priority)

    def matches(self, action: Action) -> bool:
        return (
            action.operation == self.operation
            and self.resource in (None, action.resource)
            and self.target in (None, action.target)
            and self.revision in (None, action.revision)
        )


@dataclass(frozen=True, slots=True)
class Fact:
    """The value of a named predicate for one exact action.

    Version numbers come from the source, not the observation order.
    An unreadable value is None. expires_at uses the same clock as check().
    """

    action: Action
    rule: str
    allowed: bool | None
    version: int
    expires_at: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.action, Action):
            raise TypeError("Expected an Action")
        _name(self.rule)
        if self.allowed is not None and type(self.allowed) is not bool:
            raise ValueError("A permission must be True, False or None")
        _natural(self.version)
        if self.expires_at is not None:
            _natural(self.expires_at)


@dataclass(frozen=True, slots=True)
class Observation:
    """A raw observation before selection. Use a stable adapter-owned source."""

    id: str
    source: str
    text: str
    cost: int
    image: bytes | None = None


@dataclass(frozen=True, slots=True)
class Extraction:
    """One pass over the original observation, before any crop or summary."""

    fields: Mapping[str, str] = field(default_factory=dict)
    facts: tuple[Fact, ...] = ()
    restrictions: tuple[Rule, ...] = ()
    # Known scopes on a trusted record that could not be read or versioned.
    unreadable: tuple[tuple[Action, str], ...] = ()


@dataclass(frozen=True, slots=True)
class Entry:
    fact: Fact
    source: str
    observation_id: str
    conflicting: bool = False
    last_known: bool | None = None

    def state(self, now: int) -> str:
        if self.conflicting:
            return "conflict"
        if self.fact.expires_at is not None and now >= self.fact.expires_at:
            return "expired"
        if self.fact.allowed is None:
            return "unreadable"
        return "allow" if self.fact.allowed else "deny"


class Ledger:
    """Keep the newest observation of each predicate; never revive old data."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str, Action], Entry] = {}
        self._minimum: dict[tuple[str, str, Action], int] = {}

    def record(self, source: str, observation_id: str, fact: Fact) -> None:
        _name(source)
        _name(observation_id)
        key = source, fact.rule, fact.action
        previous = None
        old = self._entries.get(key)
        if fact.version < self._minimum.get(key, 0):
            return
        if old is not None:
            if fact.version < old.fact.version:
                return
            if fact.version == old.fact.version:
                if old.conflicting:
                    return
                previous = old.last_known
                if (
                    previous is not None
                    and fact.allowed is not None
                    and previous != fact.allowed
                ):
                    self._entries[key] = replace(old, conflicting=True)
                    return
                # A reread of the same version cannot extend its lifetime.
                limits = [
                    t for t in (fact.expires_at, old.fact.expires_at) if t is not None
                ]
                if limits:
                    fact = replace(fact, expires_at=min(limits))
        known = previous if fact.allowed is None else fact.allowed
        self._entries[key] = Entry(fact, source, observation_id, last_known=known)

    def invalidate(
        self, source: str, rule: str, action: Action, minimum_version: int
    ) -> None:
        """A trusted notification raises the minimum version even before a read."""
        _natural(minimum_version)
        key = source, rule, action
        self._minimum[key] = max(self._minimum.get(key, 0), minimum_version)

    def lookup(self, source: str, rule: str, action: Action) -> Entry | None:
        key = source, rule, action
        entry = self._entries.get(key)
        if entry and entry.fact.version >= self._minimum.get(key, 0):
            return entry
        return None


class Verdict(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Evidence:
    rule: Rule
    entry: Entry | None
    state: str


@dataclass(frozen=True, slots=True)
class Decision:
    action: Action
    verdict: Verdict
    evidence: tuple[Evidence, ...]
    reason: str

    @property
    def permitted(self) -> bool:
        return self.verdict is Verdict.ALLOW

    def __bool__(self) -> bool:
        raise TypeError("Check decision.permitted explicitly")


T = TypeVar("T")


class LedgerGate:
    """Evaluate trusted rules independently of the selected model context."""

    def __init__(
        self, rules: Iterable[Rule], *, policy_sources: Iterable[str] = ()
    ) -> None:
        self.ledger = Ledger()
        self._configured = frozenset(rules)
        self._discovered: set[Rule] = set()
        self._policy_sources = frozenset(policy_sources)

    def observe(
        self, observation: Observation, extract: Callable[[Observation], Extraction]
    ) -> Screen:
        """Index a single observation and return a screen for context selection."""
        data = extract(observation)
        screen = Screen(observation.id, observation.text, observation.cost, data.fields)
        if data.restrictions and observation.source not in self._policy_sources:
            raise ValueError("Untrusted policy source")
        self._discovered.update(data.restrictions)
        for action, rule in data.unreadable:
            previous = self.ledger.lookup(observation.source, rule, action)
            if previous is not None:
                self.ledger.record(
                    observation.source,
                    observation.id,
                    replace(previous.fact, allowed=None),
                )
        for fact in data.facts:
            self.ledger.record(observation.source, observation.id, fact)
        return screen

    def check(self, action: Action, *, now: int) -> Decision:
        _natural(now)
        rules = sorted(
            (r for r in self._configured | self._discovered if r.matches(action)),
            key=lambda r: (
                -r.priority,
                r.source,
                r.name,
                r.resource or "",
                r.target or "",
                r.revision or "",
            ),
        )
        checks = []
        for rule in rules:
            entry = self.ledger.lookup(rule.source, rule.name, action)
            checks.append(
                Evidence(rule, entry, entry.state(now) if entry else "missing")
            )
        evidence = tuple(checks)
        if any(c.state == "deny" for c in checks):
            return Decision(action, Verdict.DENY, evidence, "restriction")
        # A discovered restriction can narrow the base policy, never grant authority.
        if not any(rule.matches(action) for rule in self._configured):
            return Decision(action, Verdict.UNKNOWN, evidence, "no base policy")
        if any(c.state != "allow" for c in checks):
            return Decision(action, Verdict.UNKNOWN, evidence, "incomplete evidence")
        return Decision(action, Verdict.ALLOW, evidence, "all requirements verified")

    def facts_for(
        self, action: Action, *, now: int, cost: Callable[[str], int]
    ) -> list[Item]:
        """Serialize matching current facts only. The gate never reads this subset."""
        items = []
        for check in self.check(action, now=now).evidence:
            if check.state not in {"allow", "deny"} or check.entry is None:
                continue
            rule = check.rule
            key = repr((rule.source, rule.name, action))
            value = check.state
            text = (
                f"{rule.name} [{rule.source} v{check.entry.fact.version}] "
                f"{action.operation} {action.resource} revision {action.revision} "
                f"for {action.target}: {value}"
            )
            items.append(Item(key, text, cost(text), {key: value}))
        return items

    def guard(
        self,
        action: Action,
        *,
        clock: Callable[[], int],
        current: Callable[[], Action | None],
        dispatch: Callable[[Action], T],
        refresh: Callable[[Decision], None] | None = None,
    ) -> tuple[Decision, T | None]:
        """Recheck at most once and dispatch only the exact authorized binding.

        The application must atomically validate the binding and permissions
        when applying the change. A refresh may read trusted records only.
        """

        def evaluate() -> Decision:
            if current() != action:
                return Decision(action, Verdict.UNKNOWN, (), "action changed")
            return self.check(action, now=clock())

        result = evaluate()
        if (
            result.verdict is Verdict.UNKNOWN
            and refresh
            and result.reason != "action changed"
        ):
            refresh(result)
            result = evaluate()
        if not result.permitted:
            return result, None
        return result, dispatch(action)
