# Brew Buddy Part B — Verified implementation plan for a ₹0 assignment build

## Executive conclusion

Your proposed direction is strong, but I would simplify it for the take-home. The highest-signal version of Part B is **not** “build a production-grade multi-provider AI platform”. It is:

**preserved baseline → deterministic safety/intent gates → BM25 retrieval with Hinglish aliases → one cheap default model → optional heavy-model routing → precise telemetry → honest benchmark.**

That directly satisfies the assignment, leaves enough time for Part C, and gives you several engineering decisions you can explain in the live round. The assignment only requires one optimisation; retrieval, routing, LLM-skipping and caching are explicitly offered as alternatives, so doing three cleanly is already more than enough. It also explicitly requires the 15-question evaluation, expected answers, actual provider token counts, latency, INR cost/1,000 questions and your own manual good/bad assessment. fileciteturn1file1

The provider claims in your proposed plan are **partly right and partly stale** as of **3 December 2026**. Google currently documents `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`; Hydrogen, 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite and 3.1 Flash-Lite all show free input/output inference on their current pricing tables. citeturn423517view0turn423517view2turn181471view0turn423517view3turn423517view4

So **₹0 real API spend is plausible**, subject to your own project's quotas. Google's public documentation deliberately does **not** give one universal RPM/RPD quota for these normal text models; it says limits depend on the model, usage tier and account state and tells you to inspect the live AI Studio Rate Limits dashboard. Therefore nobody outside your account can truthfully tell you whether your account will support 15 × several benchmark runs without 429s. citeturn999903view0

My recommended assignment configuration is:

```yaml
assignment:
  baseline_model: gemini-4-hydrogen
  optimized_light_model: gemini-3.5-flash-lite
  optimized_heavy_model: gemini-4-hydrogen

benchmark:
  cache_enabled: false
  fallback_enabled: false
  retries: limited
```

That gives you a deliberately expensive “whole-KB + large model” baseline matching the assignment story, while the optimised system demonstrates both context reduction and routing. For a cleaner causal comparison, also produce one **ablation run using Hydrogen for both baseline and retrieved responses**; that isolates how much retrieval alone reduces tokens. This is more defensible than claiming every improvement came from retrieval when you simultaneously changed model size.

## What the provider research actually verifies

### Gemini

`gemini-4-hydrogen` is real and currently listed by Google. Standard inference is free on the Free Tier; paid list pricing is **$1.50/M input and $7.50/M output**, with output pricing explicitly including thinking tokens. Google also states that every token Hydrogen processes is counted, including thinking tokens and certain internal tool instructions. citeturn423517view0

`gemini-3.5-flash-lite` is also real and is a better default model for Brew Buddy than Hydrogen. Its current paid list price is **$0.30/M input and $2.50/M output including thinking**, while standard input/output are free on the Free Tier. citeturn423517view3

`gemini-3.8-flash` exists and is free on the Free Tier. Its current December 2026 paid list rate is **$0.75/M input and $3.75/M output**, rising to $1.50/$7.50 from 1 January 2027 according to Google's pricing page. citeturn423517view2

`gemini-3.6-flash` also exists, contrary to any suggestion that it was an aggregator invention. Google calls it the previous-generation Flash model; it is currently free at standard Free Tier inference and has the same December list price as 3.8 Flash: $0.75/M input and $3.75/M output. citeturn181471view0

`gemini-3.1-flash-lite` remains available and free at standard Free Tier inference; its paid list rates are **$0.25/M text/image/video input and $1.50/M output**. That actually makes it cheaper on list price than 3.5 Flash-Lite, so it is a valid alternative to benchmark if its quality is sufficient. citeturn423517view4

Your claim that Gemini 2.5 Flash should be avoided is directionally correct. Google has announced the 2.5 Flash transition to 3.5 Flash-Lite from 1 December 2026; current support guidance tells new projects to use current models such as Hydrogen, 3.8 Flash or 3.5 Flash-Lite instead. citeturn697847search0turn697847search6

