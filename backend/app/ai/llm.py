"""Generative-AI wrapper with a real, rule-based fallback.

When ``LLM_API_KEY`` is configured, requests are sent to any
OpenAI-compatible chat-completions endpoint.  Otherwise the module runs in
clearly-labeled DEMO mode and returns structured fallback responses built
from the actual candidate/job data passed in - never invented facts.
"""
from __future__ import annotations

import logging
import ssl
import time
from functools import lru_cache

import certifi
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

# Rate limits (HTTP 429): retry while the total wait stays within this budget.
MAX_RETRIES = 3
MAX_TOTAL_WAIT = 30  # seconds


class LLMUnavailableError(RuntimeError):
    """Raised when no usable answer could be obtained from the LLM."""


def is_enabled() -> bool:
    return settings.llm_enabled


@lru_cache(maxsize=1)
def _ssl_context() -> ssl.SSLContext:
    """Trust the operating system's certificates as well as certifi's.

    Antivirus and company proxies often re-sign HTTPS traffic with a root
    certificate that only the operating system knows.
    """
    context = ssl.create_default_context()
    context.load_verify_locations(certifi.where())
    return context


def _client() -> httpx.Client:
    return httpx.Client(timeout=45, verify=_ssl_context())


def _retry_wait(response: httpx.Response) -> float | None:
    """Seconds the API asks us to wait if this is a rate limit, else None."""
    if response.status_code != 429:
        return None
    try:
        return max(float(response.headers.get("retry-after", "")), 1.0)
    except ValueError:
        return None


def chat(messages: list[dict], tools: list[dict] | None = None, max_tokens: int = 900) -> dict:
    """Send one chat-completions request and return the assistant message.

    The message may contain ``tool_calls`` when ``tools`` are given.  Every
    failure is raised as :class:`LLMUnavailableError`.
    """
    if not settings.llm_api_key:
        raise LLMUnavailableError("No LLM_API_KEY configured.")
    payload: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": max_tokens,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    url = f"{settings.llm_base_url}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    try:
        with _client() as client:
            response = client.post(url, json=payload, headers=headers)
            waited = 0.0
            for _ in range(MAX_RETRIES):
                wait = _retry_wait(response)
                if wait is None or waited + wait > MAX_TOTAL_WAIT:
                    break
                logger.info("LLM rate limit reached, retrying in %.0fs", wait)
                time.sleep(wait)
                waited += wait
                response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]
    except httpx.HTTPStatusError as exc:
        raise LLMUnavailableError(f"LLM API returned HTTP {exc.response.status_code}.") from exc
    except httpx.HTTPError as exc:
        raise LLMUnavailableError(f"LLM API request failed: {type(exc).__name__}: {exc}") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise LLMUnavailableError("LLM API returned an unexpected response.") from exc


def generate(system_prompt: str, user_prompt: str, fallback: str, max_tokens: int = 900) -> dict:
    """Generate text via LLM with graceful fallback.

    Returns ``{"text": str, "mode": "llm" | "demo"}``.  The ``fallback``
    must be a complete, data-grounded response prepared by the caller so
    demo mode is still useful and never fabricated.
    """
    if not is_enabled():
        return {"text": fallback, "mode": "demo"}
    try:
        message = chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
        )
        text = (message.get("content") or "").strip()
        if text:
            return {"text": text, "mode": "llm"}
        logger.warning("LLM returned an empty message; using the rule-based fallback.")
    except LLMUnavailableError as exc:
        logger.warning("LLM unavailable, using the rule-based fallback: %s", exc)
    return {"text": fallback, "mode": "demo"}
