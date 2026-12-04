# Brew Buddy Benchmark Summary

- Actual Free-Tier API Spend: **₹0.00**
- USD/INR Rate: **92.9318** (RBI reference rate, 2026-12-02)

| Version | Avg input tokens | Avg output tokens | Notional cost / 1,000 (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|
| Baseline (Dec 3) | 1217.5 | 54.9 | ₹46.69 | 5.68 | 13/15 *(strict)* |
| Mine (v1, Dec 3) | 302.5 | 36.0 | ₹16.80 | 5.00 | 12/15 *(strict)* |
| Retrieval-Only Ablation (`--disable-templates`, Dec 4) | 409.3 | 58.3 | ₹24.96 | 5.67 | 12/15 *(AI-scored)* |
| Mine (v2, Dec 4 final) | 281.3 | 37.8 | ₹16.63 | 3.77 | 14/15 *(AI-scored)* |

## Telemetry Breakdown

| Version | Avg API latency (ms) | Avg wall latency (ms) | Avg reasoning tokens | Retries | Wait (ms) |
|---|---:|---:|---:|---:|---:|
| Baseline (Dec 3) | 903.0 | 5680.3 | 0.0 | 0 | 71600.8 |
| Mine (v1, Dec 3) | 703.3 | 4997.4 | 0.0 | 1 | 63011.6 |
| Retrieval-Only Ablation (`--disable-templates`, Dec 4) | 1696.1 | 5669.1 | 0.0 | 0 | 59542.6 |
| Mine (v2, Dec 4 final) | 1352.9 | 3770.6 | 0.0 | 0 | 36227.8 |

> **Scoring provenance & qualification:** Dec 3 strict scores (`13/15` Baseline, `12/15` v1) are recorded in `results/scores_strict.csv` (ChatGPT-assisted, developer-reviewed; original developer blind scores `13/15` and `14/15` remain in `results/scores.csv`). Dec 4 scores (`12/15` retrieval-only ablation, `14/15` v2 final) are recorded in `results/dec4_scores.csv` (AI-scored by Antigravity against `eval/expected.md`). The 1-answer difference (`14/15` vs. `13/15`) on `n=15` diagnostic prompts may be within run-to-run sampling noise and does not establish statistically significant quality improvement.
