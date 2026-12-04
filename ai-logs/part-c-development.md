lets do part c  Tech Intern: Take-home Assignment Time: 5 days from receiving this. Expected effort: 12–15 hours. Submit: a GitHub repo link (public or shared with us), a 5-minute Loom/screen recording, and your AI session logs (see "How we want you to work").  About this assignment This assignment uses a made-up brand, "Daily Brew", a D2C coffee company that sells cold brew, coffee beans and instant coffee online. It is not our company. We picked coffee because almost everyone knows it. The work mirrors what you'll do with us: run an AI customer assistant, update the website, and build internal tools for the support team. What to do: - Part B is mandatory. - Then do either Part A or Part C. - Anything marked Bonus is optional. We care much more about quality, clear thinking and honest measurement than about finishing everything. A small thing done well beats a big thing half done.  How we want you to work (important) We expect you to use AI coding tools (Claude Code, Codex, Cursor or similar). That's how we work every day. What we are evaluating is how well you direct them and how well you check their work. Include in your repo: 1. CLAUDE.md or AGENTS.md at the root: the instructions/context you gave your AI tool about the project (structure, conventions, how to run, what not to do). 2. /ai-logs folder: exported transcripts or session logs from your AI tool (Claude Code /export, Codex session history, or copy-paste). Raw is fine.  None 3. AI_NOTES.md with: - 3 places where the AI got something wrong or sub-optimal, and how you caught and fixed it. - 1 decision you made yourself against the AI's suggestion, and why. 4. README.md: how to run it in under 5 minutes, your results, and what you'd do next with another week. You may use any language. Python or TypeScript/Node are easiest. Keep API keys out of the repo (use .env.example). Free tiers or cheap models from any provider (Claude, OpenAI, Gemini, Groq, etc.) are fine; your total API spend for this should be well under ₹200.  Part B (mandatory): Make the "Brew Buddy" assistant cheaper and better Daily Brew has an AI assistant, Brew Buddy, that answers customer questions like: - "How do I make cold brew at home?" - "How long does the cold brew last after opening?" - "Is it okay to drink coffee during pregnancy?" - "My order hasn't arrived." Right now it's simple and expensive: it pastes the whole knowledge base into every prompt and always uses a big model. Your job is to make it cheaper without making answers worse, and to prove it with numbers. Step 1: Set up the knowledge base Create a /kb folder with these entries. Then add 10–15 more of your own, realistic ones about brewing, storage, caffeine, products, offers and orders.  - id: kb-001 topic: storage text: Keep Daily Brew cold brew refrigerated at 2–6°C. Once opened, finish within 7 days. Store coffee beans in an airtight container away from sunlight; use within 4 weeks of opening. - id: kb-002 topic: brewing text: For cold brew at home, mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain. - id: kb-003  Python topic: health-safety text: Daily Brew products are food, not medicine. For pregnancy, heart conditions, or medication questions, advise the customer to consult their doctor. Never give medical advice. - id: kb-004 topic: orders text: Orders ship in 1–2 business days. Delivery takes 3–7 business days depending on pin code. For order status, ask for the order number and hand over to the support team. - id: kb-005 topic: caffeine text: One 200 ml bottle of Daily Brew cold brew has about 150 mg caffeine. One cup of our instant coffee has about 60 mg.  Step 2: Run the starter code (the "baseline") We give you a working baseline below. Copy it into baseline.py, plug in any LLM provider in call_llm, and run it. Build on top of this; don't throw it away. You will compare your version against it.  # baseline.py: the naive version. Sends the WHOLE knowledge base every time. import glob, time, json def load_kb(): text = "" for path in sorted(glob.glob("kb/\*")): text += open(path, encoding="utf-8").read() + "\n" return text SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee. Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team. Never give medical advice. KNOWLEDGE BASE: {kb} """ def call_llm(system, user): """Plug in your provider here (Claude, OpenAI, Gemini, Groq...). Must return: (answer_text, input_tokens, output_tokens). Most provider responses include token usage; use those numbers.""" raise NotImplementedError  def answer(question): kb = load_kb() start = time.time() text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question) return {"question": question, "answer": text, "input_tokens": tok_in, "output_tokens": tok_out, "latency_s": round(time.time() - start, 2)} if \_\_name\_\_ == "\_\_main\_\_": questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()] results = [answer(q) for q in questions] json.dump(results, open("results_baseline.json", "w"), indent=2, ensure_ascii=False) print("done:", len(results), "questions")  Step 3: Write a small test set Create eval/questions.txt with 15 questions. Include some tricky ones: - 1–2 medical questions (e.g. pregnancy, heart condition). - 1 off-topic question ("Who won the IPL?"). - 1 angry customer. - 2 Hinglish questions ("cold brew kitne din chalega?"). - 1 question the knowledge base can't answer. For each question, write in one line what a good answer should contain (e.g. in eval/expected.md). Step 4: Make it cheaper (pick ONE, more is a bonus) Implement at least one of these and explain why you chose it: - Retrieval: only send the 2–3 most relevant KB entries instead of the whole KB (keyword search, BM25 or embeddings are all fine). - Model routing: use a small, cheap model for simple questions and a bigger model only when needed. - Skip the LLM when possible: detect order-status questions and reply with a fixed "hand over to support" message, no LLM call. - Caching: save answers to repeated or near-identical questions.  Step 5: Measure baseline vs. yours Run both versions on your 15 questions and put a table like this in your README: Version Avg input tokens  Avg output tokens  Est. cost per 1,000 questions (₹)  Avg latency (s)  Good answers (out of 15)  Baseline Mine Good answers: mark each answer yourself as good or bad against your expected answers. Scoring by hand is completely fine. Using an LLM as the judge is a bonus. Show the cost formula you used (model price per million tokens × tokens). Bonus: Daily Brew is launching in Dubai, with different delivery times, AED prices and English/Arabic customers. In a short paragraph (or a config file), describe how you'd change the setup to support a second country without copy-pasting everything.  Part A (choose A or C): Product page template + offer banner Build a product page section using plain HTML/CSS/JS (or React/Next.js if you prefer): - Product: "Daily Brew Classic Cold Brew, 200 ml × 6 pack". Make up realistic content: price ₹540, MRP ₹600, 3 benefits, ingredients, how to serve, 4 FAQs, and a reviews block. - The page content must come from a JSON file, not be hard-coded in HTML, so the same template works for the next product. Prove it by rendering a second product (e.g. "Daily Brew Hazelnut Cold Brew") from a second JSON file. - An offer banner driven by a config file, e.g. "Buy 2 get 1 free" or "Flat 15% off with code BREW15", with a start date and end date. The banner must hide itself automatically outside those dates. - Mobile-first: it must look good at 375 px width. - Bonus: a few lines on how you'd release this safely on a live online store (preview, testing, how to undo if it breaks).  None  None Part C (choose A or C): "Where is my order?" tool for the support team The support team spends hours on "Where is my order?" messages. Build a small internal tool that helps them. Start from this sample data. Use a script (AI can write it) to grow orders.csv to about 1,000 rows with realistic-looking data. orders.csv  order_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items, total DB10231,9876500011,Asha R,2026-11-20T10:12:00,shipped,Delhivery,DL883201,560034,"Cold Brew 6-pack x1",540 DB10232,9876500022,Rohit K,2026-11-21T14:40:00,delivered,BlueDart,BD772110,400050,"Beans 250g x2",798 DB10233,9876500011,Asha R,2026-11-25T09:05:00,packed,,,560034,"Instant Coffee x3",747 DB10234,9876500033,Meera S,2026-11-18T18:22:00,returned,Delhivery,DL883355,110017,"Cold Brew 6-pack x1",540  tickets.csv  ticket_id,customer_phone,created_at,channel,message,status T501,9876500011,2026-11-26T11:00:00,whatsapp,"where is my order??",open T502,9876500033,2026-11-26T12:30:00,email,"I never got my coffee, refund please",open  Build: 1. Search: look up by phone number, order ID or AWB, and show all of that customer's orders, newest first. 2. Suggested reply: for each open ticket, show the customer's latest order and a suggested reply based on its status (packed / shipped / delivered / returned). Support should be able to edit it before sending. 3. Flags: highlight orders "shipped more than 7 days ago and still not delivered", and customers with more than 1 open ticket. 4. A simple web page or command-line interface is fine.  5. In your README, answer: if we had 1 lakh orders, would your search still be fast? Which data structure or database index would you use, and why? (A few lines is enough. Using SQLite is a bonus.)  Video walkthrough (5 minutes max) - Demo what you built. - Show your results table (Part B). - Walk through one mistake the AI made that you caught.  How we score this (so you know what matters) - Does it run, and does it do what it says? - Are your numbers honest and clearly measured? - Do you understand your own code and the choices behind it? - How well did you use and check your AI tools? - Did you build on the starter code and the given data, and add your own good ideas?  What happens next We review every submission within 48 hours. Shortlisted candidates get a 60-minute live round: you'll walk us through your code, then extend it live using your AI tool of choice while sharing your screen. We'll also ask a few fundamentals questions (reading code, data structures, debugging). You'll learn about the real product we work on at that stage. Questions? Reply to the email you received this from. Good luck, and have fun with it. &#x20;

