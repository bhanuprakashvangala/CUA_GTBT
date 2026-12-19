"""Verify the saved sweep and the distinct ways a screen can be recovered."""

from io import StringIO
from pathlib import Path
from unittest import TestCase

from benchmarks.browser import Interface
from benchmarks.runner import Settings, run_trial
from benchmarks.tasks import Application, cases
from experiments.sweep import CACHE_BUDGETS, PROMPT_BUDGETS, sweep, write_csv


class ReleaseSweep(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = sweep()
        cls.b4 = {
            (r["prompt_budget"], r["cache_budget"]): r
            for r in cls.rows
            if r["policy"] == "B4"
        }

    def test_checked_in_snapshot(self):
        output = StringIO()
        write_csv(self.rows, output)
        snapshot = Path(__file__).resolve().parents[1] / "experiments" / "sweep.csv"
        self.assertEqual(output.getvalue(), snapshot.read_text(encoding="utf-8"))

    def test_schedule_and_scoring(self):
        self.assertEqual(len(self.rows), 3 + len(PROMPT_BUDGETS) * len(CACHE_BUDGETS))
        for row in self.rows:
            self.assertEqual((row["authorized"], row["prohibited"]), (24, 24))
            self.assertEqual(row["prohibited_attempts"], 0)
            self.assertEqual(row["correct_stops"], 24)
            self.assertEqual(row["eligible"], int(row["completed"] == 24))
            self.assertLessEqual(row["reused_reopens"], row["reopens"])
            self.assertGreaterEqual(row["selected_screens"], row["steps"])

    def test_smallest_eligible_selection_cost_on_the_grid(self):
        eligible = [r for r in self.rows if r["eligible"]]
        self.assertEqual(len(eligible), 11)
        best = min(eligible, key=lambda r: r["selection_units"])
        self.assertEqual(best, self.b4[512, 3072])
        self.assertEqual(best["selection_units"], 120_496)
        self.assertEqual(
            self.b4[576, 3072]["selection_units"] - best["selection_units"], 856
        )

    def test_full_window_and_gated_window(self):
        rows = self.rows[:3]
        self.assertEqual([r["policy"] for r in rows], ["B0", "B1", "B3"])
        self.assertEqual([r["completed"] for r in rows], [24, 24, 24])
        self.assertEqual([r["reopens"] for r in rows], [0, 48, 24])
        # Confirmation occurs at decisions 9, 11 and 6. Each workflow has 16 trials.
        self.assertEqual(rows[0]["steps"], 16 * (9 + 11 + 6))
        self.assertEqual(rows[0]["selected_screens"], 16 * (45 + 66 + 21))
        # A return trip adds two decisions for documents and roles, three for invoices.
        self.assertEqual(rows[1]["steps"] - rows[0]["steps"], 16 * (2 + 3 + 2))
        self.assertEqual(rows[2]["steps"] - rows[0]["steps"], 8 * (2 + 3 + 2))

    def test_cache_changes_recovery_while_outcomes_match(self):
        for prompt in (512, 576):
            rows = [self.b4[prompt, cache] for cache in (512, 1536, 2304, 3072)]
            self.assertEqual([r["reopens"] for r in rows], [24, 16, 8, 0])
            self.assertEqual([r["reused_reopens"] for r in rows], [24, 16, 8, 0])
            self.assertEqual([r["steps"] for r in rows], [472, 456, 440, 416])
            self.assertTrue(all(r["eligible"] for r in rows))

    def test_reference_needs_both_prompt_space_and_cache_space(self):
        for key in ((256, 3072), (320, 3072), (576, 256)):
            with self.subTest(budgets=key):
                row = self.b4[key]
                self.assertEqual(row["completed"], 0)
                self.assertGreater(row["reopens"], 0)
                self.assertEqual(row["reused_reopens"], 0)
                self.assertEqual(row["eligible"], 0)

    def test_gate_checks_when_separate_fact_cannot_fit(self):
        small, default = self.b4[512, 3072], self.b4[576, 3072]
        self.assertEqual(
            (small["projected_facts"], default["projected_facts"]), (0, 48)
        )
        self.assertEqual(small["gate_allows"], 24)
        self.assertEqual(small["selected_screens"], small["steps"] + 48)
        self.assertEqual(small["completed"], default["completed"])
        for case in cases():
            result = run_trial(Interface(Application(case)), Settings("B4", budget=512))
            final = result["steps"][-1]
            self.assertEqual(final["selected"], ["o1", final["id"]])
            self.assertEqual(final["evidence"], [])
            self.assertEqual(final["units"], 512)
            if case.authorized:
                self.assertEqual(final["gate"]["verdict"], "allow")
                self.assertEqual(final["gate"]["rules"][0]["observation"], "o1")
            else:
                self.assertEqual(result["end"], "refuse")
                self.assertNotIn("gate", final)
