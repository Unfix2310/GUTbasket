# Brew Buddy Benchmark Summary

- Actual Free-Tier API Spend: **₹0.00**
- USD/INR Rate: **92.9318** (RBI reference rate, 2026-12-02)

| Version | Avg input tokens | Avg output tokens | Notional cost / 1,000 (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|
| Baseline | 1217.5 | 54.9 | ₹46.69 | 5.68 | 13/15 |
| Mine (v1) | 302.5 | 36.0 | ₹16.80 | 5.0 | 12/15 |
| Mine (v2, post-hoc) | 251.9 | 38.8 | ₹16.04 | 4.1 | 13/15 |

## Telemetry Breakdown

| Version | Avg API latency (ms) | Avg wall latency (ms) | Avg reasoning tokens | Retries | Wait (ms) |
|---|---:|---:|---:|---:|---:|
| Baseline | 903.0 | 5680.3 | 0.0 | 0 | 71600.8 |
| Mine (v1) | 703.3 | 4997.4 | 0.0 | 1 | 63011.6 |
| Mine (v2, post-hoc) | 3319.1 | 4104.9 | 0.0 | 0 | 11765.6 |