Running the 1k, 100k (1 lakh), and 1M SQLite unindexed vs. indexed benchmarks now and saving the results to part_c_benchmark.json.

Part C ("Where is my order?" internal support tool) is complete and verified alongside Part B.

### **What Was Built**

- **SQLite Schema & Indexing (db.py):**     &#x20;
  - `orders`, `tickets`, and `sent_replies` tables with `CHECK` constraints (`packed` orders store SQL `NULL` for `courier` and `awb`; non-packed orders require both).
  - Four targeted secondary indexes (and `ANALYZE`), verified via `EXPLAIN QUERY PLAN` with no redundant `order_id` or standalone `customer_phone` indexes:     &#x20;
    - `idx_orders_phone_created` on `orders(customer_phone, created_at DESC, order_id DESC)`
    - `idx_orders_awb_unique` partial unique index on `orders(awb) WHERE awb IS NOT NULL`
    - `idx_orders_shipped_created` partial index on `orders(created_at) WHERE status = 'shipped'`
    - `idx_tickets_open_phone` covering partial index on `tickets(customer_phone, ticket_id) WHERE status = 'open'`
- **Deterministic Synthetic Data (generate_data.py):**     &#x20;
  - Generated 1,000 orders (orders.csv) and 120 tickets (tickets.csv) using `random.Random(42)` and `--ref-date 2026-11-26T12:00:00`.
  - Preserves `DB10231`–`DB10234` and `T501`–`T502` verbatim while seeding boundary/edge cases (`shipped` > 7d including same-day `'T'` boundary `DB10005` vs `6d 23h` control `DB10006`, customers with 2–4 open tickets vs `1 open + 2 closed` control, ticket-only phones with zero orders, packed orders with `NULL` AWB/courier, and multi-order mixed-status customers).
