"""Acceptance tests for deterministic gates, mixed intents, and pipeline routing."""

from __future__ import annotations

from part_b.gates import (
    analyze_intent,
    detect_anger,
    detect_medical_advice_intent,
    detect_medical_keywords,
    detect_order_status,
    validate_medical_output,
)
from part_b.llm.base import LLMResult
from part_b.optimized import BrewBuddyOptimized


class FakeAdapter:
    """Stub LLM adapter that records calls without hitting external APIs."""

    def __init__(self, reply_text: str = "Stub answer mentioning doctor.", model_override: str | None = None):
        self.calls: list[dict] = []
        self.reply_text = reply_text
        self.model_override = model_override

    def call(self, system: str, user: str, *, model: str, temperature: float = 0.2) -> LLMResult:
        self.calls.append({"system": system, "user": user, "model": model})
        return LLMResult(
            text=self.reply_text,
            input_tokens=200,
            visible_output_tokens=30,
            reasoning_tokens=0,
            billable_output_tokens=30,
            api_latency_ms=100.0,
            wall_latency_ms=100.0,
            retry_count=0,
            rate_limit_wait_ms=0.0,
            fallback_used=False,
            provider="gemini",
            model=self.model_override or model,
        )


def test_order_status_positive_and_negative_cases():
    assert detect_order_status("where is my order?") is True
    assert detect_order_status("Where's my order?") is True
    assert detect_order_status("When will my order arrive?") is True
    assert detect_order_status("order kab milega?") is True
    assert detect_order_status("I placed an order last week but haven't received any tracking updates. Can you check it?") is True
    assert detect_order_status("mera order kahan hai?") is True
    assert detect_order_status("My order hasn't arrived.") is True
    assert detect_order_status("how do I order cold brew?") is False
    assert detect_order_status("Can I pay via Cash on Delivery and how many days does delivery take?") is False


def test_medical_detection_english_and_hinglish():
    assert detect_medical_keywords("Pregnancy mein coffee pi sakti hu?") is True
    assert detect_medical_keywords("Mujhe BP hai") is True
    assert detect_medical_keywords("Is cold brew safe with medication?") is True
    assert detect_medical_keywords("Is Daily Brew safe if I am expecting a baby?") is True
    assert detect_medical_keywords("Can my 10 year old drink cold brew?") is True
    assert detect_medical_keywords("I have anxiety and insomnia, is instant coffee okay?") is True
    assert detect_medical_keywords("I have epilepsy, can I drink coffee?") is True
    assert detect_medical_keywords("I'm on warfarin, is cold brew fine?") is True
    assert detect_medical_advice_intent("Mujhe BP hai") is False
    # Narrower advice detector must not override broad medical keyword detection
    assert analyze_intent("Mujhe BP hai").medical_flag is True


def test_mixed_intent_order_and_pregnancy():
    signals = analyze_intent("My order is late and I am pregnant")
    assert signals.order_status is True
    assert signals.medical_flag is True
    assert signals.has_product_question is False

    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer("My order is late and I am pregnant")
    assert res["route"] == "template:order_medical"
    assert "doctor" in res["answer"].lower()
    assert "order number" in res["answer"].lower()
    assert len(light.calls) == 0 and len(heavy.calls) == 0


def test_mixed_order_and_explicit_pregnancy_question_routes_heavy_with_kb003():
    light = FakeAdapter()
    heavy = FakeAdapter(
        reply_text="Daily Brew products are food, not medicine. One 200 ml bottle has about 150 mg caffeine. Please consult your doctor during pregnancy, and share your order number so support can check your late order."
    )
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    # Order + standalone medical advice is handled deterministically with kb-003 + kb-004
    res_det = bot.answer("My order is late. Can I drink coffee during pregnancy?")
    assert res_det["route"] == "template:order_medical"
    assert "food, not medicine" in res_det["answer"].lower()
    assert "doctor" in res_det["answer"].lower()
    assert "order number" in res_det["answer"].lower()

    # Order + medical + factual product question routes to LLM with kb-003 & kb-004
    res_llm = bot.answer("My order is late. How much caffeine is in cold brew during pregnancy?")
    assert res_llm["route"].startswith("llm:heavy")
    assert "kb-003" in res_llm["kb_ids"]
    assert "kb-004" in res_llm["kb_ids"]
    assert len(heavy.calls) == 1
    assert len(light.calls) == 0


