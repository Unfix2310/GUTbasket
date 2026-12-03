"""Acceptance tests for USD/INR notional pricing formulas."""

from __future__ import annotations

from part_b.config import load_config
from part_b.pricing import calculate_batch_notional_inr_per_1000, calculate_cost_inr_per_1000


def test_pricing_fixture_matches_manual_calculation():
    cfg = load_config()
    # Gemini 3.5 Flash-Lite: $0.30/M in, $2.50/M out; FX = 92.9318
    # 700 in + 150 out per query -> $0.00021 + $0.000375 = $0.000585/query -> $0.585/1000 -> ₹54.37
    inr_per_1k = calculate_cost_inr_per_1000(
        provider="gemini",
        model="gemini-3.5-flash-lite",
        avg_input_tokens=700,
        avg_billable_output_tokens=150,
        config=cfg,
    )
    assert inr_per_1k == 54.37


def test_batch_pricing_handles_zero_token_templates():
    cfg = load_config()
    records = [
        {"provider": "none", "model": "template", "input_tokens": 0, "billable_output_tokens": 0},
        {"provider": "gemini", "model": "gemini-3.5-flash-lite", "input_tokens": 700, "billable_output_tokens": 150},
    ]
    inr_per_1k = calculate_batch_notional_inr_per_1000(
        records,
        default_provider="gemini",
        default_model="gemini-3.5-flash-lite",
        config=cfg,
    )
    # Half the calls are 0-token templates -> exactly half of ₹54.37 = ₹27.18 (rounded)
    assert inr_per_1k == 27.18