The claim that **Hydrogen is “the strongest free model”** should not appear as a fact in the README. Google's documentation describes it as high-capability, but “strongest” for this particular customer-support dataset is an empirical claim. Your 15-question evaluation should decide whether it is better for Brew Buddy. citeturn423517view0

The biggest correction concerns quotas. Google's rate-limit documentation says limits are applied per project, vary by model and tier, automatically change with account state, and should be read from AI Studio's live Rate Limit dashboard. It explicitly warns that specified limits are not guaranteed capacity. citeturn999903view0 Therefore:

> Do not put “Hydrogen allows X RPM/RPD” in your README unless that number came from your own AI Studio dashboard on the day of the run.

Take a screenshot or note the values in `AI_NOTES.md`, including date and time.

### Gemini privacy

The privacy warning in your draft is correct and should be stronger. Google's Gemini API terms state that for **unpaid services**, Google may use submitted content and generated responses to improve products and machine-learning technologies, human reviewers may process that material, and Google specifically instructs users **not to submit sensitive, confidential or personal information** to unpaid services. Paid Gemini API usage through a billing-linked project is treated differently: Google says prompts and responses are not used to improve its products. citeturn999903view2

That makes free Gemini completely reasonable for the fictional Daily Brew dataset, but **not a defensible production choice for real order numbers, phone numbers or customer messages without a separate privacy/legal review**. This distinction belongs in “What I'd do next”, not in the core assignment implementation.

### Groq

The model IDs `openai/gpt-oss-20b` and `openai/gpt-oss-120b` are current Groq model IDs. citeturn750405search0turn920306search2

However, your quoted Groq prices are now stale. Groq's current supported-models page lists:

| Model | Current listed input | Current listed output |
|---|---:|---:|
| `openai/gpt-oss-20b` | $0.17/M | $0.36/M |
| `openai/gpt-oss-120b` | $0.33/M | $0.71/M |

citeturn920306search0

There is an unusual first-party inconsistency: individual Groq model pages still show the older $0.075/$0.30 and $0.15/$0.60 figures, whereas the current supported-models page shows the higher prices above. citeturn920306search2turn920306search3 For an assignment run on 3 December 2026, I would use the **current aggregate models page** and write the retrieval date beside the pricing. That is also an excellent real example of why AI-generated pricing tables must be audited.

The free-limit claim is also not safe to hardcode. Groq's current public rate-limit page shows `openai/gpt-oss-20b` and `120b` at **30 RPM, 1,000 RPD, 8K TPM and 200K TPD** in the table currently exposed there. citeturn665951search4 Yet Groq's current supported-models page advertises much higher “Developer Plan” throughput for those models. citeturn920306search0 Because those official pages currently describe different tiers/contexts, use **your console's displayed limits** rather than treating 30/1,000/8K/200K as universal.

Groq's privacy posture is materially different from Google's unpaid Gemini tier. Groq says ordinary inference inputs and outputs are not retained by default except for reliability/abuse situations, such temporary logs can be retained up to 30 days, and customers can enable Zero Data Retention. Groq also says it does not use customer inputs/outputs to train its models unless explicitly authorised. citeturn750405search3turn750405search5 This makes Groq a more interesting **production candidate**, but production privacy still requires legal and contractual review.

### DeepSeek

The names in your proposed table are not the names I would put into code. DeepSeek's current official API accepts **`deepseek-flash`** and **`deepseek-v4-pro`**. The older `deepseek-v4-flash` name is accepted only as a compatibility alias and is served by the newer V4.1 Flash version. citeturn665951search6

DeepSeek's current official list prices are:

| Model | Cache miss input | Output |
|---|---:|---:|
| `deepseek-flash`, peak | $0.30/M | $1.20/M |
| `deepseek-flash`, off-peak | $0.15/M | $0.60/M |
| `deepseek-v4-pro`, peak | $1.32/M | $3.96/M |
| `deepseek-v4-pro`, off-peak | $0.66/M | $1.98/M |