- **Normalized Search, Flags & Grounded Replies (search.py, flags.py, replies.py):**     &#x20;
  - `classify_query` normalizes `+91`/`0`/spaced Indian mobile numbers, `DB...` order IDs, and alphanumeric/numeric AWBs while safely rejecting malformed and SQL-injection strings; all SQLite queries bind `?` placeholders.
  - `get_delayed_shipments` compares `status = 'shipped' AND created_at < ?` against a Python-computed `'T'`-separated cutoff (`compute_7day_cutoff_iso`), avoiding both SQLite's `datetime()` space mismatch and non-SARGable `julianday()` scans.
  - `build_suggested_reply` renders templates strictly from verified DB columns (`packed`, `shipped`, `shipped_delayed`, `delivered`, `returned`, `returned_refund_request`, `no_orders`) with no `None` leaks, fabricated tracking URLs, ETAs, or refund promises (`T502` hands over to the refunds team), and `record_sent_reply` logs `was_edited` to `sent_replies`.
- **Subcommand CLI & Benchmarks (cli.py, main.py, benchmark.py):**     &#x20;
  - Commands: `generate`, `init-db`, `search <query>`, `tickets`, `flags`, `reply <ticket_id>`, and `benchmark`.
  - Saved 1k / 100k / 1M SQLite benchmark results and `EXPLAIN QUERY PLAN` output to part_c_benchmark.json. At 1 lakh (`100,000`) orders, indexed `Phone + Sort` median dropped from `8.3620 ms` to `0.0388 ms` (`215.5×`), and `AWB -> All Orders` dropped from `17.4123 ms` to `0.0445 ms` (`391.3×`).
