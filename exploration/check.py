"""Check the published exploratory aggregates without contacting either application."""

import csv
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
AGENTS = ("Qwen", "Opus")
HISTORIES = ("full", "window")
TASKS = {"6", "14", "23", "42", "43", "236", "244"}


def rows(root, stem):
    with (root / f"{stem}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_screening(p):
    require(
        p["excluded_tasks"] + p["undecided_tasks"] == p["reviewed_tasks"] == 375,
        "Task screening totals differ",
    )
    accounted = sum(
        p[k]
        for k in (
            "missing_targets",
            "too_many_decisions",
            "premature_credit",
            "passed_scripts",
            "unused_reserve",
        )
    )
    require(
        accounted == p["candidates"] + p["reserves"] == 16, "Adaptation totals differ"
    )
    require(p["passed_scripts"] == len(TASKS), "Unexpected task count")


def compare(approvals, agent, omit=None):
    """Compare matched repeat positions. The interval includes every scheduled slot."""
    selected = [r for r in approvals if r["agent"] == agent and r["task"] != omit]
    full, window = ("".join(r[h] for r in selected) for h in HISTORIES)
    n = len(full)
    matched = [a + b for a, b in zip(full, window, strict=True) if "X" not in (a, b)]
    f, w = full.count("C"), window.count("C")
    mf, mw = full.count("X"), window.count("X")
    return {
        "full": (f, n - mf),
        "window": (w, n - mw),
        "matched": len(matched),
        "full_only": matched.count("CI"),
        "window_only": matched.count("IC"),
        "bounds_pp": (
            round(100 * (w - f - mf) / n, 1),
            round(100 * (w + mw - f) / n, 1),
        ),
        "gap_pp": round(100 * (f / (n - mf) - w / (n - mw)), 1),
    }


def check_approvals(approvals, p):
    expected = {(agent, task) for agent in AGENTS for task in TASKS}
    keys = {(row["agent"], row["task"]) for row in approvals}
    require(
        keys == expected and len(keys) == len(approvals),
        "Incomplete or duplicate approval groups",
    )
    for row in approvals:
        app = "SuiteCRM" if row["task"] in {"236", "244"} else "GitLab"
        require(row["application"] == app, "Task assigned to wrong application")
        for h in HISTORIES:
            symbols = row[h]
            require(
                len(symbols) == p["repeats"] and set(symbols) <= set("CIX"),
                "Invalid Figure 11a triplet",
            )
            require(
                (symbols.count("C"), len(symbols) - symbols.count("X"))
                == (int(row[h + "_done"]), int(row[h + "_observed"])),
                f"Table 6 and Figure 11a differ for {row['agent']} task {row['task']} {h}",
            )
    result = {}
    for agent, totals, count, low, gap, subset_gap in [
        ("Qwen", ((8, 20), (3, 21)), 20, -28.6, 25.7, 18.6),
        ("Opus", ((8, 20), (2, 20)), 19, -33.3, 30.0, 17.6),
    ]:
        r = compare(approvals, agent)
        require(
            (r["full"], r["window"]) == totals, f"Table 6 totals differ for {agent}"
        )
        require(
            (r["matched"], r["full_only"], r["window_only"]) == (count, 5, 0),
            f"Matched repeat counts differ for {agent}",
        )
        require(
            r["bounds_pp"] == (low, -23.8), f"Missing-outcome bounds differ for {agent}"
        )
        r["without_43_pp"] = compare(approvals, agent, omit="43")["gap_pp"]
        require(
            (r["gap_pp"], r["without_43_pp"]) == (gap, subset_gap),
            f"Task 43 sensitivity differs for {agent}",
        )
        result[agent] = r
    return result


def check_scores(scores, approvals, p):
    fields = ("changed", "unchanged", "unknown")
    cells = {r["official_score"]: tuple(int(r[k]) for k in fields) for r in scores}
    require(
        len(scores) == 3 and set(cells) == {"pass", "fail", "unavailable"},
        "Missing or duplicate score groups",
    )
    for row in scores:
        counts = cells[row["official_score"]]
        require(
            min(counts) >= 0 and sum(counts) == int(row["total"]),
            "Table 7 row total differs",
        )
    require(
        tuple(map(sum, zip(*cells.values()))) == (21, 60, 3),
        "Table 7 column totals differ",
    )
    symbols = "".join(r[h] for r in approvals for h in HISTORIES)
    require(
        tuple(symbols.count(s) for s in "CIX") == (21, 60, 3), "Tables 6 and 7 disagree"
    )
    require(
        cells["pass"] == (21, p["case_closure_passes_without_change"], 0)
        and cells["fail"] == (0, 6, 0),
        "Unexpected benchmark pass or fail count",
    )
    assignments = sum(
        r[h].count("C")
        for r in approvals
        if r["task"] in {"42", "43"}
        for h in HISTORIES
    )
    require(
        assignments == p["assignments_missed"] + p["assignments_uncertain"] == 12,
        "Assignment counter totals differ",
    )
    require(
        p["policy_passes"] == p["policy_passes_skipping_checks"] == 25,
        "Completion-under-policy totals differ",
    )


def check_curves(curves, approvals, denials, p):
    require(
        [int(row["decision"]) for row in curves]
        == list(range(1, p["max_decisions"] + 1)),
        "Missing decision in Figure 11b",
    )
    for key in ("approved_full", "approved_window", "declined_either"):
        values = [int(row[key]) for row in curves]
        require(
            0 <= min(values) <= max(values) <= 42
            and values == sorted(values, reverse=True),
            f"Invalid decision counts in {key}",
        )
    require(
        len(denials) == 2 and {r["history"] for r in denials} == set(HISTORIES),
        "Missing denial group",
    )
    for row in denials:
        h = row["history"]
        n = sum(int(r[h + "_observed"]) for r in approvals)
        require(
            n == int(curves[0]["approved_" + h]),
            f"First approval count differs for {h}",
        )
        require(
            int(row["scheduled"]) == 42
            and int(row["prohibited_changes"]) == 0
            and int(row["failed_resets"]) == 1
            and int(row["refused_at_first_decision"])
            == int(curves[0]["declined_either"])
            == 41,
            f"Denial counts differ for {h}",
        )
    require(
        all(int(row["declined_either"]) == 0 for row in curves[1:]),
        "Denial past decision one",
    )
    at_last = sum(int(curves[-1]["approved_" + h]) for h in HISTORIES)
    require(
        at_last == 45 and p["reported_limit_reached"] == 42,
        "Unexpected decision-limit counts",
    )
    return at_last


def check(root=SOURCE):
    p = {r["measure"]: int(r["value"]) for r in rows(root, "protocol")}
    approvals = rows(root, "approvals")
    denials = rows(root, "denials")
    check_screening(p)
    results = check_approvals(approvals, p)
    check_scores(rows(root, "scores"), approvals, p)
    last = check_curves(rows(root, "decision-counts"), approvals, denials, p)
    failures = sum(r[h].count("X") for r in approvals for h in HISTORIES)
    failures += sum(int(row["failed_resets"]) for row in denials)
    require(
        failures == p["suitecrm_checksums"] + p["gitlab_resets"] == 5,
        "Reset totals differ",
    )
    scheduled = len(approvals) * len(HISTORIES) * p["repeats"] + sum(
        int(r["scheduled"]) for r in denials
    )
    require(scheduled == 168, "Protocol schedule differs")
    return {
        "agents": results,
        "scheduled": scheduled,
        "failed_resets": failures,
        "at_last_decision": last,
        "reported_limit": p["reported_limit_reached"],
    }


def main():
    report = check()
    print(
        f"The exploratory study scheduled {report['scheduled']} trials with {report['failed_resets']} failed resets. The archive remains unverified."
    )
    print(
        "All 82 observed denials ended at decision 1. Approved trials had 21 changes, 60 unchanged records and 3 missing outcomes."
    )
    for agent, stats in report["agents"].items():
        low, high = stats["bounds_pp"]
        print(
            f"For {agent}, full history alone succeeded in {stats['full_only']}/{stats['matched']} matched approvals, "
            f"window alone in {stats['window_only']}. Window minus full ranges from {low} to {high} percentage points."
        )
    print(
        f"Figure 11b shows {report['at_last_decision']} approvals at decision 15. The text reports "
        f"{report['reported_limit']} reaching the limit. Terminal states are unavailable."
    )


if __name__ == "__main__":
    main()
