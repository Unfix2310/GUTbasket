"""Acceptance tests for token usage extraction, retry/backoff, rate limiter, and latency telemetry."""

from __future__ import annotations

from part_b.llm.base import LLMError, LLMResult, RetryConfig, retry_with_backoff
from part_b.llm.gemini import extract_gemini_usage
from part_b.llm.groq import extract_groq_usage
from part_b.telemetry import summarize_run


def test_gemini_usage_does_not_double_count_reasoning():
    usage = {
        "prompt_token_count": 320,
        "candidates_token_count": 100,
        "thoughts_token_count": 70,
        "total_token_count": 490,
    }
    parsed = extract_gemini_usage(usage)
    assert parsed["input_tokens"] == 320
    assert parsed["visible_output_tokens"] == 100
    assert parsed["reasoning_tokens"] == 70
    assert parsed["billable_output_tokens"] == 170


def test_groq_usage_does_not_double_count_reasoning():
    usage = {
        "input_tokens": 250,
        "output_tokens": 170,
        "output_tokens_details": {"reasoning_tokens": 70},
    }
    parsed = extract_groq_usage(usage)
    assert parsed["input_tokens"] == 250
    assert parsed["billable_output_tokens"] == 170
    assert parsed["reasoning_tokens"] == 70
    assert parsed["visible_output_tokens"] == 100


def test_retry_backoff_retries_503_with_10_to_60s_schedule():
    sleeps: list[float] = []
    attempts = {"count": 0}

    def flaky_503():
        attempts["count"] += 1
        if attempts["count"] <= 5:
            raise LLMError("503 Service Unavailable", permanent=False, status_code=503)
        return "ok", 120.0

    cfg = RetryConfig(
        max_retries=5,
        initial_delay_seconds=10.0,
        max_delay_seconds=60.0,
        jitter=False,
        retry_status_codes=(429, 503),
    )
    res, api_ms, wait_ms, retries = retry_with_backoff(flaky_503, cfg, sleep_fn=sleeps.append)
    assert res == "ok"
    assert retries == 5
    assert sleeps == [10.0, 20.0, 40.0, 60.0, 60.0]
    assert wait_ms == 190000.0
    assert api_ms == 120.0


def test_temporary_rpm_429_retries_with_retry_after_and_jitter():
    sleeps: list[float] = []
    attempts = {"count": 0}

    class FakeResp:
        headers = {"Retry-After": "25"}

    class FakeRPMError(RuntimeError):
        status_code = 429
        response = FakeResp()

    def flaky_rpm():
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise FakeRPMError("429 RESOURCE_EXHAUSTED: GenerateRequestsPerMinutePerProjectPerModel (RPM)")
        return "ok", 95.0

    cfg = RetryConfig(
        max_retries=5,
        initial_delay_seconds=10.0,
        max_delay_seconds=60.0,
        jitter=True,
        respect_retry_after=True,
        retry_status_codes=(429, 503),
    )
    res, api_ms, wait_ms, retries = retry_with_backoff(
        flaky_rpm,
        cfg,
        sleep_fn=sleeps.append,
        rng_fn=lambda lo, hi: 1.0,
    )
    assert res == "ok"
    assert retries == 1
    assert sleeps == [25.0]
    assert wait_ms == 25000.0
    assert api_ms == 95.0


def test_confirmed_daily_quota_stops_immediately_without_retries():
    per_day_sleeps: list[float] = []

    def per_day_fail():
        raise RuntimeError(
            "429 RESOURCE_EXHAUSTED: GenerateRequestsPerDayPerProjectPerModel-FreeTier (PerDay)"
        )

    cfg = RetryConfig(retry_status_codes=(429, 503))
    try:
        retry_with_backoff(per_day_fail, cfg, sleep_fn=per_day_sleeps.append)
        assert False, "Expected LLMError"
    except LLMError as exc:
        assert exc.permanent is True
        assert exc.status_code == 429
        assert "perday" in str(exc).lower()
        assert per_day_sleeps == []


def test_gemini_adapter_disables_sdk_internal_retries(monkeypatch):
    captured = {}

    class DummyClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    import google.genai as genai

    monkeypatch.setattr(genai, "Client", DummyClient)
    from part_b.llm.gemini import GeminiAdapter

    GeminiAdapter(api_key="dummy-key")
    http_opts = captured["http_options"]
    assert http_opts.retry_options.attempts == 1


def test_rate_limiter_enforces_6s_spacing_and_10_rpm_window():
    fake_now = {"t": 100.0}
    sleeps: list[float] = []

    def clock():
        return fake_now["t"]

    def sleep(secs: float):
        sleeps.append(round(secs, 2))
        fake_now["t"] += secs

    from part_b.llm.gemini import RateLimiter

    limiter = RateLimiter(
        max_requests_per_minute=10,
        min_interval_seconds=6.0,
        clock_fn=clock,
        sleep_fn=sleep,
    )

    assert limiter.wait_if_needed() == 0.0
    wait_ms = limiter.wait_if_needed()
    assert wait_ms == 6000.0
    assert sleeps == [6.0]

    fake_now2 = {"t": 0.0}
    sleeps2: list[float] = []
    limiter2 = RateLimiter(
        max_requests_per_minute=10,
        min_interval_seconds=0.0,
        clock_fn=lambda: fake_now2["t"],
        sleep_fn=lambda s: (sleeps2.append(round(s, 2)), fake_now2.__setitem__("t", fake_now2["t"] + s)),
    )
    for i in range(10):
        fake_now2["t"] = float(i)
        assert limiter2.wait_if_needed() == 0.0
    fake_now2["t"] = 20.0
    assert limiter2.wait_if_needed() == 40000.0
    assert sleeps2 == [40.0]


def test_baseline_records_api_and_wall_latency_and_never_substitutes(monkeypatch):
    import baseline

    class StubAdapter:
        def call(self, system: str, user: str, *, model: str, temperature: float = 0.2) -> LLMResult:
            return LLMResult(
                text="Store beans airtight.",
                input_tokens=450,
                visible_output_tokens=15,
                reasoning_tokens=0,
                billable_output_tokens=15,
                api_latency_ms=310.5,
                wall_latency_ms=6310.5,
                retry_count=1,
                rate_limit_wait_ms=6000.0,
                fallback_used=False,
                provider="gemini",
                model=model,
            )

    monkeypatch.setattr(baseline, "_get_adapter", lambda: StubAdapter())
    rec = baseline.answer("How do I store coffee beans?")
    assert rec["api_latency_ms"] == 310.5
    assert rec["wall_latency_ms"] == 6310.5
    assert rec["rate_limit_wait_ms"] == 6000.0
    assert rec["retry_count"] == 1

    # When api_latency_ms is absent, telemetry must NOT substitute wall latency / latency_s
    summary = summarize_run(
        [{"question": "q", "input_tokens": 100, "output_tokens": 10, "latency_s": 6.5, "wall_latency_ms": 6500.0}],
        label="MissingAPI",
        default_provider="gemini",
        default_model="gemini-3.5-flash-lite",
    )
    assert summary["avg_api_latency_ms"] is None
    assert summary["avg_wall_latency_ms"] == 6500.0
