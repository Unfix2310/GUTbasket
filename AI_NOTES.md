# AI Notes

Documenting genuine cases where the AI got something wrong or sub-optimal, and one deliberate decision made against the AI's suggestion, backed by the session logs in `ai-logs/`.

## Observed AI Studio Rate Limits (Project GutB)
- `2026-12-03 14:58 IST` (`aistudio.google.com/rate-limit`): `Gemini 3.5 Flash Lite` — `RPD: 8/500`, `RPM: 15`, `TPM: 250,000`
- `2026-12-03 15:58 IST`: `Gemini 4 Hydrogen` (`RPD: 22/20`, `RPM: 5/5` exhausted), `Gemini 3.8 Flash` (`RPD: 12/20`, `RPM: 2/5`), `Gemini 3.6 Flash` (`RPD: 2/20`, `RPM: 1/5`), `Gemini 3.5 Flash Lite` (`RPD: 38/500`, `RPM: 10/15`, `TPM: 12.04K/250K`)
- `2026-12-03 16:12 IST`: `Gemini 3.5 Flash Lite` — `RPD: 56/500`, `RPM: 10/15`, `TPM: 12.04K/250K`

---

## 3 Places Where the AI Got Something Wrong or Sub-optimal

### 1. Hidden `google-genai` SDK retries silently multiplying requests (`5 × 6 = 30` attempts)
- **What went wrong:** When implementing `GeminiAdapter` in `part_b/llm/gemini.py`, the AI initialized `genai.Client(api_key=self.api_key)` without disabling the SDK's built-in `HttpRetryOptions`, while wrapping it in a custom 5-retry `retry_with_backoff`.
- **How it was caught:** When a `503` smoke test (`task-140`) failed after nearly 4 minutes, inspecting the traceback and `google.genai._api_client` revealed `_RETRY_ATTEMPTS = 5` and `_RETRY_HTTP_STATUS_CODES = (408, 429, 500, 502, 503, 504)` running `tenacity` retries *inside* every attempt of our outer retry loop—meaning `429`s would also be retried inside the SDK despite our quota-protection logic.
- **How it was fixed:** Passed `http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1))` to `genai.Client` in `part_b/llm/gemini.py` and added the offline regression test `test_gemini_adapter_disables_sdk_internal_retries` in `tests/test_usage.py`.

### 2. Substituting wall-clock latency for missing API latency in telemetry
- **What went wrong:** Initially `baseline.py` only recorded `latency_s` (which included the `6.0s` `RateLimiter` spacing wait), and `part_b/telemetry.py` silently fell back to `latency_s * 1000` whenever `api_latency_ms` was absent—causing pacing wait time to be reported as pure API latency.
- **How it was caught:** Caught during the Step 2 manual code audit comparing `baseline.py`, `part_b/optimized.py`, and `part_b/telemetry.py`.
- **How it was fixed:** Preserved `baseline.py`'s `call_llm` 3-tuple signature while capturing `_LAST_RESULT` metadata (`api_latency_ms`, `wall_latency_ms`, `rate_limit_wait_ms`, `retry_count`) in `baseline.py`, and replaced the fallback in `part_b/telemetry.py` (`_mean_present`) so missing `api_latency_ms` returns `None` (`N/A`) instead of substituting wall-clock time (`test_baseline_records_api_and_wall_latency_and_never_substitutes`).

### 3. Apostrophe contraction breaking regex gates & BM25 stopword leakage
- **What went wrong:** In `part_b/gates.py`, `normalize_text` replaced apostrophes with spaces (`"hasn't"` → `"hasn t"`), and in `part_b/retrieval.py`, `BM25Retriever._tokenize` indexed all English stopwords (`"is"`, `"the"`, `"of"`).
- **How it was caught:** Running offline `pytest` and calibrating on `eval/dev_questions.txt` caused `detect_order_status("My order hasn't arrived.")` to return `False`, while off-topic `"Who is the prime minister of India?"` scored `1.605` (and `"who won the IPL?"` scored `1.292`), bypassing `min_retrieval_score: 0.65`.
- **How it was fixed:** Stripped apostrophes without inserting spaces in `normalize_text` (matching `hasnt`/`has not`) and added `_STOPWORDS` filtering in `part_b/retrieval.py`, dropping off-topic BM25 scores to `0.0`.

