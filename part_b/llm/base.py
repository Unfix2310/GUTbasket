"""Base LLM data structures, error classification, and retry/rate-limit policy."""

from __future__ import annotations

from dataclasses import dataclass
import random
import re
import time
from typing import Callable, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class LLMResult:
    """Normalized provider response with separated latency and token accounting."""

    text: str
    input_tokens: int
    visible_output_tokens: int
    reasoning_tokens: int
    billable_output_tokens: int
    api_latency_ms: float
    wall_latency_ms: float
    retry_count: int
    rate_limit_wait_ms: float
    fallback_used: bool
    provider: str
    model: str

    @property
    def latency_s(self) -> float:
        return round(self.wall_latency_ms / 1000.0, 2)


@dataclass(frozen=True)
class RetryConfig:
    """Retry and backoff settings loaded from config/models.yaml.

    Retries temporary RPM/TPM 429 and 503 errors (5 attempts: 10, 20, 40, 60, 60s
    with jitter, respecting Retry-After), while stopping immediately on confirmed
    daily quota exhaustion (PerDay / RPD / TPD).
    """

    max_retries: int = 5
    initial_delay_seconds: float = 10.0
    max_delay_seconds: float = 60.0
    exponential_backoff: bool = True
    jitter: bool = True
    respect_retry_after: bool = True
    retry_status_codes: tuple[int, ...] = (429, 503)

    @classmethod
    def from_dict(cls, data: dict | None) -> "RetryConfig":
        if not data:
            return cls()
        codes = data.get("retry_status_codes", [429, 503])
        return cls(
            max_retries=int(data.get("max_retries", 5)),
            initial_delay_seconds=float(data.get("initial_delay_seconds", 10.0)),
            max_delay_seconds=float(data.get("max_delay_seconds", 60.0)),
            exponential_backoff=bool(data.get("exponential_backoff", True)),
            jitter=bool(data.get("jitter", True)),
            respect_retry_after=bool(data.get("respect_retry_after", True)),
            retry_status_codes=tuple(int(c) for c in codes),
        )


class LLMError(RuntimeError):
    """Error raised by an LLM adapter, tagged as permanent or retryable."""

    def __init__(
        self,
        message: str,
        *,
        permanent: bool = False,
        status_code: int | None = None,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.permanent = permanent
        self.status_code = status_code
        self.retry_after_seconds = retry_after_seconds


def parse_retry_after(exc: Exception) -> float | None:
    """Best-effort extraction of Retry-After seconds from HTTP headers or error text."""
    response = getattr(exc, "response", None)
    if response is not None:
        headers = getattr(response, "headers", None)
        if headers and "retry-after" in {k.lower() for k in headers}:
            for k, v in headers.items():
                if k.lower() == "retry-after":
                    try:
                        return max(0.0, float(v))
                    except (TypeError, ValueError):
                        pass

    msg = str(exc)
    match = re.search(r"retry(?:\s+in|\s+after)[:\s]+(\d+(?:\.\d+)?)\s*s", msg, re.IGNORECASE)
    if match:
        return max(0.0, float(match.group(1)))
    return None


def _extract_status_code(exc: Exception) -> int | None:
    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(status_code, int):
        return status_code
    msg = str(exc)
    for code in (400, 401, 403, 404, 429, 500, 502, 503, 504):
        if re.search(rf"\b{code}\b", msg):
            return code
    return None


def _is_daily_quota_error(msg: str) -> bool:
    lower = msg.lower()
    return any(
        tok in lower
        for tok in (
            "perday",
            "per_day",
            "per day",
            "requestsperday",
            "daily quota",
            "rpd",
            "tpd",
        )
    )


def classify_error(
    exc: Exception,
    retry_status_codes: tuple[int, ...] = (429, 503),
) -> tuple[bool, int | None, str]:
    """Classify an error as permanent (do not retry) or retryable.

    - Confirmed daily quota exhaustion (PerDay / RPD / TPD) -> permanent=True (stop immediately).
    - Temporary RPM/TPM 429 -> retryable when 429 is in `retry_status_codes`.
    - 503 UNAVAILABLE -> retryable when 503 is in `retry_status_codes`.
    """
    msg = str(exc)
    lower = msg.lower()
    status_code = _extract_status_code(exc)

    if _is_daily_quota_error(msg):
        return (
            True,
            status_code or 429,
            f"Daily quota (PerDay) exhausted ({msg}). Stopping immediately without retrying — "
            "check https://aistudio.google.com/rate-limit or switch model in config/models.yaml.",
        )

    if status_code == 429 or "resource_exhausted" in lower or "rate limit" in lower:
        if 429 not in retry_status_codes:
            return (
                True,
                429,
                f"Rate limit (429) hit ({msg}). Stopping immediately because 429 retries are disabled.",
            )
        return False, 429, msg

    if isinstance(exc, LLMError) and exc.permanent:
        return True, exc.status_code, msg

    if status_code in (400, 401, 403, 404) or any(
        tok in lower for tok in ("api key", "unauthorized", "permission denied", "invalid model", "not found")
    ):
        return True, status_code, msg

    if status_code in retry_status_codes or (503 in retry_status_codes and "unavailable" in lower):
        return False, status_code or 503, msg

    return True, status_code, msg


def retry_with_backoff(
    fn: Callable[[], tuple[T, float]],
    retry_config: RetryConfig,
    sleep_fn: Callable[[float], None] = time.sleep,
    rng_fn: Callable[[float, float], float] = random.uniform,
) -> tuple[T, float, float, int]:
    """Execute `fn()` -> `(result, api_latency_ms)` with bounded exponential backoff.

    Returns: `(result, total_api_latency_ms, total_wait_ms, retry_count)`.
    """
    total_api_ms = 0.0
    total_wait_ms = 0.0
    attempt = 0

    while True:
        try:
            result, api_ms = fn()
            total_api_ms += api_ms
            return result, total_api_ms, total_wait_ms, attempt
        except Exception as exc:
            permanent, status_code, clear_msg = classify_error(exc, retry_config.retry_status_codes)
            if permanent or attempt >= retry_config.max_retries:
                raise LLMError(
                    clear_msg,
                    permanent=permanent,
                    status_code=status_code,
                    retry_after_seconds=parse_retry_after(exc),
                ) from exc

            delay = retry_config.initial_delay_seconds
            if retry_config.exponential_backoff:
                delay = min(retry_config.max_delay_seconds, delay * (2 ** attempt))

            retry_after = exc.retry_after_seconds if isinstance(exc, LLMError) else parse_retry_after(exc)
            if retry_config.respect_retry_after and retry_after is not None:
                delay = max(delay, min(retry_config.max_delay_seconds, retry_after))

            if retry_config.jitter:
                delay = min(retry_config.max_delay_seconds, delay * rng_fn(0.85, 1.15))

            sleep_fn(delay)
            total_wait_ms += delay * 1000.0
            attempt += 1
