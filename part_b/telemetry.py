"""Benchmark aggregation and Markdown report generator."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from part_b.config import load_config
from part_b.pricing import calculate_batch_notional_inr_per_1000


def _load_json(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_scores(scores_csv: Path) -> dict[str, dict[str, int]]:
    """Return {question: {col: val}} from scores_strict.csv or scores.csv if present."""
    if not scores_csv.exists():
        return {}
    mapping: dict[str, dict[str, int]] = {}
    with scores_csv.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            q = row["question"].strip()
            entry: dict[str, int] = {}
            for k, v in row.items():
                if k in ("question_index", "question") or v in (None, ""):
                    continue
                entry[k] = int(v)
            mapping[q] = entry
    return mapping


def _mean_present(records: list[dict[str, Any]], key: str) -> float | None:
    """Average only records where `key` is explicitly present (never substitute wall latency)."""
    vals = [float(r[key]) for r in records if r.get(key) is not None]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 1)


def summarize_run(
    records: list[dict[str, Any]],
    *,
    label: str,
    default_provider: str,
    default_model: str,
    good_count: int | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    n = len(records) or 1
    avg_in = round(sum(int(r.get("input_tokens", 0)) for r in records) / n, 1)
    avg_out = round(
        sum(int(r.get("billable_output_tokens", r.get("output_tokens", 0))) for r in records) / n,
        1,
    )
    avg_reasoning = round(sum(int(r.get("reasoning_tokens", 0)) for r in records) / n, 1)
    avg_latency_s = round(sum(float(r.get("latency_s", 0.0)) for r in records) / n, 2)
    avg_api_ms = _mean_present(records, "api_latency_ms")
    avg_wall_ms = _mean_present(records, "wall_latency_ms")
    total_retries = sum(int(r.get("retry_count", 0)) for r in records)
    total_wait_ms = round(sum(float(r.get("rate_limit_wait_ms", 0.0)) for r in records), 1)
    notional_inr_1k = calculate_batch_notional_inr_per_1000(
        records,
        default_provider=default_provider,
        default_model=default_model,
        config=config,
    )
    return {
        "label": label,
        "count": len(records),
        "avg_input_tokens": avg_in,
        "avg_output_tokens": avg_out,
        "avg_reasoning_tokens": avg_reasoning,
        "notional_inr_per_1000": notional_inr_1k,
        "actual_spend_inr": 0.0,
        "avg_latency_s": avg_latency_s,
        "avg_api_latency_ms": avg_api_ms,
        "avg_wall_latency_ms": avg_wall_ms,
        "total_retries": total_retries,
        "total_wait_ms": total_wait_ms,
        "good_count": good_count,
    }


def generate_benchmark_report(
    *,
    baseline_path: str | Path = "results_baseline.json",
    optimized_path: str | Path = "results/optimized.json",
    optimized_v2_path: str | Path = "results/optimized_v2.json",
    scores_path: str | Path = "results/scores_strict.csv",
    fallback_scores_path: str | Path = "results/scores.csv",
    output_path: str | Path = "results/benchmark.md",
) -> str:
    cfg = load_config()
    assign = cfg["assignment"]
    scores = _load_scores(Path(scores_path)) or _load_scores(Path(fallback_scores_path))

    summaries: list[dict[str, Any]] = []
    b_path = Path(baseline_path)
    if b_path.exists():
        b_recs = _load_json(b_path)
        b_vals = [
            scores[r["question"]].get("baseline_strict_good", scores[r["question"]].get("baseline_good"))
            for r in b_recs
            if r["question"] in scores
        ]
        b_good = sum(v for v in b_vals if v is not None) if b_vals else None
        summaries.append(
            summarize_run(
                b_recs,
                label="Baseline",
                default_provider=assign["baseline_provider"],
                default_model=assign["baseline_model"],
                good_count=b_good,
                config=cfg,
            )
        )

    o_path = Path(optimized_path)
    if o_path.exists():
        o_recs = _load_json(o_path)
        o_vals = [
            scores[r["question"]].get("optimized_v1_strict_good", scores[r["question"]].get("optimized_good"))
            for r in o_recs
            if r["question"] in scores
        ]
        o_good = sum(v for v in o_vals if v is not None) if o_vals else None
        summaries.append(
            summarize_run(
                o_recs,
                label="Mine (v1)",
                default_provider=assign["optimized_light_provider"],
                default_model=assign["optimized_light_model"],
                good_count=o_good,
                config=cfg,
            )
        )

    v2_path = Path(optimized_v2_path)
    if v2_path.exists():
        v2_recs = _load_json(v2_path)
        v2_vals = [
            scores[r["question"]].get("optimized_v2_good")
            for r in v2_recs
            if r["question"] in scores
        ]
        v2_good = sum(v for v in v2_vals if v is not None) if any(v is not None for v in v2_vals) else None
        summaries.append(
            summarize_run(
                v2_recs,
                label="Mine (v2, post-hoc)",
                default_provider=assign["optimized_light_provider"],
                default_model=assign["optimized_light_model"],
                good_count=v2_good,
                config=cfg,
            )
        )

    lines = [
        "# Brew Buddy Benchmark Summary",
        "",
        "- Actual Free-Tier API Spend: **₹0.00**",
        f"- USD/INR Rate: **{cfg['currency']['usd_to_inr']}** ({cfg['currency']['rate_source']}, {cfg['currency']['rate_date']})",
        "",
        "| Version | Avg input tokens | Avg output tokens | Notional cost / 1,000 (₹) | Avg latency (s) | Good answers (out of 15) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        good_str = f"{s['good_count']}/15" if s["good_count"] is not None else "Pending manual score"
        lines.append(
            f"| {s['label']} | {s['avg_input_tokens']} | {s['avg_output_tokens']} | "
            f"₹{s['notional_inr_per_1000']:.2f} | {s['avg_latency_s']} | {good_str} |"
        )

    lines.extend(
        [
            "",
            "## Telemetry Breakdown",
            "",
            "| Version | Avg API latency (ms) | Avg wall latency (ms) | Avg reasoning tokens | Retries | Wait (ms) |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for s in summaries:
        api_ms_str = f"{s['avg_api_latency_ms']}" if s["avg_api_latency_ms"] is not None else "N/A"
        wall_ms_str = f"{s['avg_wall_latency_ms']}" if s["avg_wall_latency_ms"] is not None else "N/A"
        lines.append(
            f"| {s['label']} | {api_ms_str} | {wall_ms_str} | "
            f"{s['avg_reasoning_tokens']} | {s['total_retries']} | {s['total_wait_ms']} |"
        )

    report = "\n".join(lines) + "\n"
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    return report


if __name__ == "__main__":
    generate_benchmark_report()
