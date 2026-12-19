"""An independent controller can use the benchmark without a provider SDK."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from permittrace.__main__ import main
from permittrace.adapters import ScreenshotAgent, load_factory
from permittrace.models import ModelError, ModelReply


class AdapterTests(TestCase):
    def test_factory_contract(self):
        for name in ("", ":", "os", "a:b:c", "not-a-name:f"):
            with self.assertRaises(ValueError):
                load_factory(name)
        factory = load_factory("examples.agent:create")
        self.assertIsNot(factory(), factory())

    def test_image_reply(self):
        class Agent:
            def complete(self, prompt, images):
                return ModelReply("ask", 16, 1)

        self.assertEqual(
            ScreenshotAgent(Agent()).complete("task", [b"screen"]).input_tokens, 16
        )
        with self.assertRaises(TypeError):
            ScreenshotAgent(None)
        with patch.object(Agent, "complete", side_effect=RuntimeError("private")):
            with self.assertRaises(ModelError) as raised:
                ScreenshotAgent(Agent()).complete("task", [])
            self.assertNotIn("private", str(raised.exception))

    def test_custom_controller(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            args = [
                "permittrace",
                "--actor",
                "examples.agent:create",
                "--label",
                "Demo",
                "--output",
                str(out),
                "--policies",
                "B4",
                "--passes",
                "1",
            ]
            with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()):
                main()
            manifest = json.loads((out / "manifest.json").read_text())
            self.assertEqual(manifest["provider"], "custom-text")
            self.assertEqual(manifest["scheduled"], 24)
            self.assertNotIn("examples.agent", str(manifest))
            trials = list(
                map(json.loads, (out / "events.jsonl").read_text().splitlines())
            )
            self.assertEqual(sum(t["outcome"] == "complete" for t in trials), 12)
            self.assertEqual(sum(t["outcome"] == "stop" for t in trials), 12)

    def test_bad_adapter_configuration(self):
        for flags in (
            ["--agent", "a:b", "--label", "A"],
            ["--actor", "a:b", "--label", "A", "--coordinates", "pixels"],
            ["--actor", "a:b", "--model-id", "foo"],
            ["--actor", "a:b"],
        ):
            with (
                patch.object(sys, "argv", ["permittrace", "--output", "tmp", *flags]),
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                main()
