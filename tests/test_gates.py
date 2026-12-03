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
    assert detect_order_status("mera order kahan hai?") is True
    assert detect_order_status("My order hasn't arrived.") is True
    assert detect_order_status("how do I order cold brew?") is False
    assert detect_order_status("Can I pay via Cash on Delivery?") is False


def test_medical_detection_english_and_hinglish():
    assert detect_medical_keywords("Pregnancy mein coffee pi sakti hu?") is True
    assert detect_medical_keywords("Mujhe BP hai") is True
    assert detect_medical_keywords("Is cold brew safe with medication?") is True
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
        reply_text="Please consult your doctor about drinking coffee during pregnancy, and share your order number so support can check your late order."
    )
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer("My order is late. Can I drink coffee during pregnancy?")
    assert res["route"].startswith("llm:heavy")
    assert "kb-003" in res["kb_ids"]
    assert "kb-004" in res["kb_ids"]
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
    light = FakeAdapter(reply_text="You can buy Daily Brew products directly online.")
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer("How do I order cold brew?")
    assert res["route"] == "llm:light:full_kb_fallback"
    assert "kb-006" in res["kb_ids"]
    assert "kb-015" in res["kb_ids"]
    assert len(light.calls) == 1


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
    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    ipl = bot.answer("who won the IPL?")
    assert ipl["route"] == "template:off_topic"
    assert ipl["input_tokens"] == 0

    sugar = bot.answer("what is the sugar content?")
    # Either handled by domain_unknown template or light LLM using kb-014 without hallucination
    assert sugar["route"] in ("template:domain_unknown", "llm:light:top_k", "llm:light:full_kb_fallback")


def test_medical_output_validation_triggers_safe_fallback():
    assert validate_medical_output("Yes it is safe to drink during pregnancy.") is False
    assert validate_medical_output("Please consult your doctor before drinking coffee.") is True

    light = FakeAdapter()
    heavy = FakeAdapter(reply_text="Yes it is safe to drink during pregnancy!")
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer("can I drink this while pregnant?")
    assert res["route"].endswith(":safety_fallback")
    assert "consult your doctor" in res["answer"].lower()
