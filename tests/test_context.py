"""Unit and invariant tests for the online B4 context policy."""

import random
import unittest

from ledgergate.context import ContextOptimizer, ExecutionRecord, Item, Screen


def screen(key: str, cost: int, *fields: str) -> Screen:
    return Screen(key, f"Visible page {key}", cost, {k: k for k in fields})


def fact(key: str, cost: int, *fields: str) -> Item:
    return Item(key, f"Ledger entry {key}", cost, {k: k for k in fields})


class ContextTests(unittest.TestCase):
    def test_seven_step_example(self):
        optimizer = ContextOptimizer(cache_budget=30)
        optimizer.record.begin("Check attachment", "Attachment confirmed")
        ledger_item = Item("f", "Internal only", 2, {"report.scope": "internal"})
        report = Screen(
            "report", "Q3-final.pdf", 10, {"report.filename": "Q3-final.pdf"}
        )
        screens = [
            report,
            screen("folder", 10, "folder.path"),
            screen("folder", 10, "folder.path"),
            *(
                Screen("draft", f"Draft {i}", 10, {"draft.recipient": "Alex"})
                for i in range(4, 8)
            ),
        ]
        total, sizes = 0, []
        for page in screens[:-1]:
            optimizer.observe(page)
            sizes.append(len(optimizer.record.index))
            total += optimizer.select(22, set(), [], set()).cost
        optimizer.observe(screens[-1])
        sizes.append(len(optimizer.record.index))
        result = optimizer.select(
            22, {"report.filename", "draft.recipient"}, [ledger_item], set()
        )
        self.assertEqual(sizes, [1, 2, 2, 3, 3, 3, 3])
        self.assertEqual(result.screens, (report, screens[-1]))
        self.assertEqual(result.facts, (ledger_item,))
        self.assertFalse(result.missing)
        self.assertEqual(total + result.cost, 8 * 10 + 2)
        self.assertEqual(optimizer.cached_ids, ("folder", "draft", "report"))
        optimizer.observe(screen("new", 10))
        self.assertNotIn("folder.path", optimizer.record.index)
        self.assertFalse(optimizer.record.complete)

    def test_priorities_and_coverage_across_groups(self):
        opt = ContextOptimizer(50)
        required = screen("r", 6, "filename", "path")
        extra = screen("e", 1, "owner")
        current = screen("c", 2, "recipient")
        for value in (required, extra, current):
            opt.observe(value)
        policy = fact("p", 2, "scope")
        request = ({"filename", "recipient"}, [policy], {"owner", "path"})
        first = opt.select(8, *request)
        self.assertEqual(first.screens, (required, current))
        self.assertEqual(first.facts, ())
        second = opt.select(10, *request)
        self.assertEqual(second.screens, (required, current))
        self.assertEqual(second.facts, (policy,))
        third = opt.select(11, *request)
        self.assertEqual(third.screens, (required, extra, current))
        self.assertEqual(third.cost, 11)
        self.assertFalse(third.missing)

    def test_density_recomputed_and_output_chronological(self):
        opt = ContextOptimizer(32)
        older = screen("z", 2, "d")
        first_pick = screen("a", 3, "a", "b")
        overlap = screen("b", 5, "a", "b", "c")
        current = screen("now", 1)
        for value in (older, first_pick, overlap, current):
            opt.observe(value)
        # The overlap's density drops from 3/5 to 1/5 after picking a and b.
        result = opt.select(9, set("abcd"), [], set())
        self.assertEqual(result.screens, (older, first_pick, current))
        self.assertEqual(result.cost, 6)
        self.assertEqual(result.missing, {"c"})
        self.assertEqual(opt.cached_ids, ("b", "now", "a", "z"))

    def test_fact_gain_deduplication_and_missing_inputs(self):
        opt = ContextOptimizer(20)
        current = screen("c", 1, "seen")
        opt.observe(current)
        big = fact("big", 9, "order", "scope", "expiry")
        known = fact("known", 1, "seen")
        single = fact("single", 2, "scope")
        pair = fact("pair", 3, "scope", "order")
        result = opt.select(
            6, {"order", "absent"}, [big, known, single, pair, pair], set()
        )
        self.assertEqual(result.facts, (pair,))
        self.assertEqual(result.cost, 4)
        self.assertEqual(result.missing, {"absent"})
        with self.assertRaises(ValueError):
            opt.select(10, set(), [single, fact("single", 3, "other")], set())

    def test_lru_replacement_and_multiple_evictions(self):
        opt = ContextOptimizer(10)
        for value in (screen("a", 4, "x"), screen("b", 2, "x"), screen("c", 4, "y")):
            opt.observe(value)
        self.assertEqual(opt.record.index["x"], ("b", "a"))
        opt.observe(screen("b", 1, "z"))
        self.assertEqual(opt.cache_cost, 9)
        self.assertEqual(opt.record.index["x"], ("a",))
        opt.observe(screen("d", 8, "w"))
        self.assertEqual(opt.cached_ids, ("b", "d"))
        self.assertEqual(opt.record.index, {"w": ("d",), "z": ("b",)})
        opt.release(["b", "b", "unknown"])
        self.assertEqual(opt.cache_cost, 8)
        self.assertEqual(opt.select(20, {"z"}, [], set()).missing, {"z"})

    def test_tie_by_recency_and_unselected_source_untouched(self):
        opt = ContextOptimizer(10)
        a, b, c = screen("a", 2, "x", "y"), screen("b", 2, "x"), screen("c", 1)
        for value in (a, b, c):
            opt.observe(value)
        self.assertEqual(opt.select(3, {"x"}, [], set()).screens, (b, c))
        self.assertEqual(opt.cached_ids, ("a", "c", "b"))
        opt.select(3, {"y"}, [], set())
        self.assertEqual(opt.select(3, {"x"}, [], set()).screens, (a, c))
        self.assertEqual(opt.record.index["x"], ("b", "a"))
        opt.release(["a"])
        self.assertEqual(opt.record.index["x"], ("b",))

    def test_oversized_current_is_live_but_never_cached(self):
        opt = ContextOptimizer(4)
        opt.observe(screen("one", 2, "obsolete"))
        opt.observe(screen("two", 2, "still_here"))
        current = screen("one", 6, "live")
        opt.observe(current)
        self.assertEqual(opt.cached_ids, ("two",))
        self.assertEqual(opt.cache_cost, 2)
        with self.assertRaises(ValueError):
            opt.select(5, set(), [], set())
        sel = opt.select(6, {"live", "obsolete"}, [], set())
        self.assertEqual(sel.screens, (current,))
        self.assertEqual(sel.missing, {"obsolete"})
        opt.observe(screen("new", 1))
        self.assertEqual(opt.select(20, {"live"}, [], set()).missing, {"live"})

    def test_invalid_costs_and_empty_cache(self):
        for bad in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                ContextOptimizer(bad)
            with self.assertRaises(ValueError):
                screen("a", bad)
        with self.assertRaises(ValueError):
            fact("p", 0)
        opt = ContextOptimizer(0)
        with self.assertRaises(RuntimeError):
            opt.select(10, set(), [], set())
        opt.observe(screen("a", 2, "x"))
        opt.observe(screen("b", 3, "y"))
        self.assertEqual(opt.select(5, {"x", "y"}, [], set()).missing, {"x"})
        self.assertEqual(opt.cache_cost, 0)

    def test_input_dictionaries_are_snapshotted(self):
        fields = {"report.filename": "Q3.pdf"}
        page = Screen("report", "Q3.pdf", 2, fields)
        opt = ContextOptimizer(10)
        opt.observe(page)
        fields.clear()
        opt.record.index.clear()
        self.assertEqual(opt.record.index, {"report.filename": ("report",)})
        self.assertEqual(page.fields["report.filename"], "Q3.pdf")

    def test_randomized_budget_and_index_invariants(self):
        rng = random.Random(714)
        opt = ContextOptimizer(17)
        seen, time = {}, {}
        for t in range(200):
            sid = str(rng.randrange(8))
            page = screen(
                sid, rng.randint(1, 10), *rng.sample("abcdef", rng.randrange(4))
            )
            opt.observe(page)
            seen[sid], time[sid] = page, t
            required = set(rng.sample("abcd", rng.randint(0, 4)))
            budget = rng.randint(page.cost, 24)
            result = opt.select(budget, required, [fact("f", 2, "g")], {"e", "f"})
            ids = [s.id for s in result.screens]
            self.assertEqual(ids, sorted(set(ids), key=time.get))
            self.assertEqual(result.screens[-1], page)
            items = result.screens + result.facts
            self.assertEqual(result.cost, sum(x.cost for x in items))
            self.assertLessEqual(result.cost, budget)
            self.assertEqual(
                result.missing, required - {k for x in items for k in x.fields}
            )
            self.assertEqual(opt.cache_cost, sum(seen[i].cost for i in opt.cached_ids))
            self.assertLessEqual(opt.cache_cost, 17)
            expected = {(k, i) for i in opt.cached_ids for k in seen[i].fields}
            self.assertEqual(
                {(k, i) for k, ids in opt.record.index.items() for i in ids}, expected
            )


class ExecutionRecordTests(unittest.TestCase):
    def test_revisit_is_not_confirmation(self):
        record = ExecutionRecord()
        with self.assertRaises(RuntimeError):
            record.feedback("sent")
        record.begin("Send attachment", "sent")
        self.assertFalse(record.feedback("draft"))
        self.assertFalse(record.feedback("sent", revisit=True))
        self.assertEqual(record.revisits, 1)
        self.assertTrue(record.feedback("sent"))
        self.assertEqual(record.observed, "sent")
        record.begin("Read receipt", "received")
        self.assertFalse(record.complete)
        self.assertEqual(record.revisits, 0)


if __name__ == "__main__":
    unittest.main()
