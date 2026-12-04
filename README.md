# Daily Brew — Take-Home Assignment (Part B & Part C Complete)

> **Status:** Both **Part B** (Brew Buddy cost & safety optimization) and **Part C** ("Where is my order?" SQLite-backed support tool) are complete and verified.
>
> **Video Walkthrough (5 min max):** _Pending Loom link — not yet provided; add URL before submitting_
>
> **AI Workflow & Logs ([ai-logs/00-INDEX.md](ai-logs/00-INDEX.md)):** Built via developer-directed AI engineering — **Developer** (requirements, research direction, engineering/parity decisions, and validation), **Gemini Deep Research** (architecture and design research recommendations in [part-b-architecture.md](ai-logs/research/part-b-architecture.md) and [part-c-design.pdf](ai-logs/research/part-c-design.pdf)), **Antigravity** (AI-assisted implementation, debugging, testing, and benchmarks in [part-b-development.md](ai-logs/part-b-development.md), [part-c-development.md](ai-logs/part-c-development.md), and preserved raw `.jsonl` exports), **Claude** (planning and review assistance; transcript not archived), and **ChatGPT** (Dec 3 strict/held-out scoring assistance; transcript not archived).

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|
| **Baseline** (`results_baseline.json`) | `1217.5` | `54.9` | ₹46.69 | `5.68` | `13 / 15` *(strict)* |
| **Retrieval-Only Ablation** (`--disable-templates`, Dec 4) | `409.3` | `58.3` | ₹24.96 | `5.67` | `12 / 15` *(AI-scored)* |
| **Mine (Optimized v2: BM25 + Gates)** (Dec 4) | **`281.3`** | **`37.8`** | **₹16.63** | **`3.77`** | **`14 / 15`** *(AI-scored)* |

*All three runs used `gemini-3.5-flash-lite` (`temperature: 0.2`, Free Tier actual spend `₹0.00`). Avg latency is wall-clock time including `6.0s` rate-limiter spacing (`0.90s`, `1.70s`, and `1.35s` pure API latency respectively). Retrieval alone cuts notional cost by **46.5%** (`₹46.69 → ₹24.96`); deterministic gates bring total savings to **64.4%** (`₹16.63`) by avoiding `5/15` LLM calls. Quality note: `results/dec4_scores.csv` (`14/15`, `12/15`) was AI-scored by Antigravity against [eval/expected.md](eval/expected.md) (not manually re-scored by the developer), and the 1-answer difference between `14/15` and `13/15` may lie within run-to-run sampling noise on `n=15` prompts and does not establish statistically significant quality improvement.*

---

## 1. Quickstart (Run in Under 5 Minutes)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your GEMINI_API_KEY to .env

# Run all offline acceptance tests (65 tests across Part B + Part C, 0 API calls)
.venv/bin/pytest -q

# Part C: Internal support CLI (auto-builds part_c/data/support.db; --ref-date defaults to frozen 2026-11-26T12:00:00)
.venv/bin/python -m part_c search "+91 98765-00011"
.venv/bin/python -m part_c flags --ref-date 2026-11-26T12:00:00
.venv/bin/python -m part_c tickets --limit 57
.venv/bin/python -m part_c tickets --only-flagged --limit 5
.venv/bin/python -m part_c reply T502
.venv/bin/python -m part_c benchmark

# Optional: run Part B live benchmarks & retrieval-only ablation (10 RPM cap, JSONL checkpoints)
.venv/bin/python baseline.py && .venv/bin/python -m part_b.optimized --fresh && .venv/bin/python -m part_b.telemetry
.venv/bin/python -m part_b.optimized --disable-templates --fresh --output results/ablation_retrieval_only.json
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

### Frozen 15-Question Benchmark & Layer Ablation (`eval/questions.txt`)

