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

*(Additional engineering notes: (a) In Part B, `.jsonl` checkpoints originally keyed only by question text, which could reuse stale answers across model, KB, or eval-set edits; fixed via `part_b/checkpoint.py` SHA-256 fingerprinting. (b) In Part C, `part_c/db.py` initially created only the partial open-ticket index `idx_tickets_open_phone` (`WHERE status = 'open'`), leaving the all-status `tickets` query inside `part_c/search.py`'s `lookup_customer` unindexed (`SCAN tickets + USE TEMP B-TREE FOR ORDER BY`); caught by the external **Claude review** via end-to-end scaling tests and fixed by adding `idx_tickets_phone_created ON tickets(customer_phone, created_at DESC, ticket_id DESC)`, verified in `tests/test_part_c.py` via `EXPLAIN QUERY PLAN` and end-to-end `part_c/benchmark.py` runs.)*

---

## 1 Decision Made Against the AI's Suggestion

### Overriding the external research AI's `gemini-4-hydrogen` recommendation in favor of `gemini-3.5-flash-lite` parity
- **Source of AI suggestion:** External **Claude research/planning chat** (whose verified Part B plan is quoted verbatim in `ai-logs/antigravity-session.jsonl`; raw external exports belong in `ai-logs/research/` once exported by the author), which recommended `gemini-4-hydrogen` (`$1.50/M` in, `$7.50/M` out) for Baseline and heavy-tier medical routing vs. `gemini-3.5-flash-lite` (`$0.30/M` in, `$2.50/M` out) for Optimized light routing.
- **Decision made & why:** After checking real Project GutB quotas on `aistudio.google.com/rate-limit`, `gemini-4-hydrogen` only had `20 RPD` (`22/20` exhausted) and `5 RPM` with frequent `503` overloads, and both `gemini-3.8-flash` and `gemini-3.6-flash` (`20 RPD` each) returned `503 UNAVAILABLE` during smoke testing. I banned `gemini-4-hydrogen` and locked **both** Baseline and Optimized pipelines to `gemini-3.5-flash-lite` (`temperature: 0.2`, `10` RPM cap). This prevented quota exhaustion mid-benchmark and produced a cleaner apples-to-apples comparison where all token and cost savings come strictly from BM25 retrieval and deterministic gates rather than swapping model tiers.
