"""The single place that talks to an LLM provider.

Swapping providers (Mistral, a local OpenAI-compatible server, ...) means adding
an implementation of ``extract_structured`` here; steps record ``PROVIDER``.
"""

from __future__ import annotations

import os
from typing import Any

import anthropic
from django.conf import settings

# From config.toml [llm]; config.SUPPORTED_PROVIDERS lists what this module implements.
PROVIDER = settings.LLM_PROVIDER
API_KEY_ENV = "ANTHROPIC_API_KEY"  # the key itself lives only in .env

# USD per million input / output tokens at list price; prefix-matched against
# the model name. Used for estimates and budget caps, not for billing.
PRICES_USD_PER_MTOK = {
    "claude-haiku-4-5": (1.0, 5.0),
    "claude-sonnet-4-5": (3.0, 15.0),
}

_client: anthropic.Anthropic | None = None


class CallFailed(RuntimeError):
    """A billed call that produced no usable output; ``usage`` is what it cost."""

    def __init__(self, message: str, usage: dict[str, Any]) -> None:
        super().__init__(message)
        self.usage = usage


def require_api_key() -> None:
    """Refuse to start a model step without an API key."""
    if not os.environ.get(API_KEY_ENV):
        raise ValueError(f"{API_KEY_ENV} is not set; it belongs in .env.")


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=4)  # reads ANTHROPIC_API_KEY
    return _client


def extract_structured(
    *,
    system: str,
    user: str,
    schema: dict[str, Any],
    tool_name: str,
    tool_description: str,
    model: str,
    max_tokens: int = 8192,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(output, usage)``; the output is forced to match ``schema``."""
    message = _get_client().messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        tools=[
            {"name": tool_name, "description": tool_description, "input_schema": schema}
        ],
        tool_choice={"type": "tool", "name": tool_name},
    )
    usage = {
        "model": message.model,
        "input_tokens": message.usage.input_tokens,
        "output_tokens": message.usage.output_tokens,
    }
    if message.stop_reason == "max_tokens":
        raise CallFailed(
            "Model output reached max_tokens; the result would be incomplete.", usage
        )
    for block in message.content:
        if block.type == "tool_use":
            return dict(block.input), usage
    raise CallFailed("Model returned no structured output.", usage)


def estimate_usd(usage: dict[str, Any], model: str) -> float | None:
    """Estimated cost of one call from its recorded usage; None if unpriced."""
    name = usage.get("model") or model
    for prefix, (price_in, price_out) in PRICES_USD_PER_MTOK.items():
        if name.startswith(prefix):
            return (
                usage.get("input_tokens", 0) * price_in
                + usage.get("output_tokens", 0) * price_out
            ) / 1_000_000
    return None


def require_priced(model: str) -> None:
    """Refuse models without a list price: spending caps could not work for them."""
    if estimate_usd({}, model) is None:
        raise ValueError(f"No list price known for model {model!r}.")
