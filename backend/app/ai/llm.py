"""Generative-AI wrapper with a real, rule-based fallback.

When ``LLM_API_KEY`` is configured, requests are sent to any
OpenAI-compatible chat-completions endpoint.  Otherwise the module runs in
clearly-labeled DEMO mode and returns structured fallback responses built
from the actual candidate/job data passed in - never invented facts.
"""
from __future__ import annotations

import json

import httpx

from app.core.config import settings


class LLMUnavailableError(RuntimeError):
    """Raised internally when the remote LLM call fails."""


def is_enabled() -> bool:
    return settings.llm_enabled


def _call_llm(system_prompt: str, user_prompt: str, max_tokens: int = 900) -> str:
    """Call the configured OpenAI-compatible endpoint.  Raises on failure."""
    if not settings.llm_api_key:
        raise LLMUnavailableError("No LLM_API_KEY configured.")
    url = f"{settings.llm_base_url}/chat/completions"
    payload = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
        "max_tokens": max_tokens,
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    with httpx.Client(timeout=45) as client:
        response = client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def generate(system_prompt: str, user_prompt: str, fallback: str, max_tokens: int = 900) -> dict:
    """Generate text via LLM with graceful fallback.

    Returns ``{"text": str, "mode": "llm" | "demo"}``.  The ``fallback``
    must be a complete, data-grounded response prepared by the caller so
    demo mode is still useful and never fabricated.
    """
    try:
        text = _call_llm(system_prompt, user_prompt, max_tokens)
        if text:
            return {"text": text, "mode": "llm"}
    except Exception:
        pass  # network/auth/rate-limit errors degrade to demo mode
    return {"text": fallback, "mode": "demo"}


def generate_json(system_prompt: str, user_prompt: str, fallback: dict, max_tokens: int = 900) -> dict:
    """Like :func:`generate` but expects a JSON object from the model."""
    try:
        raw = _call_llm(system_prompt, user_prompt, max_tokens)
        # Tolerate code-fence wrappers some models add.
        raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return {"text": parsed, "mode": "llm"}
    except Exception:
        pass
    result = dict(fallback)
    result["mode"] = "demo"
    return {"text": result, "mode": "demo"}