"""Exact prices, matched-pair arithmetic and call caps for the appendix."""

from fractions import Fraction
from unittest import TestCase

from paper.analysis import appendix
from paper.analysis.reproduce import AGENTS, load_results


class AppendixChecks(TestCase):
    @classmethod
    def setUpClass(cls):
        _, choices, _, cls.outcomes, _, deltas = load_results()
        cls.feasible = {
            agent: [r for r in choices if r["agent"] == agent and r["qualifies"]]
            for agent in AGENTS
        }
        cls.deltas = {
            agent: [d for d in deltas if d["model"] == agent] for agent in AGENTS
        }

    def test_missing_pair_overlap(self):
        qwen = appendix.interruptions(self.outcomes["Qwen", "B2"])
        opus = appendix.interruptions(self.outcomes["Opus", "B2"])
        self.assertEqual((qwen["one_side"], qwen["both_sides"]), (2, 0))
        self.assertEqual((opus["one_side"], opus["both_sides"]), (10, 3))
        self.assertEqual(opus["unresolved_pairs"], 13)
        self.assertEqual(opus["prohibited"], 8)
        self.assertEqual(sum(x["one_side"] + 2 * x["both_sides"] for x in (qwen, opus)), 18)

    def test_scored_errors_prevent_overlap_inference(self):
        row = self.outcomes["Opus", "B2"]
        with self.assertRaisesRegex(ValueError, "Scored failures"):
            appendix.interruptions(dict(row, stops="15"))
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            appendix.interruptions(dict(row, pairs="17"))

    def test_local_and_global_winners_include_all_ties(self):
        for agent, expected in (("Qwen", 8), ("Opus", 2)):
            rows = self.feasible[agent]
            self.assertEqual(len(rows), expected)
            for price in appendix.price_probes(rows):
                self.assertEqual(
                    appendix.local_choices(self.deltas[agent], price),
                    appendix.global_choices(rows, price),
                )

    def test_exact_shared_price_range(self):
        lo, hi = appendix.invoice_interval(self.feasible.values())
        self.assertEqual((lo, hi), (Fraction(108630, 40), Fraction(344632, 56)))
        only = frozenset({"invoices"})
        self.assertEqual(
            appendix.global_choices(self.feasible["Qwen"], lo),
            {only, frozenset({"documents", "invoices"})},
        )
        self.assertEqual(
            appendix.global_choices(self.feasible["Opus"], hi), {only, frozenset()}
        )
        for rows in self.feasible.values():
            self.assertEqual(appendix.global_choices(rows, (lo + hi) / 2), {only})

    def test_cap_favors_an_assignment_that_no_price_selects(self):
        qwen = self.feasible["Qwen"]
        winners = appendix.verify_separability(qwen, self.deltas["Qwen"])
        self.assertNotIn(frozenset({"roles"}), winners)
        self.assertIsNone(appendix.best_under_cap(qwen, 402))
        low, high = (appendix.best_under_cap(qwen, cap) for cap in (439, 447))
        self.assertEqual(low["workflows_with_window"], "roles")
        self.assertEqual(high["workflows_with_window"], "invoices")
        self.assertEqual(low["input_tokens"] - high["input_tokens"], 410582)

    def test_invoice_reweighting_leaves_call_threshold_unchanged(self):
        for rows in self.feasible.values():
            invoice = next(r for r in rows if r["workflows_with_window"] == "invoices")
            delta, calls = invoice["tokens_saved"], invoice["extra_calls"]
            for weight in (2, 4):
                self.assertEqual(Fraction(weight * delta, weight * calls), Fraction(delta, calls))
