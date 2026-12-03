"""Notional USD/INR cost calculation from published list prices."""

from __future__ import annotations

from typing import Any

from part_b.config import load_config


def calculate_cost_usd(
    *,
    provider: str,
    model: str,
    input_tokens: int,
    billable_output_tokens: int,
    config: dict[str, Any] | None = None,
) -> float:
    """Compute notional USD cost for a single call using published list rates."""
    if input_tokens == 0 and billable_output_tokens == 0:
        return 0.0
    cfg = config or load_config()
    rates = cfg["pricing_usd_per_million"][provider][model]
    in_cost = (input_tokens / 1_000_000.0) * float(rates["input"])
    out_cost = (billable_output_tokens / 1_000_000.0) * float(rates["output"])
    return in_cost + out_cost


def calculate_cost_inr_per_1000(
    *,
    provider: str,
    model: str,
    avg_input_tokens: float,
    avg_billable_output_tokens: float,
    config: dict[str, Any] | None = None,
) -> float:
    """Compute notional INR cost per 1,000 queries from average token counts."""
    cfg = config or load_config()
    usd_per_1000 = 1000.0 * calculate_cost_usd(
        provider=provider,
        model=model,
        input_tokens=avg_input_tokens,  # type: ignore[arg-type]
        billable_output_tokens=avg_billable_output_tokens,  # type: ignore[arg-type]
        config=cfg,
    )
    fx_rate = float(cfg["currency"]["usd_to_inr"])
    return round(usd_per_1000 * fx_rate, 2)


def calculate_batch_notional_inr_per_1000(
    records: list[dict[str, Any]],
    *,
    default_provider: str,
    default_model: str,
    config: dict[str, Any] | None = None,
) -> float:
    """Compute notional INR cost per 1,000 queries across mixed-route results."""
    if not records:
        return 0.0
    cfg = config or load_config()
    fx_rate = float(cfg["currency"]["usd_to_inr"])
    total_usd = 0.0
    for rec in records:
        in_tok = int(rec.get("input_tokens", 0))
        out_tok = int(rec.get("billable_output_tokens", rec.get("output_tokens", 0)))
        if in_tok == 0 and out_tok == 0:
            continue
        provider = rec.get("provider") or default_provider
        model = rec.get("model") or default_model
        total_usd += calculate_cost_usd(
            provider=provider,
            model=model,
            input_tokens=in_tok,
            billable_output_tokens=out_tok,
            config=cfg,
        )
    avg_usd = total_usd / len(records)
    return round(avg_usd * 1000.0 * fx_rate, 2)
