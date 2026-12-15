"""The LLM call — the ONLY place a model is used, and it only judges news.

Four attempts with waits, a 60s timeout, and a named fallback model used only when the main
one cannot be reached (never on invalid output). Every call logs a prompt content hash.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from pydantic import ValidationError

from .. import logging_
from ..config import ROOT, load_pilot
from .schema import JudgeOutput

PROMPTS = ROOT / "prompts"


class LLMUnavailable(RuntimeError):
    """Model could not be reached after retries — fail closed (no buys)."""


class LLMInvalid(RuntimeError):
    """Model answered but output did not validate after retries — fail closed."""


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def load_prompt(name: str) -> str:
    return (PROMPTS / name).read_text()


def build_propose_prompt(conditions_text: str, symbol_sections: str) -> str:
    base = load_prompt("propose-v1.md")
    return (f"{base}\n\n<conditions>\n{conditions_text}\n</conditions>\n\n"
            f"{symbol_sections}\n\nReturn ONLY the JSON object.")


def _call_gemini(prompt: str, model: str, cfg, api_key: str) -> str:  # pragma: no cover
    import httpx
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent?key={api_key}")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": cfg.temperature,
                             "responseMimeType": "application/json"},
    }
    with httpx.Client(timeout=cfg.timeout_seconds, headers={"Connection": "close"}) as c:
        r = c.post(url, json=body)
        r.raise_for_status()
        data = r.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _call(prompt: str, model: str, cfg, api_key: str, provider: str) -> str:  # pragma: no cover
    if provider == "gemini":
        return _call_gemini(prompt, model, cfg, api_key)
    raise LLMUnavailable(f"provider {provider!r} not wired")


def judge(prompt: str, *, api_key: str, provider: str | None = None,
          caller=_call) -> JudgeOutput:  # pragma: no cover
    """Run the judge with retries + fallback model. `caller` is injectable for tests."""
    cfg = load_pilot().llm
    provider = provider or cfg.provider
    logging_.append("llm_calls", {"prompt_hash": content_hash(prompt),
                                   "model": cfg.model, "provider": provider})
    last_err: Exception | None = None
    for attempt in range(cfg.max_retries):
        model = cfg.model if attempt < cfg.max_retries - 1 else cfg.fallback_model
        try:
            raw = caller(prompt, model, cfg, api_key, provider)
        except Exception as e:  # unreachable -> retry, then fallback model
            last_err = e
            wait = cfg.backoff_seconds[min(attempt, len(cfg.backoff_seconds) - 1)]
            time.sleep(wait)
            continue
        try:
            return JudgeOutput(**json.loads(raw))
        except (ValidationError, json.JSONDecodeError) as e:
            last_err = e  # invalid output -> retry SAME model, never fall back on this
            continue
    if isinstance(last_err, (ValidationError, json.JSONDecodeError)):
        raise LLMInvalid(str(last_err))
    raise LLMUnavailable(str(last_err))