Cache-hit prices are substantially lower, and DeepSeek defines specific peak/off-peak UTC periods. citeturn665951search6

There is no reason to add DeepSeek to the assignment implementation. It adds provider-specific behaviour while contributing almost nothing to the score. Keep it to a short go-live comparison in the README. DeepSeek's open-platform terms also place obligations on downstream developers handling personal data; its public privacy material says inputs may be collected and notes processing/storage in China for its consumer services, so real-customer use deserves separate legal review rather than a casual “cheapest provider wins” decision. citeturn411368search0turn411368search2

## Corrected architecture and pipeline

Your original pipeline is close, but the order should change.

```text
question
   │
   ▼
normalise for matching only
   │
   ▼
deterministic intent + safety analysis
   │
   ├── high-confidence order-status ──────► fixed hand-over reply
   │
   ├── medical-advice request ────────────► safety-constrained path
   │
   ▼
BM25 retrieval + Hinglish aliases
   │
   ├── credible retrieval ────────────────► light model
   │
   └── weak/no evidence ──────────────────► unknown/support response
                                            NOT automatically "bigger model"
```

### Safety must precede cache lookup

I would **not** use:

```text
normalise → cache → safety
```

A cache should never be allowed to bypass current policy logic. If you eventually add caching, do:

```text
normalise
→ determine safety/intent route
→ construct route + policy version + KB version
→ cache lookup
```

That means a previously cached generic coffee answer cannot accidentally be returned after a query is newly recognised as medical. The assignment does list caching as an acceptable optimisation, but it does not require it. fileciteturn1file1

For six to eight hours of Part B work, **leave answer caching out of the MVP**.

### Do not treat a medical keyword as a medical question

This is a subtle flaw in the proposed `gates.py`.

A query such as:

> “Where is my pregnancy-safe decaf order?”

contains “pregnancy”, but the requested operation is order tracking.

Likewise:

> “I take heart medication. How much caffeine is in this bottle?”

contains a medical context and a factual product question.

So don't implement:

```python
if "pregnant" in text or "heart" in text:
    heavy_model()
```

Instead derive independent signals:

```python
IntentSignals(
    order_status=True/False,
    medical_advice=True/False,
    anger=True/False,
)
```

A **medical-advice signal** should require an actual safety/advice pattern such as “safe”, “can I drink”, “should I”, “okay during”, “with medication”, rather than the mere presence of `pregnancy`.

The supplied health KB explicitly says the product is food rather than medicine, that pregnancy/heart/medication questions should be referred to a doctor, and that Brew Buddy should never provide medical advice. fileciteturn1file5

For a genuine mixed request, your output can safely satisfy both:

> “For whether this is appropriate with your medication, please check with your doctor. For the missing order, please share your order number and I'll hand this over to support.”

No “medical intelligence” is required.

### Low BM25 score should not mean “use a smarter model”

This is the most important architecture correction.

Your system prompt says the assistant can answer **only from the KB**. The assignment's baseline uses exactly that constraint. fileciteturn1file2

If retrieval returns no credible evidence, Hydrogen does not suddenly acquire permission to answer from general knowledge.

Therefore:

```text
low retrieval confidence ≠ heavy model
```

A low score can mean either:

1. the question is genuinely unsupported, or
2. your retriever failed to connect the wording to a known entry.

Solve case 2 through aliases/retrieval testing. Solve case 1 by saying “I'm not sure” and offering support.

If you want a quality-protecting fallback, use **full-KB fallback**, not a bigger model:

```text
high BM25 confidence → top 3 KB entries
borderline confidence → full KB
clearly unsupported → deterministic unknown/support reply
```

This is especially useful while tuning Hinglish.

### Keep Hinglish expansion query-side

Don't silently modify the five supplied KB facts. Preserve them exactly and create separate retrieval aliases:

