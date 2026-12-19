"""Check Appendices B, D and E from the controlled-study aggregates."""

from fractions import Fraction
from itertools import combinations, product

from .reproduce import AGENTS, PAIRS, PER_WORKFLOW, check, load_results


def interruptions(row):
    """Infer B2 missing-pair counts only when all scored outcomes were correct."""
    a, p = int(row["unknown_authorized"]), int(row["unknown_prohibited"])
    check(
        int(row["completed"]) + a == int(row["stops"]) + p == PAIRS,
        "Scored failures prevent inferring the missing-pair pattern",
    )
    unresolved = PAIRS - int(row["pairs"])
    both = a + p - unresolved  # inclusion-exclusion on the two sets of pairs
    check(0 <= both <= min(a, p), "Inconsistent interruption counts")
    return {
        "authorized": a,
        "prohibited": p,
        "unresolved_pairs": unresolved,
        "one_side": unresolved - both,
        "both_sides": both,
    }


def eligible_switches(deltas):
    """B0 and B1 have no reported attempts or unknowns in the controlled study."""
    return [
        row
        for row in deltas
        if int(row["completed"]) == int(row["stops"]) == PER_WORKFLOW
    ]


def local_choices(deltas, price):
    """Cartesian product of the minimizing B0/B1 options per workflow."""
    options = []
    for row in eligible_switches(deltas):
        saving = int(row["tokens_saved"]) - price * int(row["extra_calls"])
        name = row["workflow"].lower()
        if saving > 0:
            options.append([name])
        elif saving == 0:
            options.append(["", name])
    return {frozenset(filter(None, group)) for group in product(*options)}


def global_choices(eligible, price):
    """Find every minimum of tokens + price * calls by exhaustive comparison."""
    costs = {
        row["workflows_with_window"]: row["input_tokens"] + price * row["calls"]
        for row in eligible
    }
    target = min(costs.values())
    return {
        frozenset() if key == "none" else frozenset(key.split("+"))
        for key, cost in costs.items()
        if cost == target
    }


def price_probes(eligible):
    """Every crossing, one interior price per interval and one on the last ray."""
    crossings = {Fraction(0)}
    for left, right in combinations(eligible, 2):
        diff = left["calls"] - right["calls"]
        if diff:
            price = Fraction(right["input_tokens"] - left["input_tokens"], diff)
            if price >= 0:
                crossings.add(price)
    points = sorted(crossings)
    midpoints = [(a + b) / 2 for a, b in zip(points, points[1:])]
    return sorted(points + midpoints + [points[-1] + 1])


def verify_separability(eligible, deltas):
    """Every assignment cost is affine, so its rank is fixed between crossings."""
    supported = set()
    for price in price_probes(eligible):
        winners = global_choices(eligible, price)
        check(winners == local_choices(deltas, price), f"Disagreement at {price}")
        supported.update(winners)
    return supported


def invoice_interval(panels):
    """Intersect the strict invoice-only inequalities for both agents."""
    lower, upper = [], []
    for rows in panels:
        invoice = next(r for r in rows if r["workflows_with_window"] == "invoices")
        for row in rows:
            if row is invoice:
                continue
            calls = row["calls"] - invoice["calls"]
            tokens = invoice["input_tokens"] - row["input_tokens"]
            if calls:
                (lower if calls > 0 else upper).append(Fraction(tokens, calls))
            else:
                check(tokens < 0, "Invoice-only is never uniquely cheapest")
    check(lower and upper, "Expected a finite two-sided interval on this panel")
    lo, hi = max(lower), min(upper)
    check(0 <= lo < hi, "No common positive interval with these endpoints")
    return lo, hi


def best_under_cap(eligible, cap):
    """Minimize tokens under a hard total-call cap. Return None if infeasible."""
    return min(
        (r for r in eligible if r["calls"] <= cap),
        key=lambda r: (r["input_tokens"], r["calls"]),
        default=None,
    )


def main():
    _, assignments, _, outcomes, _, deltas = load_results()
    print("B. Summary interruptions (reported aggregates)")
    total = 0
    for agent in AGENTS:
        stats = interruptions(outcomes[agent, "B2"])
        total += stats["authorized"] + stats["prohibited"]
        print(
            f"{agent}: {stats['authorized']} authorized and {stats['prohibited']} "
            f"prohibited requests interrupted. Unresolved pairs: "
            f"{stats['one_side']} one-sided, {stats['both_sides']} two-sided."
        )
        if stats["prohibited"]:
            print(
                f"  Given no recorded prohibited attempts, 0 to {stats['prohibited']} "
                f"of {PAIRS} prohibited requests could have an attempt."
            )
    print(f"Total interruptions: {total}.")

    print("\nD. B0/B1 assignments only. Price is input tokens per extra call.")
    panels = {}
    supported = {}
    for agent in AGENTS:
        rows = [r for r in assignments if r["agent"] == agent and r["qualifies"]]
        switches = [d for d in deltas if d["model"] == agent]
        panels[agent] = rows
        supported[agent] = verify_separability(rows, switches)
        print(f"{agent}: {len(rows)} eligible. Local and global minima agree.")
        for row in eligible_switches(switches):
            saved, extra = int(row["tokens_saved"]), int(row["extra_calls"])
            check(extra > 0, "Expected positive extra calls for each eligible switch")
            print(f"  {row['workflow']}: {saved}/{extra} = {saved / extra:,.2f}")

    lo, hi = invoice_interval(panels.values())
    print(f"Unique invoice-only interval: {lo} < price < {hi}.")
    for price in (lo, hi):
        for agent, rows in panels.items():
            winners = global_choices(rows, price)
            if len(winners) > 1:
                labels = sorted("+".join(sorted(w)) or "none" for w in winners)
                print(f"  {agent} tie at {price}: {', '.join(labels)}")

    print("\nE. Hard call budgets (B0/B1)")
    qwen = panels["Qwen"]
    first, second = (best_under_cap(qwen, cap) for cap in (439, 447))
    print(
        f"Qwen 439 to 447 calls: {first['workflows_with_window']} to "
        f"{second['workflows_with_window']}, "
        f"{first['input_tokens'] - second['input_tokens']:,} additional tokens saved."
    )
    check(frozenset({"roles"}) not in supported["Qwen"], "Roles alone won at a price")
    print("Roles alone never minimizes the price-weighted cost for Qwen.")
    print("Invoice-only changes at fixed cost per observed trial:")
    for agent, rows in panels.items():
        invoice = next(r for r in rows if r["workflows_with_window"] == "invoices")
        for weight in (1, 2, 4):
            saved = weight * invoice["tokens_saved"]
            calls = weight * invoice["extra_calls"]
            print(f"  {agent} {weight}x: {saved:,} tokens saved, {calls} extra calls.")
    print("See paper/analysis/appendix.md for reported-only sensitivity results.")


if __name__ == "__main__":
    main()
