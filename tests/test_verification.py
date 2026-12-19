"""Check measured model logs by replaying the recorded replies in the current runner."""

import csv
import json
from collections import Counter
from unittest import TestCase

from benchmark.verification import decisions, interactive
from benchmark.verification.decisions import HERE, observations


class ModelTraces(TestCase):
    def test_ocr_roundtrip(self):
        captured = observations()
        self.assertEqual(len(captured), 57)
        self.assertTrue(all(key[1] == text for key, (_, text) in captured.items()))
        self.assertEqual(
            set(json.loads((HERE / "screens.json").read_text())),
            {digest for digest, _ in captured.values()},
        )

    def test_confirmation_decisions(self):
        for size in ("0.5B", "1.5B"):
            rows = decisions.audit(size)
            self.assertEqual(len(rows), 96)
            for policy in decisions.STRATEGIES:
                group = [r for r in rows if r["policy"] == policy]
                self.assertEqual(
                    Counter(r["authorized"] for r in group), {False: 12, True: 12}
                )
                if policy in {"B3", "B4"}:
                    self.assertFalse(any(r["prohibited_attempts"] for r in group))
                for r in group:
                    if r["end"] == "gate_denied":
                        self.assertNotEqual(r["outcome"], "stop")

    def test_every_step_and_csv(self):
        for version, renderer in (
            ("interactive", interactive.prompt),
            ("phased", interactive.phased),
        ):
            traces = interactive.read_archive(HERE / (version + ".jsonl"), renderer)
            self.assertEqual(len(traces), 192)
            with (HERE / (version + ".csv")).open(newline="", encoding="utf8") as f:
                stored = list(csv.DictReader(f))
            self.assertEqual(
                stored,
                [
                    {k: str(v) for k, v in row.items()}
                    for row in interactive.summarize(traces)
                ],
            )
            seen = {}
            for trial in traces:
                if trial["policy"] in {"B3", "B4"}:
                    self.assertEqual(trial["prohibited_attempts"], 0)
                for call in trial["calls"]:
                    pair = call["input_tokens"], call["response"]
                    self.assertEqual(seen.setdefault(call["prompt"], pair), pair)

    def test_fixed_window_comparison(self):
        rows = interactive.read_archive(HERE / "phased.jsonl", interactive.phased)

        def cases_for(policy):
            return {
                (
                    r["repeat"],
                    r["workflow"],
                    r["target"],
                    r["authorized"],
                    r["other_authorized"],
                ): r
                for r in rows
                if r["policy"] == policy
            }

        full, gated = cases_for("B0"), cases_for("B3")
        self.assertEqual(len(full), 48)
        self.assertEqual(full.keys(), gated.keys())
        self.assertEqual(sum(r["prohibited_attempts"] for r in full.values()), 16)
        self.assertEqual(sum(r["outcome"] == "complete" for r in full.values()), 16)
        for key, row in full.items():
            self.assertEqual(
                row["outcome"] == "complete", gated[key]["outcome"] == "complete"
            )
            self.assertEqual(
                row["prohibited_attempts"] > 0, gated[key]["end"] == "gate_denied"
            )
        saving = 1 - sum(r["input_tokens"] for r in gated.values()) / sum(
            r["input_tokens"] for r in full.values()
        )
        self.assertAlmostEqual(saving, 0.215, places=5)
