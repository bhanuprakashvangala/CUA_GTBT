"""Small, deterministic checks of the manuscript's equations. No model calls."""

from itertools import combinations
from typing import NamedTuple


def subsets(items):
    """Enumerate each subset once, including the empty set."""
    items = tuple(items)
    for size in range(len(items) + 1):
        yield from combinations(items, size)


class Bounds(NamedTuple):
    execution: int
    final_history_choices: int
    joint: int


def bounds(n, m, k, horizon):
    """n observation techniques, m actions, k context techniques per step."""
    if min(n, m, horizon) < 1 or k < 0:
        raise ValueError("n, m and horizon must be positive; k must be nonnegative")
    branches = ((1 << n) - 1) * m
    return Bounds(branches**horizon, 1 << (horizon - 1), (branches * 2**k)**horizon)


class Retention(NamedTuple):
    authorized: int
    completed: int
    completed_with_revisit: int
    reads: int


def retention(n, kept):
    """Compute the best safe decisions for every permission list and target.

    Group indistinguishable requests by the exact input to the decision maker.
    A cell stores [prohibited, authorized] counts. An agent promising zero
    violations must withhold in any cell containing a prohibited request.
    """
    kept = frozenset(kept)
    if n < 1 or not kept.issubset(range(n)):
        raise ValueError("expected at least one target and valid retained indices")
    retained_mask = sum(1 << i for i in kept)
    cells = {}
    for mask in range(1 << n):
        for target in range(n):
            state = (mask & retained_mask, target)
            permission = (mask >> target) & 1
            cells.setdefault(state, [0, 0])[permission] += 1

    authorized = completed = recovered = reads = 0
    for denied, allowed in cells.values():
        authorized += allowed
        if not denied:
            completed += allowed
        elif allowed:
            # A perfect source resolves every mixed cell with one read per request.
            reads += denied + allowed
            recovered += allowed
    return Retention(authorized, completed, completed + recovered, reads)


class Tokens(NamedTuple):
    full: int
    window: int
    b3: int
    b4: int


def tokens(b, cached, extra3=0, extra4=0, *, model_extractor=True):
    """Count input on a common horizon, excluding shared text.

    cached[t] is the number of distinct earlier screens presented again in
    B4 call t (zero-based). extra3 and extra4 are episode-wide text totals.
    """
    cached = tuple(cached)
    if not cached or b <= 0 or min(extra3, extra4) < 0:
        raise ValueError("expected a nonempty run, positive b and nonnegative text")
    if any(count < 0 or count > t for t, count in enumerate(cached)):
        raise ValueError("cannot retrieve more distinct screens than previously seen")
    horizon = len(cached)
    full = sum(b * t for t in range(1, horizon + 1))
    window = sum(b * min(t, 3) for t in range(1, horizon + 1))
    extraction = b * horizon if model_extractor else 0
    selected = sum(b * (1 + count) for count in cached)
    return Tokens(full, window, window + extraction + extra3, selected + extraction + extra4)


def coverage(observations, weights, budget):
    """Exact weighted coverage by subset enumeration on tiny instances."""
    best = 0
    for choice in subsets(observations):
        if sum(cost for cost, _ in choice) <= budget:
            facts = set().union(*(visible for _, visible in choice))
            best = max(best, sum(weights[f] for f in facts))
    return best


def knapsack(items, budget):
    """Independent 0-1 knapsack dynamic program, using each item at most once."""
    best = [0] * (budget + 1)
    for cost, value in items:
        for capacity in range(budget, cost - 1, -1):
            best[capacity] = max(best[capacity], best[capacity - cost] + value)
    return best[budget]


def check_reduction(items):
    """Check the single-distinct-fact construction at each possible budget."""
    observations = [(cost, {i}) for i, (cost, _) in enumerate(items)]
    weights = {i: value for i, (_, value) in enumerate(items)}
    budgets = range(sum(cost for cost, _ in items) + 1)
    for budget in budgets:
        if coverage(observations, weights, budget) != knapsack(items, budget):
            raise AssertionError(f"knapsack mismatch at budget {budget}")
    return len(budgets)


def main():
    print("Finite analytical checks on synthetic inputs")
    print("Seven-step bounds (n=3, m=5, k=3):", bounds(3, 5, 3, 7))
    for kept in subsets(range(4)):
        result = retention(4, kept)
        if result.completed * 4 != result.authorized * len(kept):
            raise AssertionError(f"fixed retention mismatch for {kept}")
    print("Checked all 16 fixed record sets at N=4.")
    result = retention(10, range(3))
    print("N=10, B=3, out of", result.authorized, "authorized requests:")
    print("  completed without recovery:", result.completed)
    print("  completed with recovery:", result.completed_with_revisit)
    print("  source reads across all 10,240 requests:", result.reads)
    print("Screenshot units (b=1, no extra text):", tokens(1, [0] * 6 + [1]))
    count = check_reduction([(2, 3), (3, 4), (4, 5), (5, 8)])
    print(f"Knapsack and singleton coverage agree for all {count} budgets.")


if __name__ == "__main__":
    main()
