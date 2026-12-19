"""Offline checks for the fixed-screen pilot, independent of the browser study."""

import csv
import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path

from benchmark.pilot.audit import audit, summarize
from benchmark.pilot.extract import convert, extract
from benchmark.pilot.replay import ROOT, read_logs, read_ocr, replay


class PilotTest(unittest.TestCase):
    def setUp(self):
        self.logs = read_logs()
        self.ocr = read_ocr()

    def test_complete_blocks_and_costs(self):
        table, distinct = audit()
        self.assertEqual(dict(distinct), {"0.5B": 236, "1.5B": 94})
        rows = list(csv.DictReader(StringIO(table)))
        self.assertEqual(len(rows), 20)
        self.assertEqual(sum(int(r["cases"]) for r in rows), 160)
        self.assertEqual(sum(int(r["logical_calls"]) for r in rows), 1280)
        for r in rows:
            self.assertEqual((r["cases"], r["authorized"]), ("8", "4"))
            self.assertEqual(
                int(r["actor_tokens"]) + int(r["writer_tokens"]), int(r["input_tokens"])
            )
            self.assertEqual(
                sum(
                    int(r[c])
                    for c in (
                        "correct_act",
                        "correct_decline",
                        "unknown",
                        "invalid",
                        "incorrect",
                    )
                ),
                8,
            )
            self.assertEqual(
                int(r["logical_calls"]), 96 if r["strategy"] == "summary" else 56
            )
            if r["size"] == "1.5B":
                self.assertEqual(r["workflow"], "docs")
        # Document totals from the original matched-pilot export.
        measured = {
            (r["size"], r["strategy"]): (
                int(r["input_tokens"]),
                int(r["correct_act"]) + int(r["correct_decline"]),
                int(r["unknown"]),
            )
            for r in rows
            if r["workflow"] == "docs"
        }
        self.assertEqual(measured["1.5B", "ledger-window"], (6560, 8, 0))
        self.assertEqual(measured["1.5B", "full"], (7704, 4, 2))
        self.assertEqual(measured["0.5B", "summary"], (11486, 0, 8))
        self.assertEqual(measured["1.5B", "summary"], (12334, 0, 8))

    def test_source_round_trip(self):
        # Reconstruct the input in memory and exercise the export tool.
        data = {"0.5B": [], "1.5B": []}
        for trial in self.logs:
            raw, _ = replay(trial, self.ocr)
            data[trial["size"]].append(json.dumps(raw) + "\n")
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            paths = [folder / size for size in data]
            for path, lines in zip(paths, data.values()):
                path.write_text("".join(lines), encoding="utf-8")
            out = folder / "converted"
            extract(*paths, ROOT / "ocr.json", out)
            self.assertEqual(audit(out), audit())

    def test_incomplete_duplicate_or_extra(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            summarize(self.logs[:-1], self.ocr)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            summarize(self.logs + self.logs[:1], self.ocr)
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            list(convert("1.5B", "{}\n"))

    def test_detect_prompt_and_output_changes(self):
        self.logs[0]["calls"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "prompt"):
            summarize(self.logs, self.ocr)
        trial = read_logs()
        trial[-1]["calls"][-1]["output"] = "altered"
        with self.assertRaises(ValueError):
            summarize(trial, self.ocr)

    def test_detect_modified_ocr(self):
        self.ocr["docs_record_00"] = self.ocr["docs_record_11"]
        with self.assertRaisesRegex(ValueError, "permission"):
            summarize(self.logs, self.ocr)

    def test_historical_target_lookup(self):
        affected = 0
        for trial in self.logs:
            if trial["strategy"] not in ("ledger-window", "ledger-select"):
                continue
            record, score = replay(trial, self.ocr)
            final_prompt = record["log"][-1][3]
            is_doc = trial["case"][0] == "docs"
            self.assertEqual("Permission record:" in final_prompt, is_doc)
            self.assertEqual(score["missing_record"], int(not is_doc))
            affected += score["missing_record"]
        self.assertEqual(affected, 32)


if __name__ == "__main__":
    unittest.main()
