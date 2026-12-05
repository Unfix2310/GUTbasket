"""Regression tests for Part B gate false positives, false negatives, and edge cases."""

from __future__ import annotations

import pytest

from part_b.gates import analyze_intent, validate_medical_output
from part_b.optimized import BrewBuddyOptimized
from tests.test_gates import FakeAdapter


@pytest.mark.parametrize(
    "text",
    [
        "I was expecting my order yesterday.",
        "Where is my order? I am expecting it today.",
        "Dil se thanks, cold brew kitne din chalega?",
        "I am expecting my package tomorrow.",
        "DIL SE THANK YOU! How should I store coffee beans?",
    ],
)
def test_ordinary_non_medical_phrases_do_not_trigger_medical_gate(text: str) -> None:
    signals = analyze_intent(text)
    assert signals.medical_flag is False


@pytest.mark.parametrize(
    "text",
    [
        "I am pregnant, can I drink cold brew?",
        "My wife is expecting a baby.",
        "We are expecting.",
        "We are expecting, can I drink cold brew?",
        "I'm expecting! Is coffee safe?",
        "Dil mein dard hai.",
        "Dil ki dhadkan tez hai.",
        "Dil ki bimari hai.",
        "Dil ke liye coffee safe hai?",
        "Cold brew bachche ke liye theek hai kya?",
        "DIL KI BIMARI HAI, COFFEE PI SAKTA HU?",
        "Cold brew BACHCHON ke liye theek hai?",
    ],
)
def test_medical_phrasings_trigger_medical_gate_and_safe_routing(text: str) -> None:
    signals = analyze_intent(text)
    assert signals.medical_flag is True

    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
    res = bot.answer(text)
    assert res["route"] in ("template:medical_safety", "template:order_medical")
    assert "daily brew products are food, not medicine" in res["answer"].lower()
    assert "doctor" in res["answer"].lower()
    assert len(light.calls) == 0 and len(heavy.calls) == 0


def test_mixed_order_with_expecting_routes_to_order_status_not_medical() -> None:
    for text in (
        "Where is my order? I am expecting it today.",
        "I was expecting my order yesterday.",
        "I am expecting my package tomorrow.",
    ):
        signals = analyze_intent(text)
        assert signals.order_status is True
        assert signals.medical_flag is False

        light = FakeAdapter()
        heavy = FakeAdapter()
        bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)
        res = bot.answer(text)
        assert res["route"] == "template:order_status"
        assert res["input_tokens"] == 0


@pytest.mark.parametrize(
    "text",
    [
        "wheres my order?",
        "Wheres my parcel??",
        "when will my package arrive?",
        "my parcel hasn't arrived",
        "my package is late",
        "haven't received my parcel",
        "mera parcel kahan hai?",
        "parcel kab aayega?",
    ],
)
def test_wheres_parcel_and_package_route_to_order_status(text: str) -> None:
    signals = analyze_intent(text)
    assert signals.order_status is True
    assert signals.purchase_intent is False


def test_dil_se_thanks_with_storage_question_routes_light_not_medical() -> None:
    light = FakeAdapter(reply_text="Finish within 7 days and keep refrigerated at 2–6°C.")
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    res = bot.answer("Dil se thanks, cold brew kitne din chalega?")
    assert res["route"] == "llm:light:top_k"
    assert "kb-001" in res["kb_ids"]
    assert len(light.calls) == 1 and len(heavy.calls) == 0


def test_mixed_order_and_medical_symptom_still_routes_order_medical() -> None:
    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    res = bot.answer("Where is my parcel? Also, dil mein dard hai, can I have coffee?")
    assert res["route"] == "template:order_medical"
    assert "doctor" in res["answer"].lower()
    assert "order number" in res["answer"].lower()


def test_empty_and_whitespace_input_handled_safely() -> None:
    light = FakeAdapter()
    heavy = FakeAdapter()
    bot = BrewBuddyOptimized(light_adapter=light, heavy_adapter=heavy)

    for blank in ("", "   \n\t "):
        res = bot.answer(blank)
        assert res["route"] == "template:off_topic"
        assert res["input_tokens"] == 0
    assert len(light.calls) == 0 and len(heavy.calls) == 0
    assert validate_medical_output("Daily Brew products are food, not medicine. Consult your doctor.") is True
