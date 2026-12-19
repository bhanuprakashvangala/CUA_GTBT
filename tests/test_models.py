"""Offline adapter checks. Every request uses a test double."""

import base64
import json
import sys
import unittest
from unittest.mock import Mock, patch

from permittrace import models

PNG = b"\x89PNG\r\n\x1a\nimage-one"
JPEG = b"\xff\xd8\xffimage-two"
TEXT = "Read the ordered screenshots."


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.settings = {
            "CUA_COMPATIBLE_URL": "https://example.invalid/v1/chat/completions",
            "CUA_COMPATIBLE_API_KEY": "placeholder",
        }
        self.getenv = self.mock("os.getenv", side_effect=self.settings.get)
        self.https = self.mock("HTTPSConnection")
        self.http = self.mock("HTTPConnection")
        self.sdk = self.mock("_bedrock_client")
        self.chat = models.make_model("compatible", "chat-model")
        self.bedrock = models.make_model("bedrock", "runtime-model")

    def mock(self, name, **options):
        target = patch("permittrace.models." + name, **options)
        self.addCleanup(target.stop)
        return target.start()

    def chat_response(self, body):
        response = self.https.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(body).encode()
        return response

    def test_factory_is_offline(self):
        self.getenv.assert_not_called()
        self.sdk.assert_not_called()
        self.https.assert_not_called()
        self.http.assert_not_called()
        for provider, name in (("other", "model"), ("compatible", " ")):
            with self.assertRaises(ValueError):
                models.make_model(provider, name)

    def test_bad_input_stops_before_transport(self):
        for adapter in (self.chat, self.bedrock):
            for prompt, images, limit in (
                ("", [], 12),
                (TEXT, [b"invalid"], 2),
                (TEXT, [], False),
                (TEXT, [], 0),
            ):
                with self.assertRaises(ValueError):
                    adapter.complete(prompt, images, max_tokens=limit)
        self.sdk.assert_not_called()
        self.https.assert_not_called()

    def test_compatible_screenshots_and_usage(self):
        self.chat_response(
            {
                "choices": [{"message": {"content": "reply"}}],
                "usage": {"prompt_tokens": 150, "completion_tokens": 7},
            }
        )
        self.assertEqual(
            self.chat.complete(TEXT, [PNG, JPEG], max_tokens=83),
            models.ModelReply("reply", 150, 7),
        )
        self.https.assert_called_once_with("example.invalid", None, timeout=120)
        client = self.https.return_value
        args, options = client.request.call_args
        self.assertEqual(args, ("POST", "/v1/chat/completions"))
        self.assertEqual(options["headers"]["Authorization"], "Bearer placeholder")
        body = json.loads(options["body"])
        self.assertEqual((body["model"], body["max_tokens"]), ("chat-model", 83))
        prompt, first, second = body["messages"][0]["content"]
        self.assertEqual(prompt["text"], TEXT)
        for block, mime, image in ((first, "png", PNG), (second, "jpeg", JPEG)):
            prefix, payload = block["image_url"]["url"].split(",")
            self.assertEqual(prefix, "data:image/" + mime + ";base64")
            self.assertEqual(base64.b64decode(payload), image)
        client.close.assert_called_once()

    def test_unsafe_endpoints(self):
        for url in (
            "",
            "http://example.invalid/api",
            "https://@example.invalid/api",
            "https://example.invalid/api?key=value",
            "http://localhost.example.invalid/api",
        ):
            self.settings["CUA_COMPATIBLE_URL"] = url
            with self.assertRaises(models.ModelError):
                self.chat.complete(TEXT, [])
        self.https.assert_not_called()
        self.http.assert_not_called()

    def test_loopback_no_auth_and_no_redirect(self):
        self.settings.clear()
        self.settings["CUA_COMPATIBLE_URL"] = (
            "http://127.0.0.1:8800/v1/chat/completions"
        )
        client = self.http.return_value
        response = client.getresponse.return_value
        response.status = 307
        with self.assertRaisesRegex(models.ModelError, "307"):
            self.chat.complete(TEXT, [PNG])
        client.request.assert_called_once()
        self.assertNotIn("Authorization", client.request.call_args.kwargs["headers"])
        response.read.assert_not_called()
        self.https.assert_not_called()

    def test_bad_chat_replies(self):
        choices = [{"message": {"content": "reply"}}]
        for payload in (
            None,
            {"choices": []},
            {"choices": choices},
            {
                "choices": choices,
                "usage": {"prompt_tokens": True, "completion_tokens": 2},
            },
            {
                "choices": choices,
                "usage": {"prompt_tokens": 10, "completion_tokens": -1},
            },
        ):
            self.chat_response(payload)
            with self.assertRaises(models.ModelError):
                self.chat.complete(TEXT, [])
        self.chat_response({}).read.return_value = b"placeholder invalid JSON"
        with self.assertRaises(models.ModelError) as error:
            self.chat.complete(TEXT, [])
        self.assertNotIn("placeholder", str(error.exception))

    def test_bedrock_content_and_usage(self):
        invoke = self.sdk.return_value.converse
        invoke.return_value = {
            "output": {
                "message": {"content": [{"text": "line one"}, {"text": "line two"}]}
            },
            "usage": {"inputTokens": 51, "outputTokens": 4},
        }
        self.assertEqual(
            self.bedrock.complete(TEXT, [JPEG, PNG]),
            models.ModelReply("line one\nline two", 51, 4),
        )
        request = invoke.call_args.kwargs
        self.assertEqual(request["modelId"], "runtime-model")
        self.assertEqual(request["inferenceConfig"]["maxTokens"], 512)
        self.assertEqual(
            request["messages"][0]["content"],
            [
                {"text": TEXT},
                {"image": {"format": "jpeg", "source": {"bytes": JPEG}}},
                {"image": {"format": "png", "source": {"bytes": PNG}}},
            ],
        )
        self.bedrock.complete(TEXT, [])
        self.sdk.assert_called_once()

    def test_bad_bedrock_replies(self):
        invoke = self.sdk.return_value.converse
        for text, tokens in (("", 4), (None, 1), ("answer", 1.5), ("answer", 0)):
            invoke.return_value = {
                "output": {"message": {"content": [{"text": text}]}},
                "usage": {"inputTokens": tokens, "outputTokens": 1},
            }
            with self.assertRaises(models.ModelError):
                self.bedrock.complete(TEXT, [])
        invoke.return_value = {"output": {"message": {"content": [{"text": "answer"}]}}}
        with self.assertRaises(models.ModelError):
            self.bedrock.complete(TEXT, [])

    def test_errors_hide_transport_details(self):
        for adapter, operation in (
            (self.chat, self.https.return_value.request),
            (self.bedrock, self.sdk.return_value.converse),
        ):
            operation.side_effect = RuntimeError("placeholder")
            with self.assertRaises(models.ModelError) as error:
                adapter.complete(TEXT, [])
            self.assertNotIn("placeholder", str(error.exception))


class OptionalDependencyTests(unittest.TestCase):
    def test_client_configuration_without_a_live_sdk(self):
        boto, config = Mock(), Mock()
        modules = {"boto3": boto, "botocore": Mock(), "botocore.config": config}
        with patch.dict(sys.modules, modules):
            client = models._bedrock_client()
        self.assertIs(client, boto.client.return_value)
        boto.client.assert_called_once_with(
            "bedrock-runtime", config=config.Config.return_value
        )
        kwargs = config.Config.call_args.kwargs
        self.assertEqual(kwargs["retries"]["total_max_attempts"], 1)
        self.assertTrue(kwargs["ignore_configured_endpoint_urls"])

    def test_boto3_only_needed_for_a_call(self):
        with patch.dict(sys.modules, {"boto3": None}):
            runtime = models.make_model("bedrock", "runtime-model")
            with self.assertRaisesRegex(models.ModelError, "boto3"):
                runtime.complete(TEXT, [])


if __name__ == "__main__":
    unittest.main()