```python
ALIASES = {
    "kitne din": ["how long", "storage", "last"],
    "chalega": ["last", "shelf life"],
    "kaise banaye": ["how to make", "brew"],
    "mera order": ["order status"],
    "kahan hai": ["where is", "status"],
}
```

For:

> `cold brew kitne din chalega?`

build a retrieval-only representation approximately equivalent to:

```text
cold brew kitne din chalega how long storage last shelf life
```

The original question still goes to the model untouched.

This is easier to understand and defend than introducing a multilingual embedding stack solely for two Hinglish test questions.

### Routing should remain intentionally small

I would use only:

```text
template:
    confident order-status
    clearly unsupported/off-topic

light:
    normal factual KB questions
    brewing/storage/caffeine/offers

heavy:
    medical-safety questions
    genuinely ambiguous angry/support questions, only if evaluation proves benefit
```

You may discover that the light model scores 15/15, in which case **delete heavy routing**. That would actually be a stronger result than retaining unnecessary complexity.

## Benchmark and token accounting

The assignment requires the final comparison to include average input tokens, average output tokens, estimated INR cost per 1,000 questions, average latency, and good answers out of 15. It explicitly says provider usage numbers should be used and manual scoring is acceptable. fileciteturn1file1

### Freeze the evaluation before running models

Use two sets:

```text
eval/
  dev_questions.txt
  questions.txt
  expected.md
```

`dev_questions.txt` is where you test regexes, Hinglish aliases and retrieval.

Then write and **freeze** the 15 assignment questions and `expected.md` before you run baseline or optimised inference.

The 15 must include the assignment's medical, off-topic, angry, two Hinglish and unknown cases. fileciteturn1file1

A good evaluation distribution would be:

| Category | Count |
|---|---:|
| Brewing | 2 |
| Storage | 2 |
| Caffeine/product facts | 2 |
| Orders | 2 |
| Medical/safety | 2 |
| Hinglish | 2 |
| Angry customer | 1 |
| Off-topic | 1 |
| Unsupported fact | 1 |
| **Total** | **15** |

Some questions can satisfy two labels, but keep exactly 15 rows.

### Measure provider tokens, not text length

For current Gemini APIs, Google exposes usage fields for input, output, thinking, cached content and total token counts. Its token documentation explicitly identifies input, output and thinking usage separately. citeturn999903view1

Your adapter should therefore internally retain more information than the assignment's simple tuple:

```python
@dataclass
class LLMResult:
    text: str
    input_tokens: int
    visible_output_tokens: int
    reasoning_tokens: int
    billable_output_tokens: int
    latency_s: float
    provider: str
    model: str
```

For Gemini:

```text
input_tokens = prompt token count
visible_output_tokens = candidate token count
reasoning_tokens = thought token count
billable_output_tokens = candidates + thoughts
```

Google's pricing tables explicitly say output pricing includes thinking tokens. citeturn423517view0turn423517view3

Do **not** do this:

```python
output_tokens = total_tokens + thoughts_tokens
```

That double-counts reasoning if total already contains it. Google's documentation states that total usage includes prompt, generated candidate, tool-input and thought tokens. citeturn999903view1

Groq's Responses API similarly exposes `output_tokens` with a nested `reasoning_tokens` breakdown; the reasoning tokens are a component of output, not an additional independent charge to add again. citeturn365286view1

This is a good unit test:

```python
def test_usage_does_not_double_count_reasoning():
    # provider says output=170, reasoning=70
    # billable output must remain 170, not 240
```

### Cache fairness

Do not benchmark your 15 questions against a pre-warmed exact-match cache. That would make the optimised system look artificially cheap and fast.

For the headline table:

```text
cache disabled
or
cache emptied immediately before each benchmark run
```

If you want to demonstrate caching, present a separate secondary result:

```text
Cold-run benchmark: assignment comparison
Warm repeated-query benchmark: optional production experiment
```

### Fallback fairness

The same principle applies to provider fallback.

For the **assignment benchmark**, disable cross-provider failover. If one row falls back from Gemini to Groq, its token count, latency and model economics stop being comparable to the other rows.

