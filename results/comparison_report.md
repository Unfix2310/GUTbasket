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
> Original blind scores (`13/15` Baseline, `14/15` v1) are preserved verbatim in [scores.csv](scores.csv) and [blind_scores.csv](blind_scores.csv). Strict consistent re-scores ([scores_strict.csv](scores_strict.csv)) apply the exact same criteria from [eval/expected.md](../eval/expected.md) across all three pipelines. Optimized v2 on the frozen 15 questions is a **post-hoc evaluation** (run after inspecting v1 failures).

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

## 3. Latency Nuance & Evaluation Limitations
1. **Latency did NOT improve across every metric:** Optimized v2's **pure API latency increased** substantially (`3319.1 ms` overall / `4978.7 ms` LLM-only on frozen v2 vs. `903.0 ms` Baseline and `703.3 ms` v1; and `2943.6 ms` / `3679.5 ms` vs. `2817.7 ms` Baseline on held-out) due to Gemini API response variance at the time of the v2 run and slightly longer prompt/output instructions. Overall wall-clock latency (`4104.9 ms` frozen / `4794.3 ms` held-out) was lower only because `0`-ms deterministic template skips bypassed the `6.0s` rate-limiter wait.
2. **Sample size & methodology:** `n=15` (frozen) and `n=10` (held-out) are small diagnostic checks, not statistically significant benchmarks. Frozen v2 was a post-hoc evaluation; held-out questions and strict scoring were AI-assisted (partially blind, targeted at v2 fixes) rather than independently human-scored.
3. **Regex gate coverage:** Held-out `HQ09` (*"haven't received any tracking updates"*) and `HQ10` (*"This is ridiculous!..."*) bypassed deterministic order-status and anger gates and fell through to `llm:light:top_k` (still scoring `1/1` each, but burning tokens).
4. **Small-model grounding limits:** Even with targeted KB excerpts (`kb-006`, `kb-007`) and tightened negative-claim instructions, `gemini-3.5-flash-lite` still dropped one pack variant (`Q02`, `HQ03`) and inferred `"does not sell chocolate coffee"` (`Q15`).