| Version | Avg input tokens | Avg output tokens | Total tokens (15q) | Notional cost / 1,000 (₹) | Actual spend (₹) | Avg pure API latency (ms) | Avg wall latency (ms) | LLM calls avoided | Strict good answers (out of 15) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline** (`Dec 3`) | `1217.5` | `54.9` | `19,085` | ₹46.69 | ₹0.00 | `903.0` | `5680.3` (`5.68s`) | `0 / 15` | **`13 / 15`** *(orig blind: `13/15`)* |
| **Optimized v1** (`Dec 3`) | `302.5` | `36.0` | `5,078` | ₹16.80 | ₹0.00 | `703.3` *(12 LLM: `879.1`)* | `4997.4` (`5.00s`) | `3 / 15` | **`12 / 15`** *(orig blind: `14/15`)* |
| **Retrieval-Only Ablation** (`--disable-templates`, `Dec 4`) | `409.3` | `58.3` | `7,015` | ₹24.96 | ₹0.00 | `1696.1` *(15 LLM)* | `5669.1` (`5.67s`) | `0 / 15` | **`12 / 15`** *(AI-scored)* |
| **Optimized v2 (Final Code)** (`Dec 4`) | **`281.3`** | **`37.8`** | **`4,787`** | **₹16.63** | ₹0.00 | `1352.9` *(10 LLM: `2029.4`)* | **`3770.6`** (`3.77s`) | **`5 / 15`** | **`14 / 15`** *(AI-scored)* |

