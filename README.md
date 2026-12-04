# Daily Brew — Take-Home Assignment (Part B Complete)

> **Status:** Part B (Brew Buddy optimization & evaluation) is complete. Part C ("Where is my order?" internal support tool) will be added next.

---

## 1. Quickstart (Run in Under 5 Minutes)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your GEMINI_API_KEY to .env

# Run offline acceptance tests (31 tests, 0 API calls)
.venv/bin/pytest -q

# Optional: run live benchmarks (respects 10 RPM cap, saves incremental JSONL checkpoints)
.venv/bin/python baseline.py && .venv/bin/python -m part_b.optimized --fresh && .venv/bin/python -m part_b.telemetry
```

* To run on a separate evaluation file without overwriting frozen results:
  ```bash
  .venv/bin/python baseline.py --questions eval/heldout_questions.txt --output results/heldout_baseline.json
  .venv/bin/python -m part_b.optimized --questions eval/heldout_questions.txt --output results/heldout_optimized.json
  ```

---

## 2. Part B Optimization Architecture

**Why retrieval + deterministic gates?** At `$0.30/M` input and `$2.50/M` output, the baseline's `1,217.5` input tokens cost about `2.7×` its `54.9` output tokens (`₹33.94` vs. `₹12.75` per 1,000 queries — roughly **73%** of baseline spend). Because input context dominates spend, cutting prompt tokens via top-3 BM25 retrieval and skipping the LLM entirely on deterministic intents targets the primary cost lever.

1. **Deterministic Safety & Intent Gates (`part_b/gates.py`):**
   * **Order-status handover (`kb-004`):** Expands English contractions (`where's` → `where is`, `hasn't` → `has not`, etc.) before stripping punctuation and detects order-tracking queries (English & Hinglish) deterministically (`0` LLM tokens) without hijacking purchasing questions (`"How do I order cold brew?"`, `"kaise order karu?"`).
   * **Medical safety (`kb-003`):** Broad English + Hinglish keyword and advice detection (`pregnancy`, `expecting a baby`, `10 year old`, `anxiety`, `insomnia`, `epilepsy`, `warfarin`, `heart`, `bp`, `medication`, `dawa`, `garbhavati`). Standalone medical queries route to a deterministic `kb-003` template (`"Daily Brew products are food, not medicine"` + doctor consultation, `0` tokens); mixed medical+product/order paths enforce `validate_medical_output` with template fallback, and `kb-003` is appended to every LLM prompt as a second safety layer so unseen health phrasings never regress against the full-KB baseline.
   * **Anger & off-topic gates:** Pure complaints receive an empathetic `0`-token apology/handover without inventing refunds; low-BM25 queries with no domain/safety/order signals receive a `0`-token off-topic reply.
2. **BM25 Retrieval + Query-Side Hinglish Aliases (`part_b/retrieval.py`):**
   * Keeps the 5 supplied KB entries (`kb-001`–`kb-005`) verbatim and expands Hinglish/synonym terms (`kitne din`, `chalega`, `kaise banaye`, `kahan se`, `kharid`) strictly query-side, retrieving top-3 excerpts (`min_retrieval_score: 0.65`, `borderline_retrieval_score: 2.50` calibrated on `eval/dev_questions.txt`).
3. **Reliability & Fair Telemetry (`part_b/llm/`, `part_b/checkpoint.py`):**
   * `HttpRetryOptions(attempts=1)` disables hidden `google-genai` SDK retries; a 10 RPM `RateLimiter` (`6.0s` min spacing + 60s sliding window) caps outbound rate; temporary RPM/TPM `429` and `503` errors retry (`10–60s` exponential backoff + jitter + `Retry-After`) while confirmed `PerDay` quota exhaustion stops immediately.
   * All JSONL checkpoints fingerprint `model`, `temperature`, `kb_version`, and `eval_version` so stale results are never reused.

---

## 3. Part B Results

### Verified Pricing, FX Rate & Cost Formula
* **Model & generation parity:** Both Baseline and Optimized pipelines use `gemini-3.5-flash-lite` (`temperature: 0.2`, `cache_enabled: false`, `fallback_enabled: false`).
* **List pricing (retrieved `2026-12-03`):** `$0.30 / 1M` input tokens, `$2.50 / 1M` output tokens (output includes thinking tokens; Free Tier standard inference is `$0`) — [Google Gemini API Pricing](https://ai.google.dev/gemini-api/docs/pricing).
* **USD/INR rate:** `₹92.9318 / USD` (`2026-12-02` RBI reference rate — [RBI Reference Rate Archive](https://www.rbi.org.in/scripts/ReferenceRateArchive.aspx)).
* **Notional cost formula:**
  $$\text{Notional INR / 1,000} = \left(\frac{\text{avg\_input\_tokens}}{1{,}000{,}000} \times 0.30 + \frac{\text{avg\_billable\_output\_tokens}}{1{,}000{,}000} \times 2.50\right) \times 1{,}000 \times 92.9318$$
* **Actual API expenditure:** **₹0.00** (Free Tier active on Project GutB; live AI Studio snapshot at `2026-12-03 16:12 IST`: `RPD 56/500`, `RPM 10/15`, `TPM 12.04K/250K`).

### Frozen 15-Question Benchmark: Baseline vs. Optimized v1 vs. Optimized v2 (Post-Hoc)

| Version | Avg input tokens | Avg output tokens | Total tokens (15q) | Notional cost / 1,000 (₹) | Actual spend (₹) | Avg pure API latency (ms) | Avg wall latency (ms) | LLM calls avoided | Strict good answers (out of 15) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline** | `1217.5` | `54.9` | `19,085` | ₹46.69 | ₹0.00 | `903.0` | `5680.3` (`5.68s`) | `0 / 15` | **`13 / 15`** *(orig blind: `13/15`)* |
| **Optimized v1** | `302.5` | `36.0` | `5,078` | ₹16.80 | ₹0.00 | `703.3` *(12 LLM: `879.1`)* | `4997.4` (`5.00s`) | `3 / 15` | **`12 / 15`** *(orig blind: `14/15`)* |
| **Optimized v2 (Post-Hoc)** | **`251.9`** | `38.8` | **`4,361`** | **₹16.04** | ₹0.00 | `3319.1` *(10 LLM: `4978.7`)* | **`4104.9`** (`4.10s`) | **`5 / 15`** | **`13 / 15`** |

* **Token & cost reduction (v2 vs. Baseline):** **-79.31%** input tokens, **-77.15%** total tokens, **-65.65%** notional INR/1,000 cost.
* **Medical safety (`Q09`, `Q10`):** Baseline `2/2`, v1 `1/2` (strict: `R22` omitted `"food, not medicine"`), v2 **`2/2`** (via `0`-token deterministic `template:medical_safety`).

### Held-Out 10-Question Benchmark: Baseline vs. Optimized v2

| Version | Avg input tokens | Avg output tokens | Total tokens (10q) | Notional cost / 1,000 (₹) | Actual spend (₹) | Avg pure API latency (ms) | Avg wall latency (ms) | LLM calls avoided | Quality score (out of 10) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Held-Out Baseline** | `1221.0` | `48.0` | `12,690` | ₹45.19 | ₹0.00 | `2817.7` | `5607.2` (`5.61s`) | `0 / 10` | **`8 / 10`** |
| **Held-Out Optimized v2** | **`323.9`** | `60.5` | **`3,844`** | **₹23.09** | ₹0.00 | `2943.6` *(8 LLM: `3679.5`)* | **`4794.3`** (`4.79s`) | **`2 / 10`** | **`8 / 10`** |

* **Token & cost reduction (Held-Out v2 vs. Baseline):** **-73.47%** input tokens, **-69.71%** total tokens, **-48.90%** notional cost (output tokens rose from `48.0` to `60.5` on `purchase_intent` replies, and output tokens cost 8.33× more than input tokens).
* **Medical safety (`HQ01`, `HQ02`):** **`2/2`** on both pipelines (`0` tokens on v2).

Full breakdowns are archived in [results/comparison_report.md](results/comparison_report.md), [results/benchmark.md](results/benchmark.md), [results/scores_strict.csv](results/scores_strict.csv), and [results/heldout_scores.csv](results/heldout_scores.csv).

---

## 4. Latency Note, Remaining Failures & Evaluation Provenance
* **Latency is not meaningfully measurable at `n=10–15` on a free tier:** The exact same unchanged Baseline code averaged `903.0 ms` pure API latency on the frozen 15-question run and `2817.7 ms` on the held-out 10-question run (`>3×` run-to-run variance), which dwarfs any prompt-length effect. Consequently, v2's higher pure API latency (`3319.1 ms` frozen / `2943.6 ms` held-out) reflects free-tier API timing variance rather than a measurable model-speed regression, while overall wall-clock latency dropped (`4.10s` frozen, `4.79s` held-out) only because `0`-ms template skips bypassed the `6.0s` rate-limiter pacing wait.
* **Calls-avoided dependency on regex phrasings:** The recorded `"calls avoided"` counts (`3/15` v1, `5/15` frozen v2, `2/10` held-out v2) depend on the specific phrasings covered by the benchmark-time regexes (held-out `HQ09` and `HQ10` bypassed those earlier regexes). Post-benchmark hardening (expanding contractions before apostrophe stripping, widening medical/order regexes, and always appending `kb-003` to every LLM prompt) was verified offline (`32/32` pytest passing) and is not reflected in the pre-patch benchmark JSONs.
* **Remaining quality failures:**
  * *Multi-item SKU omission (`Q02` / `V2-02` and `HQ03` / `H09`):* Under purchasing prompts, `gemini-3.5-flash-lite` listed Classic 6-pack ₹540 and individual 200 ml bottles, but dropped Hazelnut 6-pack availability.
  * *Negative-claim extrapolation (`Q15` / `V2-15`):* Even with tightened prompt instructions, the model still inferred *"Daily Brew does not sell chocolate coffee"* from `kb-006`'s explicit exclusions.
  * *Partial nutrition uncertainty (`HQ05` / `H15`, `H19`):* Cited *"no added sugar"* from `kb-014` without explicitly stating that total sugar grams are unlisted.
* **Exact scoring provenance & caveats:**
  * *Sample size & post-hoc design:* `n=15` (frozen) and `n=10` (held-out) are small diagnostic checks, not statistically meaningful benchmarks; the frozen 15-question v2 run is a **post-hoc evaluation** built after inspecting v1 failures.
  * *Who scored what:* The original frozen blind pass ([results/scores.csv](results/scores.csv), [results/blind_scores.csv](results/blind_scores.csv): `13/15` Baseline, `14/15` v1) was **scored manually by the author**. The strict frozen re-score ([results/scores_strict.csv](results/scores_strict.csv): `13/15` Baseline, `12/15` v1), post-hoc v2 scoring ([results/v2_scores.csv](results/v2_scores.csv): `13/15`), and 10-question held-out questions/criteria/scores ([results/heldout_scores.csv](results/heldout_scores.csv): `8/10` Baseline, `8/10` v2) were **created and reviewed with ChatGPT assistance** (partially blind, targeted at v2 fixes) rather than independently human-scored.

---

## 5. Bonus: Multi-Country Expansion (Dubai / UAE)
To expand Daily Brew to Dubai (different delivery SLAs, AED pricing, and English/Arabic customers) without copy-pasting pipelines, parameterize a `country` / `locale` config directory (e.g., `config/markets/uae.yaml`, `kb/uae/en/*.txt`, `kb/uae/ar/*.txt`) alongside `config/markets/in.yaml`:
1. **Market config (`uae.yaml`):** Holds currency (`AED`), shipping fees/thresholds, delivery SLAs, support hours/contacts, and `FX` pricing conversion rates.
2. **Locale-isolated KB & gates:** Load `BM25Retriever(kb_glob=f"kb/{market}/{lang}/*")` so INR/Indian-pincode rules never leak into Dubai answers, and keep Arabic/Arabizi query aliases and medical/order regexes in `gates/{lang}.py` dictionaries rather than branching code logic.
3. **Multilingual BM25 / lightweight intent classifier:** Pair language detection (Arabic script vs. English) with Arabic-aware tokenization (or a small multilingual embedding/reranker) while keeping the shared `BrewBuddyOptimized` pipeline, telemetry, and safety validation unchanged.

---

## 6. What I'd Do Next (With Another Week)
1. **Production PII & Privacy Compliance:** Unpaid Gemini Free Tier terms allow Google to use prompts/responses for product improvement; before handling real customer phone numbers, order IDs, or messages, switch to a billing-linked paid Gemini project or Groq Zero Data Retention (ZDR) with explicit legal review and PII redaction before LLM calls.
2. **Deterministic Catalog Cards for SKU/Pricing Queries:** Replace free-form LLM summarization on `purchase_intent` with structured product/pack/payment data pulled from a single JSON catalog source so `gemini-3.5-flash-lite` never drops a SKU variant (like Hazelnut 6-pack).
3. **Hybrid Semantic/Classifier Gates:** Replace brittle regex-only anger/order-status matching with a tiny local classifier or embedding similarity check so unseen phrasing (`HQ09`, `HQ10`) is still caught at low cost.
4. **Larger Human-Evaluated Test Set & CI Regression Gate:** Expand from 15/10 questions to 100+ real anonymized support tickets scored by two independent human reviewers, and gate prompt/KB edits on automated safety + grounding regressions.