*(Additional engineering notes: (a) In Part B, `.jsonl` checkpoints originally keyed only by question text, which could reuse stale answers across model, KB, or eval-set edits; fixed by Antigravity via `part_b/checkpoint.py` SHA-256 fingerprinting. (b) In Part C, `part_c/db.py` initially created only the partial open-ticket index `idx_tickets_open_phone` (`WHERE status = 'open'`), leaving the all-status `tickets` query inside `part_c/search.py`'s `lookup_customer` unindexed (`SCAN tickets + USE TEMP B-TREE FOR ORDER BY`); caught during developer-directed review of Part C scaling behavior (review critique recorded in [ai-logs/part-c-development.md](ai-logs/part-c-development.md) and [ai-logs/antigravity-session-part-c.jsonl](ai-logs/antigravity-session-part-c.jsonl); no separate raw review transcript is archived). Antigravity added `idx_tickets_phone_created ON tickets(customer_phone, created_at DESC, ticket_id DESC)` and verified the fix via `EXPLAIN QUERY PLAN` assertions in `tests/test_part_c.py` and end-to-end `part_c/benchmark.py` runs.)*

---

## 1 Decision Made Against the AI's Suggestion

### Overriding Gemini Deep Research's `gemini-4-hydrogen` baseline recommendation in favor of `gemini-3.5-flash-lite` parity
- **Source of AI recommendation:** **Gemini Deep Research** report ([ai-logs/research/part-b-architecture.md](ai-logs/research/part-b-architecture.md), also quoted in [ai-logs/part-b-development.md](ai-logs/part-b-development.md) / [ai-logs/antigravity-session.jsonl](ai-logs/antigravity-session.jsonl)), which recommended `gemini-4-hydrogen` (`$1.50/M` in, `$7.50/M` out) for `baseline_model` and `optimized_heavy_model` vs. `gemini-3.5-flash-lite` (`$0.30/M` in, `$2.50/M` out) for `optimized_light_model` (while advising to verify live AI Studio quotas rather than assume them).
- **What Antigravity initially implemented & observed:** Antigravity first wired `gemini-4-hydrogen` in `config/models.yaml`, then switched `baseline_model` to `gemini-3.8-flash` on developer direction; single-request smoke tests returned `503 UNAVAILABLE` on both `gemini-3.8-flash` and `gemini-3.6-flash`, while `gemini-3.5-flash-lite` succeeded (`9` input / `2` output tokens).
- **Developer decision & why:** After inspecting live Project GutB quotas on `aistudio.google.com/rate-limit` (`2026-12-03 14:58 IST` & `15:58 IST`: `gemini-4-hydrogen` `22/20 RPD` exhausted / `5/5 RPM`; `gemini-3.8-flash` `12/20 RPD`; `gemini-3.6-flash` `2/20 RPD`; `gemini-3.5-flash-lite` `500 RPD`, `15 RPM`, `250K TPM`), the developer rejected Antigravity's remaining cross-model alternatives and instructed banning `gemini-4-hydrogen` and locking **both** Baseline and Optimized pipelines (light and heavy tiers) to `gemini-3.5-flash-lite` (`temperature: 0.2`, `10` RPM cap) for same-model experimental parity ([ai-logs/part-b-development.md](ai-logs/part-b-development.md)).
- **Implementation & verification:** Antigravity applied the parity configuration in `config/models.yaml`, `AGENTS.md`, `baseline.py`, and `part_b/optimized.py`, verified offline with `pytest`, and executed all Part B comparisons (`results_baseline.json`, `results/optimized.json`, `results/optimized_v2.json`, `results/ablation_retrieval_only.json`) using `gemini-3.5-flash-lite` across all configurations.