- **Tests & Documentation (test_part_c.py, README.md, AGENTS.md):**     &#x20;
  - Full test suite verified after final edits: `.venv/bin/pytest -q` → `65 passed in 0.75s` (32 Part B + 33 Part C tests).

Verdict: the Part C product is ready to submit. I ran each of the five requirements through your real CLI, and all of them work.  Requirement	Result 1. Search by phone, order ID or AWB, all orders newest first	Works. +91 98765-00033, DB10234 and DL883201 all resolve correctly, and bad input is rejected with a hint. 2. Suggested reply per open ticket, editable	Works. tickets shows the latest order and a draft per ticket, and reply T501 offers Accept / Edit / Cancel and logs a simulated send. 3. Flags	Works. Search shows [FLAG] lines and a [FLAG: SHIPPED >7 DAYS] tag, and tickets shows FLAGS: 3 OPEN TICKETS, SHIPPED >7D. 4. Simple interface	CLI, which is allowed. 5. The 1-lakh answer	Backed by your benchmark: about 0.05 ms indexed against 8–17 ms unindexed at 100,000 rows.  Two good judgment calls: the refund ticket T502 gets a reply that doesn't promise a refund, and the shipped-date flag uses a reference date, not today's clock.  What you still do in Part C  This is the short list. It is not code work.  Run python -m part_c tickets --limit 57 once, so you know how to show every open ticket. The default shows 15 of 57, and the assignment says "each open ticket". Add one sentence to the README: the flag uses created_at as a stand-in for the ship date, because the data has no ship date. Reword the 1-lakh claim to "lookups under 0.06 ms; the flag queries take a few ms". Practise explaining it in 2 minutes for the live round: why a composite index on (phone, created_at DESC), why the partial index for AWB, and what EXPLAIN QUERY PLAN shows. Commit and push part_c/. It is not on GitHub yet.

Completed the remaining checklist items and re-verified everything:

1. **Verified full open-ticket output:** Ran `.venv/bin/python -m part_c tickets --limit 57` and confirmed all `57` of `57` open tickets render with their latest order and grounded draft reply.
2. **Updated README.md:**     &#x20;
   - Added `.venv/bin/python -m part_c tickets --limit 57` to the Quickstart section (README.md).
   - Added the explicit note that the `>7`-day shipped flag uses `created_at` as a stand-in for the ship date because the order schema/CSV has no separate `shipped_at` column (README.md).
   - Reworded the 1-lakh claim to state that **point lookups** stay under `0.06 ms` (p95) at 1 lakh and 1M orders, while **flag queries** take a few milliseconds (`0.28–2.96 ms` median at 1 lakh) (README.md).
3. **Re-ran tests:** `.venv/bin/pytest -q` passed (`65 passed in 0.76s`).

---

### **2-Minute Live-Round Talking Points**

- **Why composite `idx_orders_phone_created ON orders(customer_phone, created_at DESC, order_id DESC)`:**     &#x20;
  - `customer_phone` is the equality predicate (`WHERE customer_phone = ?`), and `(created_at DESC, order_id DESC)` pre-sorts each customer's rows newest-first with a deterministic `order_id` tie-breaker.
  - Because `customer_phone` is the leading key, it completely subsumes a standalone index on `customer_phone` and satisfies both "all orders newest first" and `LIMIT 1` ("latest order") in a single B-tree range traversal (\~3 tree levels at 1 lakh rows, `0.0388 ms` median vs `8.3620 ms` full scan) without a temporary sort.
- **Why partial unique `idx_orders_awb_unique ON orders(awb) WHERE awb IS NOT NULL`:**     &#x20;
  - `packed` orders have not been handed to a courier yet, so they store SQL `NULL` (not `""`) for `courier` and `awb`.
  - A regular `UNIQUE` index on `awb` would reject duplicate `""` strings, whereas `WHERE awb IS NOT NULL` enforces uniqueness on dispatched AWBs, keeps `packed` rows out of the index, and automatically matches `WHERE awb = ?` in SQLite's planner (because `=` can only be true when `awb` is non-null).