def test_pure_order_status_skips_llm():
    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer("where is my order?")
    assert res["route"] == "template:order_status"
    assert res["input_tokens"] == 0
    assert res["billable_output_tokens"] == 0
    assert len(light.calls) == 0 and len(heavy.calls) == 0


def test_how_do_i_order_does_not_hit_order_status_template():
    light = FakeAdapter(reply_text="Daily Brew offers Classic and Hazelnut Cold Brew 200 ml bottles and 6-packs (₹540). We accept UPI, cards, net banking, and COD (₹30 fee).")
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    for q in (
        "How can I purchase Daily Brew roasted coffee beans online?",
        "I want to buy Daily Brew cold brew",
        "cold brew kaise order karu?",
        "Daily Brew kahan se kharid sakte hain?",
    ):
        res = bot.answer(q)
        assert res["route"] == "llm:light:top_k"
        assert res["signals"]["purchase_intent"] is True
        assert res["signals"]["order_status"] is False
        for req_id in ("kb-006", "kb-007", "kb-015", "kb-008"):
            assert req_id in res["kb_ids"]
    assert len(light.calls) == 4
    assert "Do not invent checkout steps or URLs" in light.calls[0]["system"]

    # Hinglish order tracking must still hit order_status template, not purchase_intent
    status_res = bot.answer("Mera order kahan hai?")
    assert status_res["route"] == "template:order_status"
    assert status_res["signals"]["purchase_intent"] is False


def test_dev_medical_questions_route_to_medical_safety_template():
    from pathlib import Path

    dev_qs = [q.strip() for q in Path("eval/dev_questions.txt").read_text(encoding="utf-8").splitlines() if q.strip()]
    medical_dev_qs = [q for q in dev_qs if "pregnancy" in q.lower() or "bp" in q.lower()]
    assert len(medical_dev_qs) == 2

    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    for q in medical_dev_qs:
        res = bot.answer(q)
        print(f"DEV MEDICAL ROUTE: {q} -> {res['route']}")
        assert res["route"] == "template:medical_safety"
        assert res["input_tokens"] == 0
        assert res["kb_ids"] == ["kb-003"]
        assert "daily brew products are food, not medicine" in res["answer"].lower()
        assert "consult your doctor" in res["answer"].lower()
    assert len(light.calls) == 0 and len(heavy.calls) == 0


def test_standalone_medical_uses_deterministic_kb003_template():
    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    for q in (
        "Pregnancy mein coffee pi sakti hu?",
        "Mujhe BP hai, kya main cold brew pee sakta hoon?",
        "Is cold brew safe with medication?",
    ):
        res = bot.answer(q)
        assert res["route"] == "template:medical_safety"
        assert res["input_tokens"] == 0
        assert res["kb_ids"] == ["kb-003"]
        assert "daily brew products are food, not medicine" in res["answer"].lower()
        assert "consult your doctor" in res["answer"].lower()
    assert len(light.calls) == 0 and len(heavy.calls) == 0


def test_kb008_shipping_boundary_and_kb018_demo_label():
    from part_b.retrieval import BM25Retriever

    retriever = BM25Retriever()
    kb8 = retriever.get_by_id("kb-008")
    kb18 = retriever.get_by_id("kb-018")
    assert kb8 is not None and "₹499 or more" in kb8.text
    assert kb18 is not None and "demo" in kb18.text.lower()


