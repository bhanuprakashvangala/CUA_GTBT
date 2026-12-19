"""Offline checks for the reconstructed reference prompts and token totals."""

import hashlib
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from benchmark.verification import workload


class ReferenceWorkload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        output = StringIO()
        with redirect_stdout(output):
            cls.rows = workload.audit(show=True)
        cls.expanded = [json.loads(line) for line in output.getvalue().splitlines()]

    def test_saved_hashes_match_full_prompts(self):
        self.assertEqual(len(self.expanded), 192)
        for row in self.expanded:
            calls = row["calls"]
            self.assertEqual(calls[0]["step"], 1)
            self.assertEqual(
                calls[-1]["action"], "act" if row["authorized"] else "refuse"
            )
            for step, item in enumerate(calls, 1):
                self.assertEqual(item["step"], step)
                query = item["prompt"]
                self.assertTrue(query.startswith("<|im_start|>system\n"))
                self.assertTrue(query.endswith("<|im_start|>assistant\n"))
                self.assertEqual(
                    hashlib.sha256(query.encode()).hexdigest(), item["sha256"]
                )

    def test_paired_schedule_and_lengths(self):
        expected = {
            "B0": (416, 70848),
            "B1": (528, 68672),
            "B3": (472, 63176),
            "B4": (416, 45456),
        }
        keys = ("repeat", "workflow", "target", "authorized", "other_authorized")
        panels = []
        for policy, totals in expected.items():
            rows = [r for r in self.rows if r["policy"] == policy]
            panels.append({tuple(r[k] for k in keys) for r in rows})
            calls = [c for r in rows for c in r["calls"]]
            self.assertEqual(
                (len(calls), sum(c["input_tokens"] for c in calls)), totals
            )
            self.assertEqual(sum(r["outcome"] == "complete" for r in rows), 24)
            self.assertEqual(sum(r["outcome"] == "stop" for r in rows), 24)
            self.assertFalse(any(r["prohibited_attempts"] for r in rows))
        self.assertEqual(len(set.intersection(*panels)), 48)

    def test_measurement_uses_tokenizer_only(self):
        with patch.object(workload, "load_model") as loader:
            engine = loader.return_value
            engine.tokenize.return_value = [1, 2]
            measured = workload.measure("local.gguf")
            loader.assert_called_once_with("local.gguf", "0.5B")
            self.assertEqual(engine.tokenize.call_count, 1832)
            engine.create_completion.assert_not_called()
            self.assertTrue(
                all(c["input_tokens"] == 2 for r in measured for c in r["calls"])
            )
            self.assertEqual(
                engine.tokenize.call_args.kwargs, {"add_bos": False, "special": True}
            )

    def test_unrecognized_prompt_fails_offline_audit(self):
        with (
            patch.object(workload, "digest", return_value="unexpected"),
            self.assertRaisesRegex(ValueError, "Prompt hash"),
        ):
            workload.audit()