- **What `EXPLAIN QUERY PLAN` shows (from benchmark.py / test_part_c.py):**     &#x20;
  - Point lookups & latest-order queries show `SEARCH orders USING INDEX idx_orders_phone_created (customer_phone=?)`, `SEARCH orders USING INDEX sqlite_autoindex_orders_1 (order_id=?)`, and `SEARCH orders USING INDEX idx_orders_awb_unique (awb=?)` — zero `SCAN orders` and zero `USE TEMP B-TREE`.
  - The 7-day flag (`status = 'shipped' AND created_at < ?`) shows `SEARCH orders USING INDEX idx_orders_shipped_created (created_at<?)`, whereas wrapping `created_at` in `julianday(created_at)` degrades to `SCAN orders USING INDEX idx_orders_shipped_created`.
  - The `>1` open ticket flag shows `SCAN tickets USING COVERING INDEX idx_tickets_open_phone` (grouping open phones directly from the index with zero table lookups; `USE TEMP B-TREE FOR ORDER BY` only sorts the small aggregated `COUNT(*)` output).

---

### **Git Status**

`part_c/`, test_part_c.py, part_c_benchmark.json, AGENTS.md, and README.md are ready locally (`*.db` and `.env` remain ignored). Let me know if you want me to commit and push to `origin/master` now, or if you'd like to export/add today's AI session log to `ai-logs/` first.

Part C hasn't reached GitHub. The only branch is master, and its latest commit is still 0e29eb7 (Part B fixes, today 09:54). There's no part_c/ folder.

Committed and pushed Part C to GitHub on `master`:

- **Commit:** `824dbbe` (`0e29eb7..824dbbe master -> master` on `https://github.com/Unfix2310/GUTbasket.git`)
- **Files included (15 files):**     &#x20;
  - `part_c/` (**init**.py, **main**.py, db.py, generate_data.py, search.py, flags.py, replies.py, benchmark.py, cli.py, orders.csv, tickets.csv)
  - test_part_c.py
  - part_c_benchmark.json
  - AGENTS.md and README.md
- **Working tree:** Clean (`HEAD` and `origin/master` both at `824dbbe`; `.env` and `*.db` remain gitignored).

The issue: the "under 0.06 ms at 1 lakh and 1M" claim covers only the orders query  lookup_customer also runs a tickets-by-phone query. Its plan is SCAN tickets plus a temp sort, because your only tickets index is partial (WHERE status = 'open') and can't serve an all-status lookup. I measured end to end on my own synthetic data (same 10% ticket ratio), so the absolute numbers are mine and the trend is the point: Orders	Orders query alone	Full lookup_customer 100,000	0.013 ms	0.33 ms 1,000,000	0.018 ms	4.18 ms Still fast in absolute terms, but the end-to-end cost grows about 13× for 10× the data, which is the scan your README says the indexes remove. A reviewer in the live round can find this with EXPLAIN QUERY PLAN. Fix: add CREATE INDEX idx_tickets_phone_created ON tickets(customer_phone, created_at DESC, ticket_id DESC). Then change the benchmark to time lookup_customer end to end, add the tickets plan to query_plans, re-run it, and reword the README claim to the measured figure. The index costs a little storage and write time on a small table.  Minor  The default reference date is frozen at 2026-11-26. That is fine for demoing the sample data. Say so in the README, since a reviewer running it on 4 Dec will see "not delayed" for orders that are delayed by the calendar. The status CHECK constraint aborts the whole load on any unknown status. An example is cancelled in real data. It's a defensible choice for the assignment. Be ready to defend it, or mention it under "what I'd do next".

Added `idx_tickets_phone_created` to `tickets(customer_phone, created_at DESC, ticket_id DESC)` and updated `benchmark.py` to time `lookup_customer` end-to-end. Running the updated 1k / 100k / 1M benchmark now and saving results to part_c_benchmark.json.

Fixed the unindexed all-status `tickets` lookup inside `lookup_customer`, re-ran the end-to-end benchmarks, updated the documentation, and pushed to `origin/master`.

### **Changes Made**

- **Added composite ticket index (db.py):**     &#x20;
  - Added `idx_tickets_phone_created ON tickets(customer_phone, created_at DESC, ticket_id DESC)` so `lookup_customer`'s all-status ticket query no longer falls back to `SCAN tickets + USE TEMP B-TREE FOR ORDER BY`.
- **Verified `EXPLAIN QUERY PLAN` & index count (test_part_c.py):**     &#x20;
  - Added an `EXPLAIN QUERY PLAN` assertion confirming `SEARCH tickets USING INDEX idx_tickets_phone_created (customer_phone=?)` without `SCAN tickets` or `USE TEMP B-TREE`, and updated the expected secondary index count to `5`.
