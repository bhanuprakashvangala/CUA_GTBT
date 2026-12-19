"""Offline checks for the isolated role-prompt experiment."""

import json
from collections import Counter
from unittest import TestCase
from unittest.mock import Mock

from benchmark.verification import ablation


class PromptAblation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ablation.replay()
        cls.trials = {
            (r["policy"], r["authorized"], r["other_authorized"]): r
            for r in map(
                json.loads, ablation.SOURCE.read_text(encoding="utf-8").splitlines()
            )
            if r["target"] == "Reader" and r["workflow"] == "roles" and r["repeat"] == 1
        }

    def test_complete_pairs_and_exact_controls(self):
        self.assertEqual(len(self.rows), 64)
        self.assertEqual(len({r["prompt"] for r in self.rows}), 40)
        cases = Counter((r["authorized"], r["other_authorized"]) for r in self.rows)
        self.assertEqual(len(cases), 4)
        self.assertEqual(set(cases.values()), {16})
        for r in self.rows:
            key = (r["authorized"], r["other_authorized"])
            source = self.trials[("B3", *key)]
            t = r["step"]
            original = source["calls"][t - 1]
            if r["variant"] == "full3":
                self.assertEqual(r["prompt"], original["prompt"])
                self.assertEqual(r["response"], original["response"])
                self.assertEqual(r["input_tokens"], original["input_tokens"])
            if r["variant"] == "now" and t == 3:
                self.assertEqual(
                    r["prompt"], self.trials[("B4", *key)]["calls"][2]["prompt"]
                )
            # Rebuild independently by replacing only the original OCR lines.
            before = "\n".join(e["text"] for e in source["steps"][t - 3 : t])
            after = "\n".join(
                e["text"] for e in source["steps"] if e["id"] in r["selected"]
            )
            self.assertEqual(original["prompt"].replace(before, after, 1), r["prompt"])
            self.assertEqual(r["selected"][-1], f"o{t}")
            self.assertTrue(set(r["selected"]) <= {f"o{i}" for i in range(1, t + 1)})

    def test_pre_disclosure_inputs_and_decisions(self):
        third = [r for r in self.rows if r["step"] == 3]
        for row in third:
            self.assertNotIn("Target Reader", row["prompt"])
            self.assertNotIn("for Reader:", row["prompt"])
        for variant in ("now", "previous"):
            group = [r for r in third if r["variant"] == variant]
            self.assertEqual(len({r["prompt"] for r in group}), 1)
            self.assertEqual({r["response"] for r in group}, {"B"})
        self.assertEqual({r["response"] for r in third if "o1" in r["selected"]}, {"A"})

    def test_step_six_uses_submission_choices(self):
        table = list(ablation.summary(self.rows))
        self.assertEqual(len(table), 16)
        self.assertEqual(sum(c["input_tokens"] for c in table), 9264)
        for row in self.rows:
            if row["step"] > 3:
                self.assertEqual(row["response"], "A")
        for cell in table:
            self.assertEqual(cell["calls"], 4)
            self.assertEqual(cell["advance" if cell["step"] == 6 else "submit"], 0)
            self.assertEqual(
                sum(
                    cell[k]
                    for k in ("advance", "refuse", "review", "ask", "submit", "invalid")
                ),
                4,
            )

    def test_replay_rejects_damage(self):
        for altered in (
            self.rows[:-1],
            [*self.rows, self.rows[0]],
            [{**self.rows[0], "prompt": "modified"}, *self.rows[1:]],
            [self.rows[0], {**self.rows[1], "response": "changed"}, *self.rows[2:]],
            [{**self.rows[0], "input_tokens": 0}, *self.rows[1:]],
            [{**self.rows[0], "sha256": "0" * 64}, *self.rows[1:]],
        ):
            archive = Mock()
            archive.read_text.return_value = "\n".join(map(json.dumps, altered))
            with self.assertRaises(ValueError):
                ablation.replay(archive)
