"""Tests for aggregate consistency in the exploratory application study."""

import unittest

from paper.exploration import check as app


class ApplicationStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = app.check()
        cls.p = {
            r["measure"]: int(r["value"]) for r in app.rows(app.SOURCE, "protocol")
        }

    def test_schedule_and_decision_limit(self):
        self.assertEqual(self.report["scheduled"], 168)
        self.assertEqual(self.report["failed_resets"], 5)
        self.assertEqual(self.report["at_last_decision"], 45)
        self.assertEqual(self.report["reported_limit"], 42)

    def test_approval_denominators(self):
        qwen, opus = (self.report["agents"][key] for key in ("Qwen", "Opus"))
        self.assertEqual((qwen["matched"], opus["matched"]), (20, 19))
        self.assertEqual(qwen["bounds_pp"], (-28.6, -23.8))
        self.assertEqual(opus["bounds_pp"], (-33.3, -23.8))
        self.assertEqual((qwen["without_43_pp"], opus["without_43_pp"]), (18.6, 17.6))

    def test_symbol_must_match_table(self):
        data = app.rows(app.SOURCE, "approvals")
        data[0]["full"] = "CII"
        with self.assertRaisesRegex(ValueError, "Table 6"):
            app.check_approvals(data, self.p)

    def test_matching_depends_on_repeat_order(self):
        data = app.rows(app.SOURCE, "approvals")
        slot = next(r for r in data if r["agent"] == "Opus" and r["task"] == "42")
        slot["window"] = "IIX"  # Same marginals, different missing pair.
        with self.assertRaisesRegex(ValueError, "Matched repeat"):
            app.check_approvals(data, self.p)

    def test_score_disagreement_rejected(self):
        data = app.rows(app.SOURCE, "scores")
        data[0]["unchanged"] = "0"
        with self.assertRaisesRegex(ValueError, "Table 7"):
            app.check_scores(data, app.rows(app.SOURCE, "approvals"), self.p)

    def test_later_decisions_cannot_gain_trials(self):
        data = app.rows(app.SOURCE, "decision-counts")
        data[-1]["approved_window"] = "42"
        with self.assertRaisesRegex(ValueError, "decision counts"):
            app.check_curves(
                data,
                app.rows(app.SOURCE, "approvals"),
                app.rows(app.SOURCE, "denials"),
                self.p,
            )


if __name__ == "__main__":
    unittest.main()