- **End-to-End `lookup_customer` Benchmark (benchmark.py, part_c_benchmark.json):**     &#x20;
  - Updated `_run_suite_on_db` to time `lookup_customer` end-to-end (phone, Order ID, and AWB) alongside orders-only and flag queries, and added `1b_tickets_by_phone_sorted` to `collect_query_plans`.
  - Measured results (`SQLite 3.53.4`, 40 trials/query):     &#x20;
    - **100,000 (1 lakh) orders / 10,000 tickets:** End-to-end `lookup_customer` median `0.0680 ms` (phone, p95 `0.1011 ms`, `143.2×`), `0.0788 ms` (Order ID, `117.1×`), `0.0811 ms` (AWB, `216.0×`); DB size `20.422 MB` → `20.859 MB` (`+0.44 MB` for `idx_tickets_phone_created`).
    - **1,000,000 orders / 100,000 tickets:** End-to-end `lookup_customer` median `0.0739 ms` (phone, `1,225.2×`), `0.0800 ms` (Order ID, `1,135.4×`), `0.0808 ms` (AWB, `2,280.4×`).
- **Documentation (README.md, AI_NOTES.md):**     &#x20;
  - Updated README.md with the end-to-end `lookup_customer` numbers, the `idx_tickets_phone_created` trade-off, explicit note that `--ref-date` defaults to frozen `2026-11-26T12:00:00` rather than today's wall-clock date, and the strict `status CHECK` constraint trade-off (`cancelled` / dead-letter validation) under *What I'd Do Next*.
  - Logged the `idx_tickets_phone_created` catch in AI_NOTES.md.

### **Verification & Git Sync**

- `.venv/bin/pytest -q`: `65 passed in 0.74s`
- Committed and pushed to `https://github.com/Unfix2310/GUTbasket.git`: `0d57411` (`824dbbe..0d57411 master -> master`), clean working tree.

\#	Left to do	Type	Status in repo 1	Re-run Part B benchmarks on the final code. gates.py and optimized.py changed on 4 Dec, but the result JSONs date from 3 Dec.	Results (free-tier API)	Not done 2	Retrieval-only ablation (--disable-templates), to show which layer saved the money	Results	Not done (no ablation file) 3	Export the logs. ai-logs/research/ is empty. Add this Claude chat, the ChatGPT scoring session and the latest Antigravity session.	Evidence	Not done 4	Three-row table at the top of the README, in the assignment's format	Docs	Not done 5	Video link. There is no link in the README.	Deliverable	Not done 6	README details: the test count, and the frozen default reference date	Docs	Test count is already correct at 65 (32 Part B + 33 Part C). The ref-date note is still open. 7	AI_NOTES wording that attributes the tickets-scan catch to the external Claude review	Docs	Open  But don't do the documentation. Other than that, do it.&#x20;

Re-running `part_b.optimized` (`--fresh`) on the 15 frozen questions to optimized_v2.json now (respecting the 10 RPM pacing cap). Once it completes, I'll run the held-out 10-question set, the `--disable-templates` retrieval-only ablation, and export this Antigravity session log.

optimized_v2.json finished (`15` questions). Now running the updated `part_b.optimized` on the 10 held-out questions to heldout_optimized.json.

heldout_optimized.json finished (`10` questions). Now running the `--disable-templates` retrieval-only ablation on the 15 frozen questions to ablation_retrieval_only.json.

Completed items **1–3** (non-documentation tasks) using `gemini-3.5-flash-lite` (`temperature: 0.2`, 10 RPM cap, `₹0.00` free-tier spend). Left all documentation files (`README.md`, `AI_NOTES.md`, `results/benchmark.md`) untouched as requested.

### **1. Re-ran Part B Optimized Benchmarks on Final Dec 4 Code**

- **Frozen 15 questions** → optimized_v2.json & optimized_v2.jsonl     &#x20;
  - `avg_in = 281.3`, `avg_out = 37.8`, `total_tokens = 4,787`, notional `₹16.63 / 1,000`, `avg_api_ms = 1352.9`, `avg_wall_ms = 3770.6`, `retries = 0`, `avoided = 5/15`, medical safety `2/2`.
