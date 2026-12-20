"""One entry point for all language-model calls: `complete_json`.

Why a router:
- Free tiers have rate limits and outages. Providers are tried in order
  (Groq -> Gemini -> local Ollama -> offline). A provider without a key is
  skipped. The offline provider is rule-based code, so a demo never dies.
- Every call is logged (provider, model, latency, tokens, success) in the
  llm_calls table: this is our observability and our cost record.
- Modes: "live" calls the provider; "record" also saves the answer;
  "replay" answers only from saved answers (same prompt -> same output), so a
  demo or an evaluation can be repeated exactly without network.

All three online providers speak the OpenAI chat-completions format, so one
small HTTP function serves them. We ask for JSON output and validate it; an
answer that is not valid JSON counts as a failure and the next provider is tried.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import LLMCache, LLMCall

log = logging.getLogger(__name__)


@dataclass
class LLMResult:
    data: dict
    provider: str
    model: str
    latency_ms: int
    cached: bool = False


class LLMError(RuntimeError):
    pass


# Offline handlers are registered by purpose ("diagnose", "plan_step").
# Each receives the request context and returns the JSON a model would.
OfflineHandler = Callable[[dict], dict]
_OFFLINE: dict[str, OfflineHandler] = {}


def register_offline(purpose: str):
    def deco(fn: OfflineHandler) -> OfflineHandler:
        _OFFLINE[purpose] = fn
        return fn
    return deco


def _endpoint(provider: str) -> tuple[str, str, str] | None:
    s = get_settings()
    if provider == "groq" and s.groq_api_key:
        return "https://api.groq.com/openai/v1/chat/completions", s.groq_api_key, s.groq_model
    if provider == "gemini" and s.gemini_api_key:
        return ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                s.gemini_api_key, s.gemini_model)
    if provider == "ollama":
        return f"{s.ollama_url.rstrip('/')}/v1/chat/completions", "ollama", s.ollama_model
    return None


def _parse_json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # reasoning models
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise LLMError("no JSON object in answer")
    data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise LLMError("answer is not a JSON object")
    return data


RATE_WAIT_MAX_S = 20.0


def _retry_after(r) -> float | None:
    """Seconds the provider asks us to wait, if short enough to be worth waiting for."""
    try:
        wait = float(r.headers.get("retry-after", ""))
    except ValueError:
        m = re.search(r"try again in ([0-9.]+)s", r.text)
        wait = float(m.group(1)) if m else None
    return None if wait is None or wait > RATE_WAIT_MAX_S else wait + 0.5


def _call_http(provider: str, system: str, user: str) -> tuple[dict, str, int, int]:
    ep = _endpoint(provider)
    if ep is None:
        raise LLMError(f"{provider}: not configured")
    url, key, model = ep
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    timeout = get_settings().llm_timeout_s if provider != "ollama" else max(get_settings().llm_timeout_s, 120)
    r = httpx.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
    for _ in range(3):  # free-tier per-minute limit: wait (at most RATE_WAIT_MAX_S) instead of failing over
        wait = _retry_after(r) if r.status_code == 429 else None
        if wait is None:
            break
        log.info("%s rate limited; waiting %.1f s", provider, wait)
        time.sleep(wait)
        r = httpx.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
    if r.status_code >= 400:
        raise LLMError(f"{provider}: HTTP {r.status_code}: {r.text[:200]}")
    j = r.json()
    usage = j.get("usage") or {}
    data = _parse_json(j["choices"][0]["message"]["content"] or "")
    return data, model, int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)


def prompt_hash(purpose: str, system: str, user: str) -> str:
    return hashlib.sha256(f"{purpose}\n{system}\n{user}".encode()).hexdigest()


def complete_json(db: Session, purpose: str, system: str, user: str, context: dict,
                  providers: list[str] | None = None) -> LLMResult:
    """Return a JSON answer from the first provider that gives a valid one.

    `context` is the structured request; only the offline provider uses it.
    """
    s = get_settings()
    providers = providers or [p.strip() for p in s.llm_providers.split(",") if p.strip()]
    if "offline" not in providers:
        providers.append("offline")
    ph = prompt_hash(purpose, system, user)

    if s.llm_mode == "replay":
        hit = db.get(LLMCache, ph)
        if hit is not None:
            db.add(LLMCall(purpose=purpose, provider=hit.provider, model=hit.model, prompt_hash=ph,
                           ok=True, cached=True))
            return LLMResult(hit.response, hit.provider, hit.model, 0, cached=True)
        providers = ["offline"]  # never touch the network in replay mode

    errors = []
    for p in providers:
        t0 = time.perf_counter()
        try:
            if p == "offline":
                if purpose not in _OFFLINE:
                    raise LLMError(f"no offline handler for {purpose}")
                data, model, tin, tout = _OFFLINE[purpose](context), "rule-based-v1", 0, 0
            else:
                data, model, tin, tout = _call_http(p, system, user)
            ms = int((time.perf_counter() - t0) * 1000)
            db.add(LLMCall(purpose=purpose, provider=p, model=model, prompt_hash=ph,
                           input_tokens=tin, output_tokens=tout, latency_ms=ms, ok=True))
            if s.llm_mode == "record" and p != "offline":
                db.merge(LLMCache(prompt_hash=ph, provider=p, model=model, response=data))
            return LLMResult(data, p, model, ms)
        except (LLMError, httpx.HTTPError, json.JSONDecodeError, KeyError, ValueError) as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            skipped = isinstance(exc, LLMError) and "not configured" in str(exc)
            if not skipped:
                log.warning("LLM %s failed for %s: %s", p, purpose, exc)
                db.add(LLMCall(purpose=purpose, provider=p, model="", prompt_hash=ph, latency_ms=ms,
                               ok=False, error=str(exc)[:500]))
            errors.append(f"{p}: {exc}")
    raise LLMError("all providers failed: " + " | ".join(errors))
