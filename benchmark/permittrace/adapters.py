"""Explicit opt-in for trusted local adapters. No service discovery or uploads."""

from importlib import import_module

from .models import ModelError, ModelReply, _reply


def load_factory(spec: str):
    module, separator, name = spec.partition(":")
    if (
        not separator
        or not name.isidentifier()
        or not all(part.isidentifier() for part in module.split("."))
    ):
        raise ValueError("Expected module:factory")
    factory = getattr(import_module(module), name)
    if not callable(factory):
        raise TypeError("Expected a callable factory")
    return factory


class ScreenshotAgent:
    """Validate the reply at the same boundary as the provider adapters."""

    def __init__(self, agent):
        if not callable(getattr(agent, "complete", None)):
            raise TypeError("An image adapter must implement complete(prompt, images)")
        self.agent = agent

    def complete(self, prompt, images, *, max_tokens=512):
        try:
            result = self.agent.complete(prompt, images)
            if not isinstance(result, ModelReply):
                raise ModelError("Expected a ModelReply")
            return _reply(result.text, result.input_tokens, result.output_tokens)
        except Exception:
            # A provider error can contain account identifiers or private prompts.
            raise ModelError("Custom adapter could not return a scored reply") from None