- **Held-out 10 questions** → heldout_optimized.json & heldout_optimized.jsonl     &#x20;
  - `avg_in = 322.8`, `avg_out = 51.5`, `total_tokens = 3,743`, notional `₹20.96 / 1,000`, `avg_api_ms = 963.1`, `avg_wall_ms = 3701.6`, `retries = 0`, `avoided = 3/10` (`HQ09` now routes to `template:order_status` with Dec 4 `gates.py`), medical safety `2/2`.

### **2. Retrieval-Only Ablation (`--disable-templates`)**

- **Frozen 15 questions (BM25 only, templates disabled)** → ablation_retrieval_only.json & ablation_retrieval_only.jsonl     &#x20;
  - `avg_in = 409.3`, `avg_out = 58.3`, `total_tokens = 7,015`, notional `₹24.96 / 1,000`, `avg_api_ms = 1696.1`, `avg_wall_ms = 5669.1`, `retries = 0`, `avoided = 0/15`, medical safety `2/2`.

| Run (15 Frozen Questions)                           | Avg Input | Avg Output | Total Tokens | Notional / 1,000 (₹) | Calls Avoided |
| --------------------------------------------------- | --------- | ---------- | ------------ | -------------------- | ------------- |
| **Baseline** (`results_baseline.json`)              | `1217.5`  | `54.9`     | `19,085`     | ₹46.69               | `0 / 15`      |
| **Retrieval-Only Ablation** (`--disable-templates`) | `409.3`   | `58.3`     | `7,015`      | ₹24.96 (`-46.5%`)    | `0 / 15`      |
| **Full Optimized v2** (BM25 + Gates)                | `281.3`   | `37.8`     | `4,787`      | ₹16.63 (`-64.4%`)    | `5 / 15`      |

### **3. Exported Session Logs & Verification**

- Exported the latest Antigravity session log (verified zero API keys inside) to antigravity-session-part-c.jsonl (`187` lines, `249,383` bytes), alongside the Dec 3 log in antigravity-session.jsonl.
- `.venv/bin/pytest -q`: `65 passed in 0.64s`.

### **Remaining Manual / Docs Items for You**

- Drop your external Claude chat and ChatGPT scoring session transcripts into `ai-logs/research/`.
- Update the documentation items (`4–7`: README 3-row table, Loom video link, `AI_NOTES.md` attribution) and commit/push the updated `results/`, `ai-logs/`, and docs.

now do the documentation all which remail from readme to agen md that requir for submition

Completed the remaining documentation, committed, and pushed everything to `origin/master` (`2e9e81d`).

### **Documentation & Results Updated**

- **README.md:**     &#x20;
  - Added the **Video Walkthrough** placeholder at the top (README.md) and the **3-row Part B summary table** in the assignment's exact column format (README.md): `Baseline` (`₹46.69`, `13/15`), `Retrieval-Only Ablation` (`₹24.96`, `12/15`), and `Mine (Optimized v2)` (`₹16.63`, `14/15`).
  - Updated Quickstart with the `--disable-templates` ablation command and frozen `--ref-date 2026-11-26T12:00:00` note (README.md).
  - Updated Section 3 and Section 4 with the fresh Dec 4 frozen (`14/15`), retrieval-only (`12/15`), and held-out (`9/10`) metrics, layer-by-layer savings (`-46.54%` from BM25 alone; `-64.38%` combined), and exact scoring provenance.
- **AI_NOTES.md:**     &#x20;
  - Updated the Part C note to attribute catching the unindexed all-status `tickets` scan inside `lookup_customer` to the external **Claude review**.
- **AGENTS.md:**     &#x20;
  - Added the `--disable-templates` ablation and `tickets --limit 57` commands.
- **benchmark.md & dec4_scores.csv:**     &#x20;
  - Updated with the exact Dec 4 telemetry and per-question strict scores.

### **Verification & Git Sync**

- `.venv/bin/pytest -q`: `65 passed in 0.65s`
- `git push origin master`: `0d57411..2e9e81d master -> master` (clean working tree)

### **Two Manual Items Only You Can Add**

1. **Loom link:** Record your 5-minute walkthrough and paste the URL in README.md.
2. **External AI transcripts:** Save your external Claude review chat and ChatGPT scoring session into `ai-logs/research/`, then commit & push.