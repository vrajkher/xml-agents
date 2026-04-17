"""LLM provider abstraction.

A thin wrapper so the rest of the agent doesn't need to know which vendor is
configured.  Each provider is loaded lazily — we never import a vendor's SDK
unless it's selected, keeping cold-start fast.
"""

from __future__ import annotations

import logging
from typing import Protocol

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .config import HermesConfig

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Raised when the provider returns an error we can't recover from."""


class LLMProvider(Protocol):
    def chat(self, system: str, user: str, tools: list[dict] | None = None) -> str: ...


def build_provider(cfg: HermesConfig) -> LLMProvider:
    if not cfg.llm_api_key:
        raise LLMError(
            f"No API key configured for provider '{cfg.llm_provider}'. "
            "Run the configuration wizard to set one."
        )
    provider = cfg.llm_provider
    if provider == "anthropic":
        return _Anthropic(cfg)
    if provider == "openai":
        return _OpenAI(cfg)
    if provider == "gemini":
        return _Gemini(cfg)
    raise LLMError(f"Unknown LLM provider: {provider}")


_RETRY = dict(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)


class _Anthropic:
    def __init__(self, cfg: HermesConfig) -> None:
        import anthropic

        self._client = anthropic.Anthropic(api_key=cfg.llm_api_key)
        self._model = cfg.resolved_model

    @retry(**_RETRY)
    def chat(self, system: str, user: str, tools: list[dict] | None = None) -> str:
        resp = self._client.messages.create(
            model=self._model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
            tools=tools or [],
        )
        parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
        return "".join(parts)


class _OpenAI:
    def __init__(self, cfg: HermesConfig) -> None:
        import openai

        self._client = openai.OpenAI(api_key=cfg.llm_api_key)
        self._model = cfg.resolved_model

    @retry(**_RETRY)
    def chat(self, system: str, user: str, tools: list[dict] | None = None) -> str:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return resp.choices[0].message.content or ""


class _Gemini:
    def __init__(self, cfg: HermesConfig) -> None:
        import google.generativeai as genai

        genai.configure(api_key=cfg.llm_api_key)
        self._model = genai.GenerativeModel(cfg.resolved_model)

    @retry(**_RETRY)
    def chat(self, system: str, user: str, tools: list[dict] | None = None) -> str:
        resp = self._model.generate_content([system, user])
        return resp.text or ""
