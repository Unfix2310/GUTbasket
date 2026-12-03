"""Optional Groq adapter (P1) using the official groq SDK."""

from __future__ import annotations

import os
import time
from typing import Any

from dotenv import load_dotenv

from .base import LLMError, LLMResult, RetryConfig, retry_with_backoff


def _read_field(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def extract_groq_usage(usage: Any) -> dict[str, int]:
    """Extract token counts without double-counting nested reasoning tokens.

    Both Groq Chat Completions (`completion_tokens` + `completion_tokens_details.reasoning_tokens`)
    and Responses API (`output_tokens` + `output_tokens_details.reasoning_tokens`) already include
    reasoning tokens inside the total output token count.
    """
    if usage is None:
        return {
            "input_tokens": 0,
            "visible_output_tokens": 0,
            "reasoning_tokens": 0,
            "billable_output_tokens": 0,
        }

    input_tokens = int(_read_field(usage, "prompt_tokens") or _read_field(usage, "input_tokens") or 0)
    billable_output = int(
        _read_field(usage, "completion_tokens") or _read_field(usage, "output_tokens") or 0
    )

    details = _read_field(usage, "completion_tokens_details") or _read_field(usage, "output_tokens_details")
    reasoning_tokens = int(_read_field(details, "reasoning_tokens") or 0)
    visible_output = max(0, billable_output - reasoning_tokens)

    return {
        "input_tokens": input_tokens,
        "visible_output_tokens": visible_output,
        "reasoning_tokens": reasoning_tokens,
        "billable_output_tokens": billable_output,
    }


class GroqAdapter:
    """Thin Groq client wrapper matching the GeminiAdapter LLMResult contract."""

    provider_name = "groq"

    def __init__(
        self,
        api_key: str | None = None,
        retry_config: RetryConfig | None = None,
    ) -> None:
        load_dotenv()
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise LLMError(
                "GROQ_API_KEY is not set. Add it to .env to enable Groq calls.",
                permanent=True,
                status_code=401,
            )
        self.retry_config = retry_config or RetryConfig()

        from groq import Groq

        self._client = Groq(api_key=self.api_key)

    def call(
        self,
        system: str,
        user: str,
        *,
        model: str,
        temperature: float = 0.2,
    ) -> LLMResult:
        wall_start = time.perf_counter()

        def _single_attempt() -> tuple[Any, float]:
            api_start = time.perf_counter()
            response = self._client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
            )
            api_ms = (time.perf_counter() - api_start) * 1000.0
            return response, api_ms

        response, api_ms, wait_ms, retry_count = retry_with_backoff(_single_attempt, self.retry_config)
        wall_ms = (time.perf_counter() - wall_start) * 1000.0

        usage = extract_groq_usage(getattr(response, "usage", None))
        text = ""
        choices = getattr(response, "choices", None) or []
        if choices:
            text = (getattr(choices[0].message, "content", None) or "").strip()

        return LLMResult(
            text=text,
            input_tokens=usage["input_tokens"],
            visible_output_tokens=usage["visible_output_tokens"],
            reasoning_tokens=usage["reasoning_tokens"],
            billable_output_tokens=usage["billable_output_tokens"],
            api_latency_ms=round(api_ms, 2),
            wall_latency_ms=round(wall_ms, 2),
            retry_count=retry_count,
            rate_limit_wait_ms=round(wait_ms, 2),
            fallback_used=False,
            provider=self.provider_name,
            model=model,
        )
