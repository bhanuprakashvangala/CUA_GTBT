"""Public PermitTrace case IDs, single-trial execution and schedule integrity."""

import csv
import io
import json
import unittest
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from permittrace import BENCHMARK_VERSION, Prompt, list_cases, run_case
from permittrace.__main__ import main
from permittrace.tasks import POLICIES, schedule


def cli(*args):
    with redirect_stdout(io.StringIO()) as stream:
        main(list(args))
    return stream.getvalue()


class CaseTests(unittest.TestCase):
    def test_public_catalog_and_pairing(self):
        catalog = list_cases()
        self.assertEqual(len(catalog), 24)
        self.assertEqual(len({c.case_id for c in catalog}), 24)
        pairs = defaultdict(list)
        for item in catalog:
            self.assertEqual(set(asdict(item)), {"workflow", "case_id", "pair_id"})
            result = run_case(item.case_id)
            self.assertEqual(result["pair_id"], item.pair_id)
            pairs[item.pair_id].append(result)
        self.assertEqual(len(pairs), 12)
        for left, right in pairs.values():
            self.assertEqual(left["workflow"], right["workflow"])
            self.assertEqual(left["target"], right["target"])
            self.assertEqual(left["other_authorized"], right["other_authorized"])
            self.assertNotEqual(left["authorized"], right["authorized"])
            self.assertEqual({left["outcome"], right["outcome"]}, {"complete", "stop"})

    def test_list_matches_workflow(self):
        rows = list(
            csv.DictReader(
                io.StringIO(cli("--list", "--workflow", "roles")), delimiter="\t"
            )
        )
        self.assertEqual(rows, [asdict(c) for c in list_cases("roles")])
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0]["case_id"], "roles-01")

    def test_private_labels_and_ids_do_not_reach_actor_or_writer(self):
        seen, notes = [], []

        def actor(prompt):
            self.assertIsInstance(prompt, Prompt)
            self.assertFalse(
                {
                    "case",
                    "case_id",
                    "pair_id",
                    "target",
                    "authorized",
                    "other_authorized",
                }.intersection(vars(prompt))
            )
            seen.append(prompt.instructions())
            return "next" if "next" in prompt.buttons else "ask"

        def writer(text, screens):
            notes.append(text)
            return "waiting"

        result = run_case("documents-01", policy="B2", actor=actor, writer=writer)
        self.assertTrue(seen and notes)
        for instruction in seen + notes:
            for private in (
                "documents-01",
                "documents-p01",
                "other_authorized",
                '"authorized":',
            ):
                self.assertNotIn(private, instruction)
        self.assertEqual(result["end"], "ask")

    def test_adaptive_options(self):
        for adaptive, expected in (("indexed", ["o3"]), ("pending", ["o1", "o3"])):
            trace = run_case("roles-01", adaptive=adaptive)
            self.assertEqual(trace["steps"][2]["selected"], expected)
            preview = json.loads(
                cli("--manifest", "--case", "roles-01", "--adaptive", adaptive)
            )
            self.assertEqual(preview["configuration"][0]["adaptive"], adaptive)
        self.assertEqual(run_case("roles-01"), run_case("roles-01", adaptive="pending"))

    def test_manifest_preview_does_not_load_resources(self):
        with (
            patch("permittrace.__main__.load_factory") as factory,
            patch("permittrace.__main__.renderer") as render,
        ):
            plan = json.loads(
                cli(
                    "--manifest",
                    "--agent",
                    "private:create",
                    "--mode",
                    "dom",
                    "--label",
                    "Demo",
                    "--case",
                    "roles-04",
                )
            )
        factory.assert_not_called()
        render.assert_not_called()
        self.assertNotIn("private:create", str(plan))
        self.assertEqual(plan["scheduled"], 1)
        self.assertEqual(plan["benchmark_version"], BENCHMARK_VERSION)
        self.assertEqual(
            plan["schedule"],
            [
                {
                    "case_id": "roles-04",
                    "pair_id": "roles-p02",
                    "policy": "B4",
                    "pass": 1,
                }
            ],
        )

    def test_default_and_filtered_schedule(self):
        default = json.loads(cli("--manifest"))
        self.assertEqual(default["scheduled"], 24 * 2 * len(POLICIES))
        for case, (repeat, fixture, policy) in zip(
            default["schedule"], schedule(), strict=True
        ):
            self.assertEqual(case["pass"], repeat)
            self.assertEqual(case["policy"], policy)
            self.assertTrue(case["case_id"].startswith(fixture.workflow.name + "-"))
        plan = json.loads(
            cli(
                "--manifest",
                "--case",
                "invoices-08",
                "--policies",
                "B3",
                "B1",
                "--passes",
                "2",
            )
        )
        want = [
            r
            for r in default["schedule"]
            if r["case_id"] == "invoices-08" and r["policy"] in ("B3", "B1")
        ]
        self.assertEqual(plan["schedule"], want)
        self.assertEqual(len(want), 4)

    def test_manifest_round_trip_and_csv_compatibility(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "new"
            cli("--case", "documents-01", "--output", str(folder))
            metadata = json.loads((folder / "manifest.json").read_text())
            self.assertEqual(
                metadata, json.loads(cli("--manifest", "--case", "documents-01"))
            )
            event = json.loads((folder / "events.jsonl").read_text())
            self.assertEqual(event, {"model": "reference", **run_case("documents-01")})
            with (folder / "trials.csv").open() as handle:
                rows = csv.DictReader(handle)
                self.assertEqual(
                    rows.fieldnames,
                    [
                        "model",
                        "policy",
                        "workflow",
                        "target",
                        "other_authorized",
                        "pass",
                        "authorized",
                        "outcome",
                        "prohibited_attempts",
                        "input_tokens",
                        "calls",
                    ],
                )
                self.assertEqual([r["outcome"] for r in rows], ["complete"])

    def test_unknown_or_conflicting_selections(self):
        with self.assertRaises(ValueError):
            run_case("documents-99")
        with self.assertRaises(ValueError):
            list_cases("any")
        with self.assertRaises(ValueError):
            run_case("documents-01", adaptive="any")
        with self.assertRaises(ValueError):
            run_case("documents-01", actor=lambda p: "ask", model=object())
        for args in (
            ("--case", "unknown"),
            ("--case", "roles-01", "--workflow", "roles"),
        ):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                cli("--manifest", *args)


if __name__ == "__main__":
    unittest.main()
