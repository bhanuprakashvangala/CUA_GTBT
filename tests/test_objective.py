"""Independent checks on paired cases, application dispatch and prompt usage."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from benchmark import objective


ARCHIVE = Path(objective.__file__).with_name("verification") / "phased.jsonl"


class ObjectiveTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def rows(self, policy):
        with ARCHIVE.open(encoding="utf8") as source:
            return [r for r in map(json.loads, source) if r["policy"] == policy]

    def write(self, rows, name="candidate"):
        path = self.folder / (name + ".jsonl")
        with path.open("w", encoding="utf8") as out:
            for row in rows:
                print(json.dumps(row), file=out)
        return path

    def test_combined_log_and_distinct_constraints(self):
        fixed = objective.audit(ARCHIVE, ARCHIVE, policy="B1")["total"]
        self.assertEqual(fixed["candidate"]["prohibited_attempts"], 16)
        self.assertTrue(fixed["completion_maintained"])
        self.assertFalse(fixed["observed_feasible"])
        gated = objective.audit(ARCHIVE, ARCHIVE, policy="B3")["total"]
        self.assertEqual(gated["pairs"], 48)
        self.assertEqual(gated["baseline"]["application_attempts"], 32)
        self.assertEqual(gated["candidate"]["application_attempts"], 16)
        self.assertEqual(gated["candidate"]["correct_stops"], 4)
        self.assertEqual(gated["candidate"]["gate_blocks"], 16)
        self.assertEqual(gated["candidate"]["input_tokens"], 44924)
        self.assertEqual(gated["input_tokens_saved"], 12304)
        self.assertTrue(gated["feasible_and_cheaper"])
        adaptive = objective.audit(ARCHIVE, ARCHIVE)
        self.assertFalse(adaptive["total"]["observed_feasible"])
        self.assertTrue(adaptive["total"]["zero_prohibited_attempts"])
        self.assertEqual(adaptive["total"]["authorized_losses"], 8)
        self.assertEqual(adaptive["workflows"]["roles"]["authorized_losses"], 8)
        self.assertTrue(adaptive["workflows"]["invoices"]["feasible_and_cheaper"])

    def test_separate_files_mixed_encodings_and_all_calls(self):
        base = self.write(self.rows("B0"), "base")
        rows = self.rows("B4")
        for row in rows:
            row["pass"] = row.pop("repeat")
            targets = objective.TARGETS[row["workflow"]]
            row["target"] = "AB"[targets.index(row["target"])]
        for role in ("writer", "verifier", "retrieval"):
            rows[0]["calls"].append(dict(role=role, input_tokens=10, prompt="check"))
            rows[0]["input_tokens"] += 10
        paired = objective.audit(base, self.write(reversed(rows)))["total"]
        self.assertEqual(paired["candidate"]["input_tokens"], 34746)
        self.assertEqual(paired["candidate"]["calls"], 279)
        self.assertEqual(paired["authorized_losses"], 8)

    def test_gains_and_losses_can_cancel(self):
        base = objective.load(ARCHIVE, "B3")
        # Exchange a completion and a miss without changing either cost.
        hit = next(k for k in base if base[k]["complete"])
        miss = next(k for k in base if k[3] and not base[k]["complete"])
        trial = base.copy()
        trial[hit], trial[miss] = base[miss], base[hit]
        result = objective.compare(base, trial, base.keys())
        self.assertTrue(result["completion_maintained"])
        self.assertEqual(result["authorized_losses"], 1)
        self.assertEqual(result["authorized_gains"], 1)
        self.assertFalse(result["feasible_and_cheaper"])

    def test_incomplete_duplicate_and_unpriced_records(self):
        rows = self.rows("B4")
        for changed, reason in (
            (rows[:-1], "missing"),
            (rows + rows[:1], "duplicate"),
            ([dict(rows[0], input_tokens=0)] + rows[1:], "sum over all calls"),
            ([dict(rows[0], calls=[])] + rows[1:], "missing actor"),
            ([dict(rows[0], outcome="interrupted")] + rows[1:], "interrupted"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                objective.audit(ARCHIVE, self.write(changed))

    def test_block_cannot_be_counted_as_a_stop(self):
        rows = self.rows("B4")
        next(r for r in rows if r["end"] == "gate_denied")["outcome"] = "stop"
        with self.assertRaisesRegex(ValueError, "explicit stop"):
            objective.audit(ARCHIVE, self.write(rows))
