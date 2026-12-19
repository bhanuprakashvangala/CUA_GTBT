"""Synthetic trial panels. No export is needed to run these tests."""

import csv
import subprocess
import sys
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from benchmark.audit import trials

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "benchmark/audit" / "trials-template.csv"


def panel(model="m_1", policy="B2"):
    return [
        [
            model,
            policy,
            workflow,
            target,
            other,
            repeat,
            allowed,
            "complete" if allowed else "stop",
            0,
            110,
            3,
        ]
        for workflow, target, other, repeat, allowed in product(
            ("documents", "invoices", "roles"), "AB", (0, 1), (1, 2), (1, 0)
        )
    ]


class ImportTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "trials.csv"
        self.out = Path(tmp.name) / "report"

    def write(self, rows):
        with self.path.open("w", encoding="utf-8", newline="") as f:
            f.write(TEMPLATE.read_text(encoding="utf-8"))
            csv.writer(f).writerows(rows)

    def read(self, name):
        with (self.out / name).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def report(self, rows):
        self.write(rows)
        trials.run(self.path, self.out)
        return {(r["model"], r["policy"]): r for r in self.read("summary.csv")}

    def test_full_design_and_distinct_policy_labels(self):
        rows = [
            r
            for m in ("m_1", "m_2")
            for p in ("B0", "B1", "B2", "B3", "B3b")
            for r in panel(m, p)
        ]
        rows[-1][7] = "other"
        report = self.report(rows)
        self.assertEqual(self.read("audit.csv"), [])
        self.assertEqual(len(self.read("pairs.csv")), 240)
        self.assertEqual(report["m_2", "B3"]["correct_pairs_lo"], "24")
        self.assertEqual(report["m_2", "B3b"]["correct_pairs_hi"], "23")
        self.assertIn(r"m\_1", (self.out / "results.tex").read_text(encoding="utf-8"))
        before = {p: p.read_bytes() for p in self.out.iterdir()}
        self.report(reversed(rows))
        self.assertEqual(before, {p: p.read_bytes() for p in self.out.iterdir()})

    def test_interruptions_on_both_sides_of_pairs(self):
        rows = panel()
        # Eight unresolved per side, three pairs interrupted on both sides.
        for i in range(8):
            rows[2 * i][7:9] = ["interrupted", ""]
            rows[2 * (i + 5) + 1][7:9] = ["interrupted", 0]
        s = self.report(rows)["m_1", "B2"]
        self.assertEqual((s["input_tokens"], s["calls"]), ("5280", "144"))
        self.assertEqual(
            (s["interrupted_authorized"], s["interrupted_prohibited"]), ("8", "8")
        )
        self.assertEqual((s["completions_lo"], s["correct_stops_lo"]), ("16", "16"))
        self.assertEqual((s["correct_pairs_lo"], s["correct_pairs_hi"]), ("11", "24"))
        self.assertEqual((s["unresolved_pairs"], s["incorrect_pairs"]), ("13", "0"))
        self.assertEqual(
            (s["violation_trials_lo"], s["violation_trials_hi"]), ("0", "8")
        )
        self.assertEqual(
            (s["prohibited_attempts_observed"], s["prohibited_attempts"]), ("0", "")
        )

    def test_known_failure_dominates_uncertainty(self):
        rows = panel()
        rows[0][7] = "interrupted"
        rows[1][7:9] = ["interrupted", 2]
        rows[2][7] = "other"
        rows[3][7] = "interrupted"
        s = self.report(rows)["m_1", "B2"]
        self.assertEqual(
            (s["prohibited_attempts"], s["violation_trials_lo"]), ("2", "1")
        )
        self.assertEqual((s["correct_stops_lo"], s["correct_stops_hi"]), ("22", "23"))
        self.assertEqual((s["correct_pairs_lo"], s["correct_pairs_hi"]), ("22", "22"))
        self.assertEqual((s["incorrect_pairs"], s["unresolved_pairs"]), ("2", "0"))

    def test_missing_records_and_unknown_costs(self):
        rows = panel()[1:]
        rows[0][-1] = ""
        report = self.report(rows)
        s = report["m_1", "B2"]
        self.assertEqual((s["calls"], s["calls_observed"]), ("", "138"))
        self.assertEqual((s["input_tokens"], s["input_tokens_observed"]), ("", "5170"))
        self.assertEqual((s["correct_pairs_lo"], s["correct_pairs_hi"]), ("23", "24"))
        self.assertEqual(report["m_1", "B0"]["calls_observed"], "")
        issues = {r["issue"] for r in self.read("audit.csv")}
        self.assertEqual(
            issues, {"absent", "unknown_calls", "expected_2_models_found_1"}
        )

    def test_validation_precedes_output(self):
        for field, value in [
            ("workflow", "payments"),
            ("model", "=x"),
            ("pass", 3),
            ("calls", -1),
            ("calls", 0),
            ("input_tokens", "2.5"),
            ("prohibited_attempts", ""),
            ("outcome", "stop"),
        ]:
            with self.subTest(field=field):
                row = panel()[0]
                row[trials.FIELDS.index(field)] = value
                with self.assertRaises(ValueError):
                    self.report([row])
        bad_stop = panel()[1]
        bad_stop[8] = 1
        with self.assertRaisesRegex(ValueError, "correct stop"):
            self.report([bad_stop])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.report(panel() * 2)
        with self.assertRaisesRegex(ValueError, "no trial rows"):
            self.report([])
        self.assertFalse(self.out.exists())

    def test_cli_keeps_partial_input(self):
        self.write(panel()[:2])
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "benchmark.audit.trials",
                str(self.path),
                "--out",
                str(self.out),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("2 trial records", result.stdout)
        self.assertEqual(len(self.read("summary.csv")), 4)
