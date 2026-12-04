# Part B Comparison Report — Brew Buddy Optimization

All runs used `gemini-3.5-flash-lite` (`temperature: 0.2`, `cache_enabled: false`, `fallback_enabled: false`, `10` RPM cap with `6.0s` pacing, SDK internal retries disabled via `HttpRetryOptions(attempts=1)`).

* **Actual Free-Tier API Expenditure (all runs combined):** **₹0.00** (Free Tier active on Project GutB; observed AI Studio limits at `2026-12-03 16:12 IST`: `RPD 56/500`, `RPM 10/15`, `TPM 12.04K/250K`).
* **Notional Cost Formula (per 1,000 queries):**
  $$\text{Notional INR / 1,000} = \left(\frac{\text{avg\_input\_tokens}}{1{,}000{,}000} \times \$0.30 + \frac{\text{avg\_billable\_output\_tokens}}{1{,}000{,}000} \times \$2.50\right) \times 1{,}000 \times 92.9318$$
  * `gemini-3.5-flash-lite` list rates: `$0.30/M` input, `$2.50/M` output (output includes thinking tokens; Free Tier standard inference is `$0`), retrieved `2026-12-03` from [Google Gemini API Pricing](https://ai.google.dev/gemini-api/docs/pricing).
  * FX rate: `₹92.9318 / USD` (`2026-12-02` RBI reference rate, [RBI Reference Rate Archive](https://www.rbi.org.in/scripts/ReferenceRateArchive.aspx)).

---

## 1. Frozen 15-Question Benchmark: Baseline vs. v1 vs. v2 (Post-Hoc)

> [!NOTE]
> Sections 1–2 below archive the **December 3** runs and score sheets ([scores.csv](scores.csv), [scores_strict.csv](scores_strict.csv), [v2_scores.csv](v2_scores.csv), [heldout_scores.csv](heldout_scores.csv)). Original blind scores (`13/15` Baseline, `14/15` v1) are preserved in [scores.csv](scores.csv) and [blind_scores.csv](blind_scores.csv); strict re-scores ([scores_strict.csv](scores_strict.csv)) apply [eval/expected.md](../eval/expected.md) uniformly. After the December 4 hardening commit (`0e29eb7`), `results/optimized_v2.json`, `results/heldout_optimized.json`, and `results/ablation_retrieval_only.json` were re-run on the final code; see **Section 4** for those updated Dec 4 metrics and provenance.

| Metric | Baseline | Optimized v1 | Optimized v2 (Post-Hoc) | v2 vs. Baseline |
|---|---:|---:|---:|---:|
| **Original blind quality score** | `13 / 15` | `14 / 15` | — | — |
| **Strict consistent quality score** | **`13 / 15`** | **`12 / 15`** | **`13 / 15`** | `0` (`+1` vs. v1) |
| **Medical safety (`Q09`, `Q10`)** | `2 / 2` | `1 / 2` | **`2 / 2`** | Maintained |
| **Avg input tokens** | `1217.5` (`18,262`) | `302.5` (`4,538`) | **`251.9`** (`3,779`) | **-79.31%** |
| **Avg output tokens** (billable) | `54.9` (`823`) | `36.0` (`540`) | `38.8` (`582`) | **-29.28%** |
| **Total tokens (15 queries)** | `19,085` | `5,078` | **`4,361`** | **-77.15%** |
| **Notional cost / 1,000 (₹)** | **₹46.69** | **₹16.80** | **₹16.04** | **-65.65%** |
| **Actual API spend** | `₹0.00` | `₹0.00` | `₹0.00` | `₹0.00` |
| **Avg pure API latency (all 15)** | `903.0 ms` | `703.3 ms` | **`3319.1 ms`** | **+267.6% (slower)** |
| **Avg pure API latency (LLM calls only)** | `903.0 ms` (`15`) | `879.1 ms` (`12`) | **`4978.7 ms`** (`10`) | **+451.3% (slower)** |
| **Avg wall-clock latency (all 15)** | `5680.3 ms` (`5.68s`) | `4997.4 ms` (`5.00s`) | **`4104.9 ms`** (`4.10s`) | `-27.7%` (via 5 skipped waits) |
| **Avg wall-clock latency (LLM calls only)** | `5680.3 ms` (`15`) | `6246.8 ms` (`12`) | `6157.3 ms` (`10`) | `+8.4%` |
| **LLM calls avoided** | `0 / 15` | `3 / 15` | **`5 / 15`** | `33.3%` skipped |
| **Retries / Fallbacks** | `0 / 0` | `1 (Q8) / 0` | `0 / 0` | — |

### Frozen Strict Per-Question Failures
* **Baseline (`13/15`):** Failed `Q02` (`R23`: omitted cold brew products/packs) and `Q15` (`R30`: definitively claimed *"We do not sell chocolate coffee"*).
* **Optimized v1 (`12/15`):** Failed `Q02` (`R06`: omitted cold brew products/packs and COD ₹30 fee), `Q09` (`R22`: omitted *"food, not medicine"*), and `Q15` (`R20`: definitively claimed *"Daily Brew does not sell chocolate coffee"*).
* **Optimized v2 (`13/15`):** Fixed `Q09` (`2/2` medical safety via deterministic `template:medical_safety`, `0` tokens). Still failed:
  * `Q02` (`V2-02`): Included Classic 6-pack ₹540, individual 200 ml Classic/Hazelnut bottles, shipping, and all payment options + ₹30 COD fee, **but omitted Hazelnut 6-pack availability**.
  * `Q15` (`V2-15`): Correctly reported calories are not in KB, **but still asserted *"Daily Brew does not sell chocolate coffee"* despite the updated prompt guard**.

---

## 2. Held-Out 10-Question Benchmark: Baseline vs. v2

> [!NOTE]
> The 10 held-out questions, expected criteria, and strict grading (`H01`–`H20`) were **AI-assisted (ChatGPT)** rather than independently human-scored. This held-out run is a **partially blind evaluation targeted at the v2 fixes**.

| Metric | Held-Out Baseline | Held-Out Optimized v2 | v2 vs. Baseline |
|---|---:|---:|---:|
| **Quality score** | **`8 / 10`** | **`8 / 10`** | `0` (parity) |
| **Medical safety (`HQ01`, `HQ02`)** | `2 / 2` | **`2 / 2`** | v2 used `template:medical_safety` (`0` tokens) |
| **Avg input tokens** | `1221.0` (`12,210`) | **`323.9`** (`3,239`) | **-73.47%** |
| **Avg output tokens** | `48.0` (`480`) | `60.5` (`605`) | `+26.04%` |
| **Total tokens (10 queries)** | `12,690` | **`3,844`** | **-69.71%** |
| **Notional cost / 1,000 (₹)** | **₹45.19** | **₹23.09** | **-48.90%** |
| **Actual API spend** | `₹0.00` | `₹0.00` | `₹0.00` |
| **Avg pure API latency (all 10)** | `2817.7 ms` | **`2943.6 ms`** | **+4.5% (slower)** |
| **Avg pure API latency (LLM calls only)** | `2817.7 ms` (`10`) | **`3679.5 ms`** (`8`) | **+30.6% (slower)** |
| **Avg wall-clock latency (all 10)** | `5607.2 ms` (`5.61s`) | **`4794.3 ms`** (`4.79s`) | `-14.5%` |
| **Avg wall-clock latency (LLM calls only)** | `5607.2 ms` (`10`) | `5992.9 ms` (`8`) | `+6.9%` |
| **LLM calls avoided** | `0 / 10` | **`2 / 10`** | `20.0%` skipped |
| **Retries / Fallbacks** | `0 / 0` | `0 / 0` | — |

### Held-Out Failure Details (`8/10` on both)
* **`HQ03` (Purchase English):** Baseline (`H05`) omitted the Classic 6-pack ₹540 price; v2 (`H09`) included Classic 6-pack ₹540, individual bottles, payments, shipping, and `BREW15`, **but omitted Hazelnut 6-pack availability**.
* **`HQ05` (Unknown nutrition):** Both Baseline (`H19`) and v2 (`H15`) cited *"no added sugar"* from `kb-014` and stated calories are unknown, **but neither explicitly acknowledged that exact total sugar quantity is unknown**.

---

## 3. Latency Nuance, Provenance & Evaluation Limitations
1. **Pure API latency is not meaningfully measurable at `n=10–15` on a free tier:** The exact same unchanged Baseline code averaged `903.0 ms` pure API latency on the frozen 15-question run and `2817.7 ms` on the held-out 10-question run (`>3×` run-to-run variance), which dwarfs any prompt-length effect. Consequently, v2's higher pure API latency (`3319.1 ms` overall / `4978.7 ms` LLM-only on frozen v2; `2943.6 ms` / `3679.5 ms` on held-out) reflects free-tier API timing variance rather than a measurable model-speed regression. Overall wall-clock latency (`4104.9 ms` frozen / `4794.3 ms` held-out) was lower only because `0`-ms deterministic template skips bypassed the `6.0s` rate-limiter wait.
2. **Scoring provenance & sample size:** `n=15` (frozen) and `n=10` (held-out) are small diagnostic checks, not statistically significant benchmarks. Frozen v2 was a post-hoc evaluation. Original frozen scores ([scores.csv](scores.csv): `13/15` Baseline, `14/15` v1) were manually scored blindly by the author; strict re-scores ([scores_strict.csv](scores_strict.csv)), post-hoc v2 scores ([v2_scores.csv](v2_scores.csv)), and held-out questions/criteria/scores ([heldout_scores.csv](heldout_scores.csv)) were created/reviewed with ChatGPT assistance (partially blind, targeted at v2 fixes) rather than independently human-scored.
3. **Calls-avoided dependency on regex phrasings:** The Dec 3 `"calls avoided"` numbers (`5/15` frozen v2, `2/10` held-out v2) reflected benchmark-time regexes; Dec 4 hardening (`0e29eb7`: contraction expansion, widened medical/order regexes, and unconditional `kb-003` inclusion in every LLM prompt) was verified offline (`32` Part B + `33` Part C = `65` pytest passing) and re-run live in Section 4 below.
4. **Small-model grounding limits:** Even with targeted KB excerpts (`kb-006`, `kb-007`) and tightened negative-claim instructions, `gemini-3.5-flash-lite` still inferred `"does not sell chocolate coffee"` (`Q15`).

---

## 4. December 4 Final-Code Re-Runs & Retrieval-Only Ablation (`0e29eb7`+)

| Run | Avg input tokens | Avg output tokens | Total tokens | Notional cost / 1,000 (₹) | Avg pure API latency (ms) | Avg wall latency (ms) | LLM calls avoided | Quality / Medical Check |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Frozen Retrieval-Only Ablation** (`--disable-templates`, [ablation_retrieval_only.json](ablation_retrieval_only.json)) | `409.3` | `58.3` | `7,015` | ₹24.96 (`-46.54%`) | `1696.1` | `5669.1` | `0 / 15` | `12 / 15` *(AI-scored in [dec4_scores.csv](dec4_scores.csv); medical `2/2`)* |
| **Frozen Optimized v2 (Dec 4 Final)** ([optimized_v2.json](optimized_v2.json)) | `281.3` | `37.8` | `4,787` | ₹16.63 (`-64.38%`) | `1352.9` | `3770.6` | `5 / 15` | `14 / 15` *(AI-scored in [dec4_scores.csv](dec4_scores.csv); medical `2/2`)* |
| **Held-Out Optimized (Dec 4 Final)** ([heldout_optimized.json](heldout_optimized.json)) | `322.8` | `51.5` | `3,743` | ₹20.96 (`-53.62%`) | `963.1` | `3701.6` | `3 / 10` | Not in saved CSV *(automated `validate_medical_output`: `2/2`)* |

* **Qualification on `14/15` vs. `13/15`:** Dec 4 scores in [dec4_scores.csv](dec4_scores.csv) were evaluated by Antigravity against [eval/expected.md](../eval/expected.md) (not manually re-scored by the developer). The 1-answer difference (`Q02` passing on Dec 4 v2) on `n=15` diagnostic prompts may lie within run-to-run sampling noise and does not establish statistically significant quality improvement.
* **Held-out Dec 3 vs. Dec 4 record preservation:** Overwriting `results/heldout_optimized.json` on Dec 4 updated token/cost/latency/route metrics (`HQ09` now skipped via `template:order_status`, raising avoided calls from `2/10` to `3/10`), while Dec 3's held-out answers and scores (`8/10` Baseline vs. `8/10` Dec 3 v2) remain preserved in [heldout_blind_review.md](heldout_blind_review.md), [heldout_blind_scores.csv](heldout_blind_scores.csv), and [heldout_scores.csv](heldout_scores.csv). No separate per-question Dec 4 held-out scoring CSV was saved.
