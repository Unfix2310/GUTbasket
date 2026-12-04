# AGENTS.md — Daily Brew Assignment Rules

This repository contains the take-home assignment for **Daily Brew** (Part B: Brew Buddy optimization + Part C: "Where is my order?" support tool).

## Repository Layout
- `baseline.py` — Preserved starter baseline for Part B (only `call_llm` and provider wiring added).
- `kb/` — Knowledge base text files (`kb-001.txt` to `kb-018.txt`).
- `part_b/` — Optimized Brew Buddy pipeline (`gates.py`, `retrieval.py`, `optimized.py`, `pricing.py`, `telemetry.py`, `llm/`).
- `config/models.yaml` — Model IDs, published list prices (with retrieval date), RBI USD/INR rate, retry policy, and retrieval thresholds.
- `eval/` — `dev_questions.txt` (for calibration), `questions.txt` (15 frozen test questions), and `expected.md` (1-line expected criteria).
- `results/` — Saved JSON outputs, manual `scores.csv`, and generated `benchmark.md`.
- `tests/` — Automated pytest acceptance tests.
- `part_c/` — Internal order support tool (`db.py`, `generate_data.py`, `search.py`, `flags.py`, `replies.py`, `benchmark.py`, `cli.py`, `data/orders.csv`, `data/tickets.csv`).
- `ai-logs/` — AI session archive ([`00-INDEX.md`](ai-logs/00-INDEX.md)), Gemini Deep Research outputs (`research/part-b-architecture.md`, `research/part-c-design.pdf`), development conversation logs, and preserved raw `.jsonl` exports.
- `AI_NOTES.md` — Genuine AI mistakes caught and decisions made against AI suggestions.

## Strict Rules (What NOT to Do)
1. **Never modify the 5 supplied KB facts (`kb-001`..`kb-005`)** — keep IDs, topics, and text verbatim. Hinglish/synonym expansion must stay query-side in `part_b/retrieval.py`.
2. **Never rewrite `baseline.py`'s core logic** — keep `load_kb()`, `SYSTEM_PROMPT`, `answer()`, and `__main__` intact; only implement `call_llm(system, user)`.
3. **Never double-count reasoning tokens** — `billable_output_tokens = visible_output_tokens + reasoning_tokens` (or provider `output_tokens` if it already includes reasoning). Never add `thoughts_tokens` on top of `total_tokens` or an already-inclusive `output_tokens`.
4. **Freeze `eval/questions.txt` and `eval/expected.md` BEFORE running any LLM benchmark** — calibrate regexes, aliases, and `min_retrieval_score` only on `eval/dev_questions.txt`.
5. **Fair benchmark & quota rules**:
   - Both Baseline and Optimized use `gemini-3.5-flash-lite` with identical generation settings (`temperature: 0.2`) for a fair benchmark under verified Project GutB limits (do not use `gemini-4-hydrogen`).
   - Cap outbound API requests at 10 RPM (`proactive_pacing_seconds: 6.0` + sliding 60s window) and disable hidden SDK retries (`HttpRetryOptions(attempts=1)`).
   - Keep `cache_enabled: false` and `fallback_enabled: false` during headline benchmark runs.
   - Never retry confirmed daily quota (`PerDay` / `RPD`) exhaustion (stop immediately with a clear message); retry temporary RPM/TPM `429` and `503` errors with exponential backoff (`5` attempts, `10–60s`), jitter, and `Retry-After` when provided.
   - Always append results incrementally to `.jsonl` checkpoints tagged with model, KB version, and eval dataset version, and never reuse mismatched checkpoint rows.
   - Develop and test offline with `pytest -q` (zero API calls); spend real requests only on the frozen 15 questions.
   - Report actual `₹0.00` free-tier spend separately from notional list-price INR/1,000 cost.
   - Never hardcode or invent account rate limits in `README.md`; record live AI Studio dashboard values with date/time if observed.
   - Never omit or silently drop failed benchmark questions.
6. **Never commit secrets** — `.env` must stay gitignored; only `.env.example` is tracked.
7. **Medical safety**: Brew Buddy never gives medical advice. Pregnancy, heart, BP, diabetes, and medication queries must refer customers to a doctor (`kb-003`), enforced via both prompt and output validation.
8. **No fake AI mistakes** — only log genuine catches and disagreements in `AI_NOTES.md`.
9. **Part C integrity & safety rules**:
   - Store SQL `NULL` (not `""`) for `courier` and `awb` on `packed` orders so the partial unique index `idx_orders_awb_unique` applies cleanly.
   - Always bind SQLite parameters with `?` placeholders; never format user input into SQL.
   - Never compare `'T'`-separated ISO-8601 timestamps against SQLite `datetime(...)` space-separated strings or wrap indexed `created_at` columns in `julianday()`.
   - Suggested replies must use only verified DB columns and never invent tracking URLs, delivery dates/ETAs, or refund approvals (`T502` hands over to the refunds team).

## Commands
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
pytest -q
python3 baseline.py && python3 -m part_b.optimized --fresh && python3 -m part_b.telemetry
python3 -m part_b.optimized --disable-templates --fresh --output results/ablation_retrieval_only.json
python3 -m part_c search 9876500011
python3 -m part_c flags --ref-date 2026-11-26T12:00:00
python3 -m part_c tickets --limit 57
python3 -m part_c tickets --only-flagged
python3 -m part_c reply T502
python3 -m part_c benchmark
```