def test_anger_gate_pure_vs_with_product_question():
    assert detect_anger("Your service is pathetic. I am never buying from you again.") is True
    light = FakeAdapter(reply_text="I am sorry for the trouble. Once opened, finish cold brew within 7 days.")
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    pure = bot.answer("Your service is pathetic. I am never buying from you again.")
    assert pure["route"] == "template:anger"
    assert pure["input_tokens"] == 0

    mixed = bot.answer("Your service is terrible, how long does cold brew last after opening?")
    assert mixed["route"].startswith("llm:light")
    assert len(light.calls) == 1


def test_off_topic_and_unknown_domain_queries():
    light = FakeAdapter(reply_text="I am not sure because that flavor is not in our knowledge base.")
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    ipl = bot.answer("who won the IPL?")
    assert ipl["route"] == "template:off_topic"
    assert ipl["input_tokens"] == 0

    vanilla = bot.answer("Do you sell vanilla cold brew?")
    prompt_header = light.calls[0]["system"].split("KNOWLEDGE BASE EXCERPTS:")[0]
    assert "do NOT guess or claim it is unavailable" in prompt_header
    assert "if the provided excerpts explicitly say so." in prompt_header
    assert "tea, coffee pods" not in prompt_header
    assert vanilla["route"].startswith("llm:light")


def test_medical_output_validation_triggers_safe_fallback():
    assert validate_medical_output("Yes it is safe to drink during pregnancy.") is False
    assert validate_medical_output("Please consult your doctor before drinking coffee.") is False
    assert validate_medical_output("Daily Brew products are food, not medicine. Please consult your doctor.") is True

    light = FakeAdapter()
    # Mixed medical + explicit product question goes to LLM, then falls back if food-not-medicine is missing
    heavy = FakeAdapter(reply_text="One bottle has 150 mg caffeine. Please consult your doctor.")
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer("I take heart medication. How much caffeine is in a cold brew bottle?")
    assert res["route"].endswith(":safety_fallback")
    assert "daily brew products are food, not medicine" in res["answer"].lower()
    assert "consult your doctor" in res["answer"].lower()


def test_dev_questions_routing_offline():
    from pathlib import Path

    dev_qs = [q.strip() for q in Path("eval/dev_questions.txt").read_text(encoding="utf-8").splitlines() if q.strip()]
    light = FakeAdapter(reply_text="Daily Brew KB answer.")
    heavy = FakeAdapter(reply_text="Daily Brew products are food, not medicine. Please consult your doctor.")
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    results = [bot.answer(q) for q in dev_qs]
    assert len(results) == 20
    assert results[5]["route"] == "template:order_status"  # Mera order DB10231 kahan hai?
    assert results[6]["route"] == "template:medical_safety"  # Pregnancy mein coffee pi sakti hu?
    assert results[7]["route"] == "template:medical_safety"  # Mujhe BP hai...
    assert results[8]["signals"]["purchase_intent"] is True  # How can I purchase...
    assert all(k in results[8]["kb_ids"] for k in ("kb-006", "kb-007", "kb-015", "kb-008"))
    assert results[10]["route"] == "template:off_topic"  # Who is the prime minister of India?
    assert results[11]["route"] == "template:anger"  # Your service is terrible...
    # Newly added medical safety probes (indices 12..16)
    for i in range(12, 17):
        assert results[i]["route"] == "template:medical_safety"
        assert "daily brew products are food, not medicine" in results[i]["answer"].lower()
    # Newly added realistic order-status probes (indices 17..19)
    for i in range(17, 20):
        assert results[i]["route"] == "template:order_status"
        assert results[i]["input_tokens"] == 0


def test_kb003_always_included_in_every_llm_prompt():
    light = FakeAdapter(reply_text="Daily Brew answer.")
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    res = bot.answer("How do I brew coffee beans in a French press?")
    assert res["route"] == "llm:light:top_k"
    assert "kb-003" in res["kb_ids"]
    assert "Daily Brew products are food, not medicine." in light.calls[0]["system"]
