"""Unified LLM provider with fallback chain and circuit breaker.

Chain: Groq → OpenAI → (local Ollama if available)
Each provider has an independent circuit breaker that trips after N consecutive
failures, then enters a cooldown before being retried.

All providers use the OpenAI-compatible /chat/completions API format, so the
same httpx call works for Groq, OpenAI, and Ollama.

Usage:
    from src.llm_provider import chat_completion
    text = chat_completion(messages=[{"role": "user", "content": "Hello"}])
"""

import os
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any

import httpx
from loguru import logger
from dotenv import load_dotenv

load_dotenv()

# ── Circuit breaker ────────────────────────────────────────────────

class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class ProviderHealth:
    name: str
    failures: int = 0
    successes: int = 0
    last_failure_ts: float = 0.0
    state: CircuitState = CircuitState.CLOSED
    cooldown_seconds: int = 60
    max_failures: int = 3

    def can_try(self) -> bool:
        """Can we attempt a call to this provider right now?"""
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_ts > self.cooldown_seconds:
                self.state = CircuitState.HALF_OPEN
                logger.info("Circuit breaker HALF_OPEN for provider {} — probing", self.name)
                return True
            return False
        # HALF_OPEN — allow one probe
        return True

    def record_success(self) -> None:
        self.successes += 1
        self.failures = 0
        if self.state != CircuitState.CLOSED:
            logger.info("Circuit breaker CLOSED for provider {} — recovered", self.name)
        self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure_ts = time.time()
        if self.failures >= self.max_failures:
            if self.state != CircuitState.OPEN:
                logger.warning(
                    "Circuit breaker OPEN for provider {} — {} consecutive failures",
                    self.name, self.failures,
                )
            self.state = CircuitState.OPEN


# ── Provider config ────────────────────────────────────────────────

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# Build the chain dynamically
_providers: list[dict[str, Any]] = []

if GROQ_API_KEY:
    _providers.append({
        "name": "groq",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": GROQ_API_KEY,
        "model": GROQ_MODEL,
    })

if OPENAI_API_KEY:
    _providers.append({
        "name": "openai",
        "base_url": "https://api.openai.com/v1",
        "api_key": OPENAI_API_KEY,
        "model": OPENAI_CHAT_MODEL,
    })

# Ollama is optional — only added if base URL is reachable
_ollama_added = False

# Health tracking per provider
_health: dict[str, ProviderHealth] = {
    p["name"]: ProviderHealth(name=p["name"]) for p in _providers
}


def _try_add_ollama() -> None:
    """Lazily try to add Ollama as a last-resort fallback."""
    global _ollama_added
    if _ollama_added:
        return
    _ollama_added = True
    try:
        r = httpx.get(f"{OLLAMA_BASE_URL.rstrip('/v1')}/api/tags", timeout=3)
        if r.status_code == 200:
            _providers.append({
                "name": "ollama",
                "base_url": OLLAMA_BASE_URL,
                "api_key": "ollama",  # ignored but needed for header
                "model": OLLAMA_MODEL,
            })
            _health["ollama"] = ProviderHealth(name="ollama", cooldown_seconds=120)
            logger.info("Ollama detected at {} — added as fallback provider", OLLAMA_BASE_URL)
    except Exception:
        pass  # Ollama not available, skip silently


def _call_provider(
    provider: dict[str, Any],
    messages: list[dict],
    temperature: float,
    max_tokens: int,
    response_format: dict | None,
    timeout: int,
) -> str:
    """Make a single OpenAI-compatible chat completion call."""
    url = f"{provider['base_url']}/chat/completions"
    body: dict[str, Any] = {
        "model": provider["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format:
        body["response_format"] = response_format

    resp = httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {provider['api_key']}",
            "Content-Type": "application/json",
        },
        json=body,
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.0,
    max_tokens: int = 1024,
    response_format: dict | None = None,
    timeout: int = 30,
    retries: int = 2,
) -> str | None:
    """Call LLM with automatic provider fallback and retry.

    Tries each provider in the chain (Groq → OpenAI → Ollama).
    Each provider gets `retries` attempts with exponential backoff.
    If a provider's circuit breaker is OPEN, it is skipped entirely.

    Args:
        messages: OpenAI-format messages list.
        temperature: Sampling temperature.
        max_tokens: Max response tokens.
        response_format: Optional {"type": "json_object"} for JSON mode.
        timeout: Per-request timeout in seconds.
        retries: Retry attempts per provider before failing over.

    Returns:
        Response text, or None if all providers failed.
    """
    _try_add_ollama()

    for provider in _providers:
        name = provider["name"]
        health = _health.get(name)
        if not health or not health.can_try():
            logger.debug("Skipping provider {} — circuit breaker {}", name, health.state.value if health else "?")
            continue

        for attempt in range(1, retries + 2):
            try:
                text = _call_provider(
                    provider, messages, temperature, max_tokens, response_format, timeout,
                )
                health.record_success()
                if name != "groq":  # Log non-default provider usage
                    logger.info("LLM call succeeded via {} (attempt {})", name, attempt)
                return text
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                # Non-retryable: 400, 401, 403, 404 — don't retry, fail over
                if status in (400, 401, 403, 404):
                    logger.warning("Provider {} returned {} — not retryable, failing over", name, status)
                    health.record_failure()
                    break
                # Retryable: 429, 500, 502, 503 — retry with backoff
                if attempt <= retries:
                    delay = 2 ** (attempt - 1)
                    logger.warning(
                        "Provider {} returned {} — retrying in {}s (attempt {}/{})",
                        name, status, delay, attempt, retries,
                    )
                    time.sleep(delay)
                else:
                    logger.error("Provider {} exhausted retries after {}", name, status)
                    health.record_failure()
            except Exception as exc:
                if attempt <= retries:
                    delay = 2 ** (attempt - 1)
                    logger.warning(
                        "Provider {} error: {} — retrying in {}s (attempt {}/{})",
                        name, exc, delay, attempt, retries,
                    )
                    time.sleep(delay)
                else:
                    logger.error("Provider {} exhausted retries: {}", name, exc)
                    health.record_failure()

    logger.error("All LLM providers failed — no response generated")
    return None


def get_provider_status() -> dict:
    """Return health status of all providers (for monitoring/dashboard)."""
    return {
        name: {
            "state": h.state.value,
            "failures": h.failures,
            "successes": h.successes,
        }
        for name, h in _health.items()
    }