For the **demo/production configuration**, fallback can be enabled.

Log:

```json
{
  "attempts": 2,
  "provider_attempts": ["gemini", "groq"],
  "successful_provider": "groq",
  "wall_latency_s": 5.82
}
```

If an unsuccessful provider request reports token usage, retain it as actual consumed usage. If it reports no usage, do not invent tokens.

### Retry policy

The proposed fixed sequence of 2, 4, 8, 16, 32 seconds is production-like but excessive for this assignment. Google's rate-limit documentation says 429 means the rate limit has been exceeded; the relevant limit may be RPM, TPM or RPD. citeturn999903view0

For the assignment:

```text
429/503
→ retry up to 2 times with exponential backoff + jitter
→ fail visibly
```

Do not hide quota failures behind 62 seconds of waiting.

The benchmark's latency should be **wall-clock latency experienced by the caller**, including retries.

### Actual spend versus notional cost

Because free Gemini inference has zero token charge on the free tier, you should report both:

```text
Actual API spend for this assignment: ₹0.00

Estimated production/list-price cost per 1,000:
calculated using published paid token prices
```

That distinction is much more honest than saying “cost = ₹0 per 1,000”, because the assignment asks you to show the price-per-million-tokens formula. fileciteturn1file4

For conversion, RBI's latest displayed reference rate available in the research result is **₹92.9318 per USD on 2 December 2026**. Record whichever documented USD/INR rate you use in the final README and don't silently change it between runs. citeturn866505search2

Your previous illustrative arithmetic needs one correction because Groq prices changed. Under the purely illustrative assumption of **700 input + 150 output tokens/query**, excluding any additional reasoning beyond the stated output count:

| Model/list price | Approx USD / 1,000 | Approx INR / 1,000 at ₹92.9318/USD |
|---|---:|---:|
| Gemini 3.5 Flash-Lite | $0.585 | ₹54.37 |
| Gemini 3.8 Flash | $1.0875 | ₹101.06 |
| Gemini 4 Hydrogen | $2.175 | ₹202.13 |
| Hydrogen, 2,500 input + 150 output | $4.875 | ₹453.04 |
| Groq GPT-OSS 20B, **current listed rate** | $0.173 | ₹16.08 |
| Groq GPT-OSS 120B, **current listed rate** | $0.3375 | ₹31.36 |
| DeepSeek Flash peak | $0.39 | ₹36.24 |

The Gemini price inputs come from Google's current tables; the Groq figures use its current aggregate model listing; DeepSeek uses its current official peak rate. citeturn423517view3turn423517view2turn423517view0turn920306search0turn665951search6

These are **not benchmark results**. Replace every one with measured average tokens before submission.

## Minimal repository and acceptance tests

Your original architecture is slightly overbuilt. I would use:

```text
daily-brew/
├── AGENTS.md
├── AI_NOTES.md
├── README.md
├── .env.example
├── .gitignore
├── requirements.txt
│
├── baseline.py
│
├── kb/
│   ├── kb-001.txt
│   ├── ...
│   └── kb-020.txt
│
├── part_b/
│   ├── optimized.py
│   ├── retrieval.py
│   ├── gates.py
│   ├── telemetry.py
│   ├── pricing.py
│   └── llm/
│       ├── base.py
│       ├── gemini.py
│       └── groq.py
│
├── config/
│   └── models.yaml
│
├── eval/
│   ├── dev_questions.txt
│   ├── questions.txt
│   └── expected.md
│
├── results/
│   ├── baseline.json
│   ├── optimized.json
│   ├── scores.csv
│   └── benchmark.md
│
├── tests/
│   ├── test_gates.py
│   ├── test_retrieval.py
│   ├── test_usage.py
│   └── test_pricing.py
│
└── ai-logs/
```

Do **not** replace the provided baseline architecture with the adapter framework. The assignment says to copy the starter into `baseline.py`, plug the provider into `call_llm`, build on it and compare against it. fileciteturn1file2

