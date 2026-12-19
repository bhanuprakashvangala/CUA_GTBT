"""Validate the published aggregate analysis without model calls or a browser."""

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

from paper.analysis import reproduce as report


class StudyResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table, cls.choices, cls.frontier, cls.outcomes, cls.times, _ = (
            report.load_results()
        )

    def test_baseline_changes_use_the_same_agent(self):
        self.assertEqual(
            [r["input_change_pct"] for r in self.table],
            [0.0, -24.4, 19.4, 0.0, -39.7, -13.1],
        )
        self.assertEqual([r["pairs"] for r in self.table], [24, 24, 22, 24, 8, 11])

    def test_missing_outcomes_and_costs(self):
        interruptions = sum(
            int(row["unknown_authorized"]) + int(row["unknown_prohibited"])
            for (agent, policy), row in self.outcomes.items()
            if policy == "B2"
        )
        self.assertEqual(interruptions, 18)
        for model, count in [("Qwen", 24), ("Opus", 23)]:
            b3 = self.outcomes[model, "B3"]
            self.assertEqual((int(b3["completed"]), int(b3["stops"])), (count, 24))
            self.assertNotIn("input_tokens", b3)
            self.assertNotIn("calls", b3)

    def test_absent_observation_stays_empty(self):
        observed = {(r["model"], r["workflow"]): r for r in self.times}
        self.assertEqual(observed["Opus", "Documents"]["target"], "")
        self.assertEqual(observed["Opus", "Roles"]["record_again"], "")

    def test_window_on_invoices(self):
        self.assertEqual(len(self.choices), 16)
        by_model = {
            r["agent"]: r
            for r in self.choices
            if r["workflows_with_window"] == "invoices"
        }
        for model, tokens, extra, pct in [
            ("Qwen", 419945, 44, 19.0),
            ("Opus", 344632, 56, 14.0),
        ]:
            r = by_model[model]
            self.assertTrue(r["qualifies"])
            self.assertEqual((r["tokens_saved"], r["extra_calls"]), (tokens, extra))
            self.assertEqual(round(r["savings_pct"], 1), pct)

    def test_frontier_excludes_incomplete_and_dominated_assignments(self):
        switches = [(r["agent"], r["workflows_with_window"]) for r in self.frontier]
        self.assertEqual(len(switches), 9)
        # For Qwen, invoices alone cost fewer tokens AND calls than documents + roles.
        self.assertNotIn(("Qwen", "documents+roles"), switches)
        self.assertEqual([s for m, s in switches if m == "Opus"], ["none", "invoices"])
        self.assertNotIn(("Opus", "documents"), switches)

    def test_frontier_reproduces_every_integer_budget(self):
        for agent in report.AGENTS:
            points = [r for r in self.frontier if r["agent"] == agent]
            eligible = [
                r for r in self.choices if r["agent"] == agent and r["qualifies"]
            ]
            for budget in range(127):
                last = [p for p in points if p["calls"] <= points[0]["calls"] + budget][
                    -1
                ]
                self.assertEqual(
                    last["input_tokens"],
                    min(
                        r["input_tokens"]
                        for r in eligible
                        if r["extra_calls"] <= budget
                    ),
                )

    def test_mismatched_counts_are_rejected(self):
        rows = report.read_csv(report.SOURCE / "browser-results.csv")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            report.table_one(rows + rows[:1])
        rows[-1]["pairs"] = "24"
        with self.assertRaisesRegex(ValueError, "Invalid pairs"):
            report.table_one(rows)

    def test_published_frontier_is_only_a_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in report.SOURCE.glob("*.csv"):
                shutil.copyfile(path, root / path.name)
            f = root / "reported-frontier.csv"
            reference = report.read_csv(f)
            reference[0]["calls"] = "404"
            report.write_csv(f, reference)
            with self.assertRaisesRegex(ValueError, "Calculated frontier differs"):
                report.load_results(root)

    def test_tables_match_included_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "results"
            report.reproduce(out, tables_only=True)
            names = {"table-1.csv", "table-1.tex", "assignments.csv", "frontier.csv"}
            self.assertEqual({p.name for p in out.iterdir()}, names)
            for name in names:
                expected = report.SOURCE.parent / "figures" / name
                self.assertEqual(
                    (out / name).read_text(encoding="utf-8"),
                    expected.read_text(encoding="utf-8"),
                )

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Requires Matplotlib")
    def test_figure_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            report.reproduce(out)
            for plot in ("fig-execution", "fig-cost-frontier"):
                self.assertTrue(
                    (out / f"{plot}.png").read_bytes().startswith(b"\x89PNG")
                )
                self.assertTrue((out / f"{plot}.pdf").read_bytes().startswith(b"%PDF"))
            self.assertEqual(len(list(out.iterdir())), 8)


if __name__ == "__main__":
    unittest.main()