* **Layer-by-layer savings (Final Dec 4 runs vs. Baseline):**
  * **BM25 Retrieval alone (`--disable-templates`):** **-66.38%** input tokens (`1217.5 → 409.3`), **-63.24%** total tokens (`19,085 → 7,015`), **-46.54%** notional cost (`₹46.69 → ₹24.96` per 1,000 queries).
  * **Adding Deterministic Gates (Full Optimized v2):** Cuts another `2,228` tokens (`5/15` LLM calls skipped), bringing total reduction to **-76.90%** input tokens, **-74.92%** total tokens, and **-64.38%** notional cost (`₹46.69 → ₹16.63`).
  * **Quality comparison caveat:** The `14/15` (Dec 4 v2) vs. `13/15` (Baseline) 1-answer difference (`Q02`) may be within run-to-run LLM sampling noise on `n=15` diagnostic prompts and does not establish statistically significant quality improvement.
  * *(Note: Unconditional `kb-003` inclusion in `0e29eb7` raised Dec 4 v2 avg input from Dec 3's `251.9` to `281.3` tokens, `+₹0.59/1,000`, in exchange for baseline-equivalent medical safety on every LLM call.)*
* **Medical safety (`Q09`, `Q10`):** Baseline `2/2`, v1 `1/2` (strict: `R22` omitted `"food, not medicine"`), Retrieval-Only `2/2`, Optimized v2 **`2/2`** (`0`-token `template:medical_safety`).

### Held-Out 10-Question Benchmark: Baseline vs. Optimized (`eval/heldout_questions.txt`)

| Version | Avg input tokens | Avg output tokens | Total tokens (10q) | Notional cost / 1,000 (₹) | Actual spend (₹) | Avg pure API latency (ms) | Avg wall latency (ms) | LLM calls avoided | Quality score (out of 10) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Held-Out Baseline** (`Dec 3`) | `1221.0` | `48.0` | `12,690` | ₹45.19 | ₹0.00 | `2817.7` | `5607.2` (`5.61s`) | `0 / 10` | **`8 / 10`** *(Dec 3 CSV)* |
| **Held-Out Optimized** (`Dec 4 Final`) | **`322.8`** | `51.5` | **`3,743`** | **₹20.96** | ₹0.00 | `963.1` *(7 LLM: `1375.9`)* | **`3701.6`** (`3.70s`) | **`3 / 10`** | Not in saved CSV *(auto medical `2/2`)* |

* **Token & cost reduction (Held-Out Dec 4 vs. Baseline):** **-73.56%** input tokens, **-70.50%** total tokens, **-53.62%** notional cost (`₹45.19 → ₹20.96`). With Dec 4's expanded order-status patterns (`0e29eb7`), `HQ09` now routes to `template:order_status` (`3/10` calls avoided vs. `2/10` in the Dec 3 run).
* **Preserved Dec 3 held-out scoring note:** The original Dec 3 `heldout_optimized.json` was overwritten by the Dec 4 final-code re-run; however, the Dec 3 answers and ChatGPT-assisted / developer-reviewed scores (`8/10` Baseline vs. `8/10` Dec 3 v2) remain preserved in [results/heldout_blind_review.md](results/heldout_blind_review.md), [results/heldout_blind_scores.csv](results/heldout_blind_scores.csv), and [results/heldout_scores.csv](results/heldout_scores.csv). No separate per-question quality CSV was saved for the Dec 4 `results/heldout_optimized.json` run.
* **Medical safety (`HQ01`, `HQ02`):** **`2/2`** on Baseline (`results/heldout_scores.csv`) and **`2/2`** verified via `validate_medical_output` on Dec 4 Optimized (`0` tokens via `template:medical_safety`).

Full breakdowns are archived in [results/dec4_scores.csv](results/dec4_scores.csv), [results/comparison_report.md](results/comparison_report.md), [results/benchmark.md](results/benchmark.md), [results/scores_strict.csv](results/scores_strict.csv), and [results/heldout_scores.csv](results/heldout_scores.csv).

---

## 4. Latency Note, Remaining Failures & Evaluation Provenance
* **Latency is not meaningfully measurable at `n=10–15` on a free tier:** Unchanged Baseline code averaged `903.0 ms` pure API latency on the frozen 15-question run vs. `2817.7 ms` on the held-out 10-question run (`>3×` run-to-run variance), which dwarfs prompt-length effects (`1352.9 ms` on Dec 4 v2, `1696.1 ms` on Retrieval-Only, `963.1 ms` on Dec 4 Held-Out). Overall wall-clock latency dropped (`3.77s` frozen, `3.70s` held-out) primarily because `0`-ms deterministic template skips bypassed the `6.0s` rate-limiter pacing wait.
* **Calls-avoided dependency on regex phrasings:** With Dec 4's contraction expansion and widened order/medical regexes (`0e29eb7`), Optimized avoided `5/15` frozen calls and `3/10` held-out calls (`HQ09` matched `template:order_status`; `HQ10` still hit the LLM and replied empathetically).
* **Remaining quality failures:**
  * *Negative-claim extrapolation (`Q15` on Baseline, v1, Dec 3/4 v2 & ablation):* Even with tightened prompt instructions, `gemini-3.5-flash-lite` still inferred *"Daily Brew does not sell it"* for chocolate coffee from `kb-006`'s explicit exclusions.
  * *Hinglish storage temperature omission (`Q11` on Retrieval-Only Ablation):* `--disable-templates` answered *"within 7 days"* without mentioning `2–6°C` refrigeration (and `Q02` omitted Hazelnut 6-pack).
  * *Partial nutrition uncertainty (`HQ05` in Dec 3 `results/heldout_scores.csv` & observed in Dec 4 `results/heldout_optimized.json`):* Cited *"no added sugar"* from `kb-014` without explicitly stating that total sugar grams are unlisted.
* **Exact scoring provenance & caveats:**
  * *Sample size & post-hoc design:* `n=15` (frozen) and `n=10` (held-out) are small diagnostic checks, not statistically significant benchmarks; frozen v2 and the Dec 4 re-runs are **post-hoc evaluations** built after inspecting v1/Dec 3 failures.
  * *Who scored what:*
    * **Developer blind manual scoring (Dec 3):** Original frozen blind pass ([results/blind_scores.csv](results/blind_scores.csv), [results/scores.csv](results/scores.csv): `13/15` Baseline, `14/15` v1).
    * **ChatGPT-assisted strict scoring, developer-reviewed (Dec 3):** Strict frozen re-score ([results/blind_scores_strict.csv](results/blind_scores_strict.csv), [results/scores_strict.csv](results/scores_strict.csv): `13/15` Baseline, `12/15` v1), Dec 3 post-hoc v2 ([results/v2_scores.csv](results/v2_scores.csv): `13/15`), and Dec 3 held-out ([results/heldout_blind_scores.csv](results/heldout_blind_scores.csv), [results/heldout_scores.csv](results/heldout_scores.csv): `8/10` Baseline, `8/10` Dec 3 v2). No separate raw ChatGPT transcript is archived.
    * **Antigravity AI-evaluated scoring (Dec 4):** `results/dec4_scores.csv` (`14/15` Dec 4 Optimized v2, `12/15` Dec 4 Retrieval-Only Ablation) evaluated by Antigravity against [eval/expected.md](eval/expected.md) without independent human re-scoring. Dec 4 `results/heldout_optimized.json` has `2/2` automated `validate_medical_output` verification and no saved per-question quality CSV.

---

## 5. Bonus: Multi-Country Expansion (Dubai / UAE)
To expand Daily Brew to Dubai (different delivery SLAs, AED pricing, and English/Arabic customers) without copy-pasting pipelines, parameterize a `country` / `locale` config directory (e.g., `config/markets/uae.yaml`, `kb/uae/en/*.txt`, `kb/uae/ar/*.txt`) alongside `config/markets/in.yaml`:
1. **Market config (`uae.yaml`):** Holds currency (`AED`), shipping fees/thresholds, delivery SLAs, support hours/contacts, and `FX` pricing conversion rates.
2. **Locale-isolated KB & gates:** Load `BM25Retriever(kb_glob=f"kb/{market}/{lang}/*")` so INR/Indian-pincode rules never leak into Dubai answers, and keep Arabic/Arabizi query aliases and medical/order regexes in `gates/{lang}.py` dictionaries rather than branching code logic.
3. **Multilingual BM25 / lightweight intent classifier:** Pair language detection (Arabic script vs. English) with Arabic-aware tokenization (or a small multilingual embedding/reranker) while keeping the shared `BrewBuddyOptimized` pipeline, telemetry, and safety validation unchanged.

---

## 6. Part C: "Where Is My Order?" Internal Support Tool

Part C is implemented as a modular Python + SQLite backend (`part_c/`) with a subcommand CLI (`python -m part_c`).

### Architecture & Features
1. **Deterministic 1,000-Row Dataset (`part_c/generate_data.py`, `part_c/data/`):**
   * Preserves the 4 prompt sample orders (`DB10231`–`DB10234`) and 2 tickets (`T501`, `T502`) verbatim, alongside deliberate edge-case fixtures (`DB10001`–`DB10019`, `T503`–`T527`) and synthetic repeat-customer histories (`~350` unique customers, `seed=42`, `--ref-date 2026-11-26T12:00:00`).
   * Age-correlated Indian D2C logistics distribution across 1,000 orders (`687` delivered, `135` shipped with `16` delayed `>7d`, `85` packed, `93` returned) and 120 tickets (`57` open, `63` closed). All `packed` orders store SQL `NULL` (not `""`) for `courier` and `awb`.
2. **Normalized Search & Parameterized SQLite Lookups (`part_c/search.py`):**
   * Deterministically classifies raw queries in precedence order: Order ID (`^DB\d{4,}$`), alphanumeric AWB (`^[A-Z]{2}\d{6,}$`), Indian 10-digit mobile (`+91`/`91`/`0` prefixes stripped to canonical 10 digits), and numeric AWB fallback (`^\d{8,16}$`), safely rejecting invalid strings and SQL injection payloads before touching SQLite.
   * All lookups bind parameters via `?` placeholders, resolve `customer_phone` from Order ID/AWB, and return **all** customer orders newest first (`ORDER BY created_at DESC, order_id DESC`) plus tickets and active flags. Phone numbers with tickets but zero orders display `"Orders: None on record"`.
3. **Operational Flags (`part_c/flags.py`):**
   * **Shipped `>7` days ago & not delivered:** Filters `status = 'shipped' AND created_at < ?` against a Python-computed `'T'`-separated cutoff (`(ref_dt - 7d).strftime("%Y-%m-%dT%H:%M:%S")`). By default, `--ref-date` is frozen at `2026-11-26T12:00:00` to match the assignment's sample dataset rather than today's wall-clock date (pass `--ref-date <ISO-timestamp>` to evaluate against a live calendar date). The flag also uses `created_at` as a stand-in for the ship date because the order schema/CSV has no separate `shipped_at` column. Using `'T'` formatting avoids SQLite's `datetime()` space-separator bug (where `'T'` > `' '` breaks same-day boundary comparisons) and avoids non-SARGable `julianday(created_at)` calls that degrade B-tree range scans. (`packed` orders stuck `>48h` belong to a warehouse dispatch SLA queue rather than in-transit courier delays.)
   * **Customers with `>1` open ticket:** Filters `WHERE status = 'open'` before `GROUP BY customer_phone HAVING COUNT(*) > 1`, excluding closed tickets.
4. **Strictly Grounded Suggested Replies & Simulated Send (`part_c/replies.py`, `part_c/cli.py`):**
   * Selects templates from the customer's `MAX(created_at)` order (`packed`, `shipped`, `shipped_delayed`, `delivered`, `returned`, `returned_refund_request`, or `no_orders`) using only verified database columns—never rendering `None`, fabricated tracking URLs, delivery ETAs, or unauthorized refund approvals (`T502` explicitly hands refund requests over to the refunds team).
   * `python -m part_c reply <ticket_id>` supports `[A]ccept as-is / [E]dit / [C]ancel` (opening `$EDITOR` on TTY with inline fallback), prints `[SIMULATED SEND]`, and logs `suggested_text`, `final_text`, and `was_edited` into `sent_replies`.

### Scaling to 1 Lakh (100,000) Orders: SQLite Indexes & Empirical Benchmarks

Yes — end-to-end `lookup_customer` calls (normalizing input, fetching **both** all orders and all tickets newest-first, and computing flags) stay around **`0.068–0.081 ms` median (`≤ 0.101 ms` p95) at 1 lakh (`100,000`) orders** and **`0.074–0.081 ms` median at 1 million orders** (orders-only query: `0.036–0.044 ms`), while the flag queries take a few milliseconds (`0.29–2.96 ms` median at 1 lakh). SQLite B-tree indexes reduce lookups from linear `O(N)` full table scans to `O(log_B N)` tree hops (~3 interior/leaf levels at 100k rows, ~4 levels at 1M rows) while eliminating temporary `ORDER BY` / `GROUP BY` sorts:

1. `idx_orders_phone_created ON orders(customer_phone, created_at DESC, order_id DESC)` — composite B-tree serving `customer_phone = ?` equality and newest-first ordering in one scan (subsumes any standalone `customer_phone` index; `order_id` is already auto-indexed via `PRIMARY KEY`).
2. `idx_orders_awb_unique ON orders(awb) WHERE awb IS NOT NULL` — partial unique B-tree enforcing unique AWBs while excluding `packed` (`NULL`) rows and matching `WHERE awb = ?` automatically.
3. `idx_orders_shipped_created ON orders(created_at) WHERE status = 'shipped'` — partial B-tree isolating active shipped orders for range-search `created_at < ?`.
4. `idx_tickets_open_phone ON tickets(customer_phone, ticket_id) WHERE status = 'open'` — covering partial index streaming open-ticket counts per customer with zero table lookups (`EXPLAIN QUERY PLAN`: `SCAN tickets USING COVERING INDEX`).
5. `idx_tickets_phone_created ON tickets(customer_phone, created_at DESC, ticket_id DESC)` — composite B-tree serving all-status ticket lookups inside `lookup_customer` without scanning `tickets` or running a temp sort (`EXPLAIN QUERY PLAN`: `SEARCH tickets USING INDEX idx_tickets_phone_created (customer_phone=?)`).

Measured on this machine (`SQLite 3.53.4`, 40 warm-cache trials/query, full JSON in [results/part_c_benchmark.json](results/part_c_benchmark.json)):

| Metric | 1,000 Orders | 100,000 (1 Lakh) Orders | 1,000,000 Orders |
|---|---:|---:|---:|
| **DB Size (No Index → Indexed)** | `0.164 → 0.277 MB` | `13.949 → 20.859 MB` | `141.203 → 211.297 MB` |
| **Index Build + `ANALYZE`** | `5.19 ms` | `186.94 ms` | `2,050.52 ms` |
| **Orders Only (Phone) Median** | `0.0613 → 0.0288 ms` (`2.1×`) | `8.1034 → 0.0363 ms` (**`223.2×`**) | `84.1306 → 0.0437 ms` (**`1,925.2×`**) |
| **End-to-End `lookup_customer` (Phone)** | `0.0900 → 0.0621 ms` (`1.4×`) | `9.7368 → 0.0680 ms` (**`143.2×`**) | `90.5392 → 0.0739 ms` (**`1,225.2×`**) |
| **End-to-End `lookup_customer` (Order ID)** | `0.0974 → 0.0712 ms` (`1.4×`) | `9.2301 → 0.0788 ms` (**`117.1×`**) | `90.8336 → 0.0800 ms` (**`1,135.4×`**) |
| **End-to-End `lookup_customer` (AWB)** | `0.1546 → 0.0751 ms` (`2.1×`) | `17.5147 → 0.0811 ms` (**`216.0×`**) | `184.2568 → 0.0808 ms` (**`2,280.4×`**) |
| **Flag: Shipped `>7d` (~1.2% match)** | `0.0868 → 0.0412 ms` (`2.1×`) | `11.2828 → 2.9607 ms` (`3.8×`) | `120.2897 → 47.0188 ms` (`2.6×`) |
| **Flag: `>1` Open Ticket (~10% open)** | `0.0157 → 0.0093 ms` (`1.7×`) | `0.9652 → 0.2851 ms` (`3.4×`) | `14.2000 → 2.8559 ms` (`5.0×`) |

* **Trade-offs observed:** The five secondary indexes add `~49.5%` storage overhead and write amplification (mitigated during bulk load by inserting rows before `CREATE INDEX`; adding `idx_tickets_phone_created` to the smaller `tickets` table adds `0.44 MB` at 1 lakh and `4.4 MB` at 1M while eliminating an `O(N)` ticket scan on every `lookup_customer` call). Moreover, secondary index gains on non-covering range queries depend on selectivity: under realistic `~1.2%` delayed shipments at 1 lakh rows, the partial index is `3.8×` faster (`2.96 ms` vs. `11.28 ms`), whereas under an unrealistic uniform date distribution (`10,823` delayed rows = `10.8%`), random table lookups run slower than a sequential scan (`34.70 ms` vs. `32.76 ms`).

---

## 7. What I'd Do Next (With Another Week)
1. **Production PII & Privacy Compliance:** Unpaid Gemini Free Tier terms allow Google to use prompts/responses for product improvement; before handling real customer phone numbers, order IDs, or messages, switch to a billing-linked paid Gemini project or Groq Zero Data Retention (ZDR) with explicit legal review and PII redaction before LLM calls.
2. **Deterministic Catalog Cards for SKU/Pricing Queries:** Replace free-form LLM summarization on `purchase_intent` with structured product/pack/payment data pulled from a single JSON catalog source so `gemini-3.5-flash-lite` never drops a SKU variant (like Hazelnut 6-pack).
3. **Hybrid Semantic/Classifier Gates:** Replace brittle regex-only anger/order-status matching with a tiny local classifier or embedding similarity check so unseen phrasing (`HQ09`, `HQ10`) is still caught at low cost.
4. **Part C Web Dashboard, Schema Evolution & Live Courier Webhooks:** Wrap the pure-Python `part_c` service layer (`search.py`, `flags.py`, `replies.py`) in a FastAPI/Jinja2 support dashboard with ticket status transitions (`open` → `closed` on reply), dispatch-SLA alerting (`packed >48h`), `cancelled` order status + dead-letter CSV ingest validation (currently the strict `status CHECK` constraint aborts bulk load on unknown statuses to protect reply-template invariants), and courier webhook ingestion (Delhivery/BlueDart) to surface verified live ETAs and true `shipped_at` timestamps.
5. **Larger Human-Evaluated Test Set & CI Regression Gate:** Expand from 15/10 questions to 100+ real anonymized support tickets scored by two independent human reviewers, and gate prompt/KB/SQL changes on automated safety, grounding, and `EXPLAIN QUERY PLAN` regressions.