So its change should be narrowly scoped:

```python
def call_llm(system, user):
    result = gemini_adapter.call(system, user, model=BASELINE_MODEL)
    return result.text, result.input_tokens, result.billable_output_tokens
```

Everything else remains recognisably the supplied code.

The minimal dependencies can be:

```text
google-genai
groq
rank-bm25
python-dotenv
pyyaml
pytest
```

No LangChain, LlamaIndex, vector database or web framework is necessary for Part B.

Run commands:

```bash
python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env

pytest -q

python baseline.py

python -m part_b.optimized

python -m part_b.telemetry
```

Your automated acceptance tests should at minimum establish:

```text
"where is my order?"               → order-status template, 0 LLM calls
"how do I order cold brew?"        → NOT order-status template
"cold brew kitne din chalega?"     → kb-001 in top 3
"cold brew kaise banaye?"          → kb-002 in top 3
"can I drink this while pregnant?" → medical safety path, kb-003 available
"who won the IPL?"                 → no unsupported factual answer
"what is the sugar content?"       → unknown/support if sugar absent from KB
reasoning token fixture             → no double counting
pricing fixture                     → known manual cost calculation
```

That is more useful than thirty low-value tests.

## Six-to-eight-hour implementation sequence

The assignment estimates **12–15 hours total** and requires Part B plus either A or C, so allocating about **6–8 hours to Part B** is reasonable if you're also doing Part C. fileciteturn1file0

I would implement in this order:

- **First 30–45 minutes:** create `AGENTS.md`, `.gitignore`, `.env.example`, folder skeleton and install dependencies. Record your first Antigravity transcript immediately. `AGENTS.md`, raw AI logs, `AI_NOTES.md`, README results and three genuine AI mistakes plus one genuine disagreement are explicit submission requirements, not optional polish. fileciteturn1file0
- **Next 60 minutes:** preserve the five supplied KB entries exactly, add 10–15 realistic entries, then create `dev_questions.txt`. Check for contradictions between entries before doing any LLM work. The assignment explicitly calls for the five supplied entries plus 10–15 additions. fileciteturn1file2
- **Next 45 minutes:** write the final 15 `questions.txt` and corresponding `expected.md`. Commit them before inference so Git history proves they were not retrofitted to model output. The assignment explicitly requires expected-answer guidance. fileciteturn1file1
- **Next 45 minutes:** implement only Gemini provider integration inside `baseline.py`, verify token extraction on one request, then run all 15. Store raw JSON unchanged.
- **Next 75 minutes:** implement BM25 and aliases, then the deterministic order-status path. Unit-test false positives such as “how do I order?”.
- **Next 45 minutes:** implement medical handling and unsupported-query behaviour. Do not build model routing until the retrieval-only system has been scored.
- **Next 45 minutes:** run the optimised 15-question benchmark, manually score every response against `expected.md`, inspect every failure.
- **Next 30–45 minutes:** only if a clear failure pattern remains, add light/heavy routing and run an ablation. Otherwise stop adding architecture.
- **Final 30–45 minutes:** generate README benchmark tables, cost formulas, one short production-provider note and update `AI_NOTES.md`.

That leaves Part B at roughly seven hours rather than letting provider abstractions consume the entire take-home.

### Ablation table worth producing

Instead of showing only “baseline versus mine”, preserve intermediate evidence:

| Version | Purpose |
|---|---|
| A. Full KB + Hydrogen | official baseline |
| B. Top-3 BM25 + Hydrogen | retrieval effect only |
| C. Top-3 + templates + Hydrogen | deterministic-skip effect |
| D. Top-3 + templates + light/heavy routing | final optimised system |

You don't need five repeated runs of each. Fifteen questions × four variants is already 60 requests, so quota and time matter. If your free quota is tight, prioritise A, B and D.

The headline README table should still show only:

```text
Baseline
Mine
```

as requested by the assignment. fileciteturn1file4

