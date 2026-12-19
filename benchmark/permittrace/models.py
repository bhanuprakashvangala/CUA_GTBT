"""Optional multimodal adapters. Construction and import are offline."""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ModelReply:
    text: str
    input_tokens: int
    output_tokens: int


class ModelError(RuntimeError):
    """A configuration, transport, or response error safe to show to the caller."""


def _reply(text, inputs, outputs) -> ModelReply:
    if not isinstance(text, str) or not text.strip():
        raise ModelError("The model returned no usable text.")
    if (
        type(inputs) is not int
        or inputs <= 0
        or type(outputs) is not int
        or outputs < 0
    ):
        raise ModelError("The model returned invalid token counts.")
    return ModelReply(text, inputs, outputs)


def _image_format(image: bytes) -> str:
    if isinstance(image, bytes):
        if image.startswith(b"\x89PNG\r\n\x1a\n"):
            return "png"
        if image.startswith(b"\xff\xd8\xff"):
            return "jpeg"
    raise ValueError("Each screenshot must be PNG or JPEG bytes.")


def _check(prompt, images, max_tokens):
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("A nonempty prompt is required.")
    if not isinstance(images, (list, tuple)):
        raise ValueError("Pass an ordered list of screenshots.")
    if type(max_tokens) is not int or max_tokens < 1:
        raise ValueError("max_tokens must be a positive integer.")


def _endpoint():
    raw = os.getenv("CUA_COMPATIBLE_URL", "")
    try:
        url = urlsplit(raw)
        host, port = url.hostname, url.port
    except ValueError:
        raise ModelError("Invalid CUA_COMPATIBLE_URL.") from None
    if (
        not host
        or not url.path
        or url.username is not None
        or url.query
        or url.fragment
        or "\\" in raw
        or any(ord(c) <= 32 for c in raw)
    ):
        raise ModelError(
            "Set CUA_COMPATIBLE_URL to the full chat completions endpoint."
        )
    if url.scheme == "https":
        return HTTPSConnection, host, port, url.path
    if url.scheme == "http" and host in {"127.0.0.1", "::1", "localhost"}:
        return HTTPConnection, host, port, url.path
    raise ModelError("Use HTTPS for a remote endpoint.")


def _post(payload):
    # http.client sends a single request. Never follow redirects with credentials.
    connection, host, port, path = _endpoint()
    headers = {"Content-Type": "application/json"}
    token = os.getenv("CUA_COMPATIBLE_API_KEY")
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        conn = connection(host, port, timeout=120)
        try:
            conn.request(
                "POST", path, body=json.dumps(payload).encode(), headers=headers
            )
            response = conn.getresponse()
            if response.status != 200:
                raise ModelError(f"Chat endpoint returned HTTP {response.status}.")
            return json.loads(response.read())
        finally:
            conn.close()
    except ModelError:
        raise
    except Exception:
        # Transport and JSON exceptions can include credentials or request content.
        raise ModelError("Chat request failed or returned invalid JSON.") from None


class Compatible:
    """Multimodal chat completions, including compatible Qwen deployments."""

    def __init__(self, model_id: str):
        self.model_id = model_id

    def complete(
        self, prompt: str, images: list[bytes], *, max_tokens: int = 512
    ) -> ModelReply:
        _check(prompt, images, max_tokens)
        content = [{"type": "text", "text": prompt}]
        for image in images:
            kind = _image_format(image)
            data = base64.b64encode(image).decode("ascii")
            url = f"data:image/{kind};base64,{data}"
            content.append({"type": "image_url", "image_url": {"url": url}})
        response = _post(
            {
                "model": self.model_id,
                "messages": [{"role": "user", "content": content}],
                "temperature": 0,
                "max_tokens": max_tokens,
            }
        )
        try:
            text = response["choices"][0]["message"]["content"]
            usage = response["usage"]
            return _reply(text, usage["prompt_tokens"], usage["completion_tokens"])
        except (KeyError, IndexError, TypeError):
            raise ModelError("Chat response is missing text or token usage.") from None


def _bedrock_client():
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        raise ModelError(
            "Install a current boto3 with Bedrock Converse support."
        ) from None
    config = Config(
        read_timeout=120,
        retries={"total_max_attempts": 1},
        ignore_configured_endpoint_urls=True,
    )
    return boto3.client("bedrock-runtime", config=config)


class Bedrock:
    """Bedrock Converse with native image blocks and the SDK credential chain."""

    def __init__(self, model_id: str):
        self.model_id = model_id
        self._client = None

    def complete(
        self, prompt: str, images: list[bytes], *, max_tokens: int = 512
    ) -> ModelReply:
        _check(prompt, images, max_tokens)
        content = [{"text": prompt}]
        for image in images:
            content.append(
                {"image": {"format": _image_format(image), "source": {"bytes": image}}}
            )
        try:
            if self._client is None:
                self._client = _bedrock_client()
            response = self._client.converse(
                modelId=self.model_id,
                messages=[{"role": "user", "content": content}],
                inferenceConfig={"temperature": 0, "maxTokens": max_tokens},
            )
        except ModelError:
            raise
        except Exception:
            raise ModelError(
                "Bedrock request failed. Check the region, model and permissions."
            ) from None
        try:
            blocks = response["output"]["message"]["content"]
            text = "\n".join(block["text"] for block in blocks if "text" in block)
            usage = response["usage"]
            return _reply(text, usage["inputTokens"], usage["outputTokens"])
        except (KeyError, TypeError):
            raise ModelError(
                "Bedrock response is missing text or token usage."
            ) from None


def make_model(provider: str, model_id: str) -> Compatible | Bedrock:
    """Select a live adapter. Only complete() can contact a provider."""
    if not isinstance(model_id, str) or not model_id.strip():
        raise ValueError("A model identifier is required.")
    if provider == "compatible":
        return Compatible(model_id)
    if provider == "bedrock":
        return Bedrock(model_id)
    raise ValueError("Choose either compatible or bedrock.")
