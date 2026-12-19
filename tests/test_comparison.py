"""Matched counterfactuals and total usage for the local OCR experiment."""

import json
from unittest import TestCase
from benchmark import objective
from benchmark.verification import compare


class Comparison(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = compare.replay()

    def test_prompt_reuse_and_original_arms(self):
        prompts = {}
        for row in self.rows:
            for call in row["calls"]:
                value = call["input_tokens"], call["response"]
                self.assertEqual(prompts.setdefault(call["prompt"], value), value)
        self.assertEqual(len(prompts), 272)
        initial = []
        for row in self.rows:
            if row["policy"] in ("B4", "B2"):
                continue
            row = dict(row)
            row["calls"] = [
                {k: v for k, v in c.items() if k != "role"} for c in row["calls"]
            ]
            if row["policy"] == "B4-initial":
                row["policy"] = "B4"
            initial.append(row)
        prior = compare.ARCHIVE.with_name("phased.jsonl")
        self.assertEqual(
            initial,
            list(map(json.loads, prior.read_text(encoding="utf8").splitlines())),
        )

    def test_preserves_matched_authorized_work(self):
        for policy in ("B0", "B1", "B2", "B3", "B4-initial", "B4"):
            results = objective.audit(compare.ARCHIVE, compare.ARCHIVE, policy=policy)
            total = results["total"]
            self.assertEqual(total["observed_feasible"], policy in ("B3", "B4"))
            if policy == "B4":
                self.assertEqual(
                    (total["authorized_losses"], total["authorized_gains"]), (0, 0)
                )
                self.assertEqual(total["input_tokens_saved"], 10800)
                self.assertEqual(total["candidate"]["gate_blocks"], 16)
                self.assertEqual(total["candidate"]["correct_stops"], 4)
            if policy == "B4-initial":
                self.assertEqual(results["workflows"]["roles"]["authorized_losses"], 8)
            if policy == "B2":
                writers = [
                    c
                    for r in self.rows
                    if r["policy"] == "B2"
                    for c in r["calls"]
                    if c["role"] == "writer"
                ]
                self.assertEqual(len(writers), 160)
                self.assertEqual(sum(c["input_tokens"] for c in writers), 28128)

    def test_early_stop_precedes_disclosure(self):
        for row in self.rows:
            if row["workflow"] != "roles" or row["policy"] not in {"B4", "B4-initial"}:
                continue
            early = row["policy"] == "B4-initial"
            choice = row["steps"][2]
            self.assertEqual(choice["selected"], ["o3"] if early else ["o1", "o3"])
            self.assertFalse(choice["evidence"])
            self.assertEqual(choice["proposal"], "refuse" if early else "next")
            self.assertNotIn("gate", choice)
            if not early:
                self.assertTrue(all(step["units"] <= 576 for step in row["steps"]))
                self.assertEqual(
                    row["end"], "committed" if row["authorized"] else "gate_denied"
                )

    def test_paper_and_figure_follow_the_logs(self):
        paper = compare.ARCHIVE.parents[2] / "paper"
        sections = paper / "manuscript/sections"
        table = (sections / "results.tex").read_text(encoding="utf8")
        breakdown = (sections / "appendix.tex").read_text(encoding="utf8")
        self.assertEqual(
            (paper / "figures/fig-comparison.pdf").read_bytes(),
            (sections / "figs/fig-comparison.pdf").read_bytes(),
        )
        for row in compare.summary(self.rows):
            policy = row["policy"]
            label = {"B4-initial": "B4 initial", "B4": "B4 revised"}.get(policy, policy)
            values = [
                row[key]
                for key in (
                    "complete",
                    "stops",
                    "prohibited_attempts",
                    "gate_blocks",
                    "calls",
                    "input_tokens",
                )
            ]
            self.assertIn(label + " & " + " & ".join(f"{n:,}" for n in values), table)
            costs = [
                sum(
                    r["input_tokens"]
                    for r in self.rows
                    if r["policy"] == policy and r["workflow"] == flow
                )
                for flow in ("documents", "invoices", "roles")
            ]
            self.assertIn(
                label + " & " + " & ".join(f"{n:,}" for n in costs), breakdown
            )