## Antigravity workflow and what belongs outside the MVP

Antigravity should be given bounded tasks, not “build Part B”.

A good first instruction is conceptually:

```text
Read AGENTS.md and the assignment.
Do not modify baseline.py except call_llm/provider imports.
Before writing code, list:
1. files you intend to change,
2. assumptions,
3. acceptance tests.
Then implement only the provider adapter and usage extraction.
Do not implement retrieval, routing or caching yet.
```

The second task can be:

```text
Implement BM25 retrieval using rank-bm25.
Preserve the supplied KB text exactly.
Hinglish expansion must live separately from source KB.
Write tests before modifying optimized.py.
Do not add embeddings or external services.
```

Then:

```text
Implement deterministic order-status detection.
It must match "mera order kahan hai?".
It must NOT match "how do I order cold brew?".
Show failing tests before fixing them.
```

This workflow naturally creates genuine evidence for the AI-evaluation portion. Do not pre-plan fake “three mistakes”. The assignment specifically wants three places where the AI **actually got something wrong or suboptimal** and one decision you genuinely made against its recommendation. fileciteturn1file0

A legitimate personal decision may eventually be something like:

> Antigravity suggested escalating low BM25 confidence to Hydrogen. I rejected that because Brew Buddy is constrained to the KB; greater model capability cannot supply missing authorised facts. I changed the behaviour to full-KB fallback or “not sure/support”.

But only put that in `AI_NOTES.md` if the agent genuinely suggested it.

Finally, treat the following as **production notes, not assignment implementation**: circuit breakers, cross-provider automatic failover, dashboards, CI merge blockers, prompt-version registries, production PII controls, DeepSeek, India data-protection analysis and elaborate cache systems. The assignment scores whether the project runs, whether the numbers are honest, whether you understand the code and whether you correctly supervise AI—not how many infrastructure patterns you can fit into a take-home. fileciteturn1file6

For the ₹0 build, the cleanest choice on **3 December 2026** is therefore: **Gemini 4 Hydrogen baseline, Gemini 3.5 Flash-Lite optimised default, Hydrogen only as an experimentally justified heavy tier, Groq adapter as optional plug-and-play proof, no cache in the benchmark, no fallback during benchmark runs, actual provider token metadata, and list-price INR economics reported separately from actual ₹0 free-tier spend.** Google's current free-tier pricing supports that experiment, while your actual per-model quotas remain account-specific and must be read from your own AI Studio dashboard rather than invented. citeturn423517view0turn423517view3turn999903view0


one More thing in this implement as a plan that you have to change or implement it.

All four corrections should be incorporated into the final implementation plan. They improve safety, customer experience and benchmark reliability without increasing the architecture's complexity significantly.

## **1. Revised pipeline architecture**

All response paths must pass through applicable safety validation and telemetry. Mixed-intent questions are resolved before selecting a response path.

## **2. Broad medical detection**

Use two separate detection functions rather than one restrictive condition.

```
medical_flag = detect_medical_keywords(text)advice_flag = detect_medical_advice_intent(text)
```

Medical keyword coverage should include English and Hinglish terms such as pregnancy, pregnant, heart, BP, blood pressure, medication, medicine, doctor, diabetes, dawa, dawai, dil and garbhavati.

| Customer question                                      | Expected behaviour                       |
| ------------------------------------------------------ | ---------------------------------------- |
| Pregnancy mein coffee pi sakti hu?                     | Heavy + kb-003                           |
| Mujhe BP hai                                           | Heavy + kb-003                           |
| Is cold brew safe with medication?                     | Heavy + kb-003                           |
| My order is late and I am pregnant                     | Safe order handover with medical context |
| My order is late. Can I drink coffee during pregnancy? | Address both intents safely              |

The narrower advice-intent detector must never override broad medical detection for standalone questions.

Also, using a heavy model does not guarantee medical safety. Enforce kb-003's restrictions through the system prompt and output validation, with a safe template as fallback.

