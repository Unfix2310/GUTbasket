"""Gemini adapter using the official google-genai SDK."""

from __future__ import annotations

from collections import deque
import os
import time
from typing import Any, Callable

from dotenv import load_dotenv

from .base import LLMError, LLMResult, RetryConfig, retry_with_backoff


def extract_gemini_usage(usage_metadata: Any) -> dict[str, int]:
    """Extract input, visible output, reasoning, and billable output tokens.

    In Gemini usage_metadata, `candidates_token_count` covers candidate output and
    `thoughts_token_count` covers thinking tokens. `total_token_count` already
    includes prompt + candidates + thoughts, so we never add thoughts onto total.
    """
    if usage_metadata is None:
        return {
            "input_tokens": 0,
            "visible_output_tokens": 0,
            "reasoning_tokens": 0,
            "billable_output_tokens": 0,
        }

    def _get(field: str) -> int:
        val = usage_metadata.get(field) if isinstance(usage_metadata, dict) else getattr(usage_metadata, field, 0)
        return int(val or 0)

    input_tokens = _get("prompt_token_count")
    visible_output = _get("candidates_token_count")
    reasoning_tokens = _get("thoughts_token_count")
    billable_output = visible_output + reasoning_tokens

    return {
        "input_tokens": input_tokens,
        "visible_output_tokens": visible_output,
        "reasoning_tokens": reasoning_tokens,
        "billable_output_tokens": billable_output,
    }


class RateLimiter:
    """Enforces both minimum spacing and a 60s sliding-window RPM ceiling."""

    def __init__(
        self,
        *,
        max_requests_per_minute: int = 10,
        min_interval_seconds: float = 6.0,
        clock_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_requests_per_minute = max(0, int(max_requests_per_minute))
        self.min_interval_seconds = max(0.0, float(min_interval_seconds))
        self._clock = clock_fn
        self._sleep = sleep_fn
        self._timestamps: deque[float] = deque()

    def wait_if_needed(self) -> float:
        """Block if needed to respect RPM and min spacing; returns wait in ms."""
        total_wait_s = 0.0

        if self._timestamps and self.min_interval_seconds > 0:
            elapsed = self._clock() - self._timestamps[-1]
            if elapsed < self.min_interval_seconds:
                gap = self.min_interval_seconds - elapsed
                self._sleep(gap)
                total_wait_s += gap

        if self.max_requests_per_minute > 0:
            now = self._clock()
            while self._timestamps and (now - self._timestamps[0]) >= 60.0:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.max_requests_per_minute:
                window_wait = 60.0 - (now - self._timestamps[0])
                if window_wait > 0:
                    self._sleep(window_wait)
                    total_wait_s += window_wait
                now = self._clock()
                while self._timestamps and (now - self._timestamps[0]) >= 60.0:
                    self._timestamps.popleft()

        self._timestamps.append(self._clock())
        return round(total_wait_s * 1000.0, 2)


class GeminiAdapter:
    """Thin Gemini client wrapper with exact token accounting and retry telemetry."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        retry_config: RetryConfig | None = None,
        proactive_pacing_seconds: float = 6.0,
        max_requests_per_minute: int = 10,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        load_dotenv()
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise LLMError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.",
                permanent=True,
                status_code=401,
            )
        self.retry_config = retry_config or RetryConfig()
        self._rate_limiter = rate_limiter or RateLimiter(
            max_requests_per_minute=max_requests_per_minute,
            min_interval_seconds=proactive_pacing_seconds,
        )

        from google import genai
        from google.genai import types

        # Disable SDK-level tenacity retries (which default to 5 attempts including 429)
        # so only our explicit 503-only retry_with_backoff controls retries and quota.
        self._client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )

    def call(
        self,
        system: str,
        user: str,
        *,
        model: str,
        temperature: float = 0.2,
    ) -> LLMResult:
        from google.genai import types

        wall_start = time.perf_counter()
        pacing_wait_ms = self._rate_limiter.wait_if_needed()

        def _single_attempt() -> tuple[Any, float]:
            api_start = time.perf_counter()
            response = self._client.models.generate_content(
                model=model,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=temperature,
                ),
            )
            api_ms = (time.perf_counter() - api_start) * 1000.0
            return response, api_ms

        response, api_ms, retry_wait_ms, retry_count = retry_with_backoff(
            _single_attempt,
            self.retry_config,
        )
        wall_ms = (time.perf_counter() - wall_start) * 1000.0

        usage = extract_gemini_usage(getattr(response, "usage_metadata", None))
        text = (getattr(response, "text", None) or "").strip()

        return LLMResult(
            text=text,
            input_tokens=usage["input_tokens"],
            visible_output_tokens=usage["visible_output_tokens"],
            reasoning_tokens=usage["reasoning_tokens"],
            billable_output_tokens=usage["billable_output_tokens"],
            api_latency_ms=round(api_ms, 2),
            wall_latency_ms=round(wall_ms, 2),
            retry_count=retry_count,
            rate_limit_wait_ms=round(pacing_wait_ms + retry_wait_ms, 2),
            fallback_used=False,
            provider=self.provider_name,
            model=model,
        )