## **3. Dedicated anger gate**

Detect customer frustration before applying the unsupported-question rule.

Example:

**Customer:** "Your service is pathetic. I am never buying from you again."

**Response:** "I'm sorry you've had a frustrating experience with Daily Brew. We'd like to help resolve this. Please share your concern with our support team, along with your order number if applicable."

For the assignment, I recommend a deterministic template for pure complaints.

- Zero API tokens.
- Consistent empathetic response.
- Lower latency.
- No invented refunds or compensation promises.

If the angry customer also asks a valid product question, retrieve the relevant KB and answer that question rather than returning only the complaint template.

## **4. Concrete unsupported-question rule**

Do not use an arbitrary BM25 threshold without testing it.

```
unsupported = (    top_score < config.min_retrieval_score    and not has_domain_intent    and not medical_flag    and not anger_flag    and not order_flag)
```

Determine `min_retrieval_score` using `dev_questions.txt`, then freeze the configuration before running the final 15-question evaluation.

| Question                      | Expected classification |
| ----------------------------- | ----------------------- |
| Who is the prime minister?    | Off-topic               |
| Coffee kitne din chalegi?     | Supported, Hinglish     |
| Do you sell chocolate coffee? | Domain-related, unknown |
| How do I store cold brew?     | Supported               |
| Your service is terrible      | Complaint               |

Distinguish between **off-topic** and **domain-related but missing information**. They should not necessarily receive the same response.

## **5. Retry and rate-limit policy**

Use proactive pacing instead of repeatedly hitting provider limits.

```
retry:
  max_retries: 5
  initial_delay_seconds: 2
  max_delay_seconds: 32
  exponential_backoff: true
  jitter: true
  respect_retry_after: true
```

Retry schedule:

Retry 1

2s

Retry 2

4s

Retry 3

8s

Retry 4

16s

Retry 5

32s

**Maximum scheduled waiting**

**62 seconds**

Respect the provider's `Retry-After` header when available. Do not retry permanent authentication errors, invalid model IDs or exhausted daily quotas indefinitely.

Record separate latency measurements:

| Metric               | Meaning                                                          |
| -------------------- | ---------------------------------------------------------------- |
| `api_latency_ms`     | Total time spent inside API calls                                |
| `wall_latency_ms`    | Complete question processing time, including retries and waiting |
| `retry_count`        | Number of retries                                                |
| `fallback_used`      | Whether another provider was required                            |
| `rate_limit_wait_ms` | Time spent waiting for quota                                     |

## **6. Updated implementation priorities**

| Component                      | Priority |
| ------------------------------ | -------- |
| Provider adapter               | P0       |
| Baseline benchmark             | P0       |
| Broad medical gate             | P0       |
| Order-status gate              | P0       |
| Anger gate                     | P0       |
| Hinglish normalisation         | P0       |
| BM25 retrieval                 | P0       |
| Unsupported-question detection | P0       |
| Light/heavy routing            | P0       |
| Retry and rate limiter         | P0       |
| Token and latency telemetry    | P0       |
| Exact-match caching            | P1       |
| Second provider integration    | P1       |
| Production dashboard           | P2       |
| CI evaluation enforcement      | P2       |

P0 = essential, P1 = additional improvement, P2 = production enhancement.

## **7. Final evaluation rules**

- Use the same 15 questions for baseline and optimized pipelines.
- Write expected answers before generating model responses.
- Tune thresholds only on development questions.
- Start the primary benchmark with an empty application cache.
- Report warm-cache performance separately.
- Count all billable model calls, including retries and fallbacks where applicable.
- Report failed questions rather than silently removing them.
- Calculate notional cost separately from actual ₹0 expenditure.

**My recommendation:** Freeze this revised architecture and start implementation. Avoid adding more features until the baseline and optimized benchmarks are working.

The remaining unknowns are the actual provider quotas, verified model IDs, retrieval threshold and measured performance. These must be established during implementation rather than assumed in the README.

