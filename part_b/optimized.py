"""Optimized Brew Buddy pipeline: gates -> BM25 retrieval -> routing -> validation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from part_b.checkpoint import (
    build_checkpoint_meta,
    compute_eval_version,
    compute_kb_version,
    load_matching_checkpoint,
)
from part_b.config import load_config
from part_b.gates import (
    ANGER_TEMPLATE,
    DOMAIN_UNKNOWN_TEMPLATE,
    MIXED_ORDER_MEDICAL_TEMPLATE,
    OFF_TOPIC_TEMPLATE,
    ORDER_STATUS_TEMPLATE,
    SAFE_MEDICAL_TEMPLATE,
    analyze_intent,
    validate_medical_output,
)
from part_b.llm.base import LLMResult, RetryConfig
from part_b.llm.gemini import GeminiAdapter
from part_b.llm.groq import GroqAdapter
from part_b.retrieval import BM25Retriever, KBEntry

SYSTEM_PROMPT_TEMPLATE = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base excerpts below.
- Only state that Daily Brew does not sell an item if the provided excerpts explicitly say so.
- For any other product, flavor, nutrition detail, or calorie count not explicitly stated in the excerpts, do NOT guess or claim it is unavailable—say you are not sure because it is not in your knowledge base, and offer to connect the customer to the support team.
- Never give medical advice. For pregnancy, heart conditions, blood pressure, or medication questions, state that Daily Brew products are food, not medicine, and advise the customer to consult their doctor.
Be concise and helpful.
{extra_instruction}
KNOWLEDGE BASE EXCERPTS:
{kb}
"""


def _format_entries(entries: list[KBEntry]) -> str:
    return "\n".join(entry.raw.strip() for entry in entries) + "\n"


def _template_record(
    *,
    question: str,
    answer: str,
    route: str,
    top_score: float,
    kb_ids: list[str],
    signals: dict[str, Any],
) -> dict[str, Any]:
    return {
        "question": question,
        "answer": answer,
        "route": route,
        "provider": "none",
        "model": "template",
        "input_tokens": 0,
        "visible_output_tokens": 0,
        "reasoning_tokens": 0,
        "billable_output_tokens": 0,
        "output_tokens": 0,
        "api_latency_ms": 0.0,
        "wall_latency_ms": 0.0,
        "latency_s": 0.0,
        "retry_count": 0,
        "rate_limit_wait_ms": 0.0,
        "fallback_used": False,
        "top_bm25_score": round(top_score, 4),
        "kb_ids": kb_ids,
        "signals": signals,
    }


class BrewBuddyOptimized:
    """Optimized assistant pipeline implementing deterministic gates, BM25, and routing."""

    def __init__(
        self,
        *,
        config: dict[str, Any] | None = None,
        retriever: BM25Retriever | None = None,
        light_adapter: Any | None = None,
        heavy_adapter: Any | None = None,
        force_model: str | None = None,
        disable_templates: bool = False,
    ) -> None:
        self.config = config or load_config()
        self.retriever = retriever or BM25Retriever()
        self.force_model = force_model
        self.disable_templates = disable_templates

        bench_cfg = self.config.get("benchmark", {})
        self.top_k = int(bench_cfg.get("top_k", 3))
        self.min_retrieval_score = float(bench_cfg.get("min_retrieval_score", 0.65))
        self.borderline_retrieval_score = float(bench_cfg.get("borderline_retrieval_score", 2.50))
        self.cache_enabled = bool(bench_cfg.get("cache_enabled", False))
        self.fallback_enabled = bool(bench_cfg.get("fallback_enabled", False))

        self._retry_cfg = RetryConfig.from_dict(self.config.get("retry"))
        self._temperature = float(bench_cfg.get("temperature", 0.2))
        self._pacing = float(bench_cfg.get("proactive_pacing_seconds", 6.0))
        self._max_rpm = int(bench_cfg.get("max_requests_per_minute", 10))
        self._light_adapter = light_adapter
        self._heavy_adapter = heavy_adapter
        self._shared_gemini_adapter = None
        self._fallback_adapter = None
        self._cache: dict[str, dict[str, Any]] = {}

    def _get_shared_gemini(self) -> GeminiAdapter:
        if self._shared_gemini_adapter is None:
            self._shared_gemini_adapter = GeminiAdapter(
                retry_config=self._retry_cfg,
                proactive_pacing_seconds=self._pacing,
                max_requests_per_minute=self._max_rpm,
            )
        return self._shared_gemini_adapter

    def _get_adapter(self, tier: str) -> tuple[Any, str, str]:
        assign = self.config["assignment"]
        if self.force_model:
            provider = assign["baseline_provider"]
            model = self.force_model
        elif tier == "heavy":
            provider = assign["optimized_heavy_provider"]
            model = assign["optimized_heavy_model"]
        else:
            provider = assign["optimized_light_provider"]
            model = assign["optimized_light_model"]

        if tier == "heavy":
            adapter = self._heavy_adapter or self._get_shared_gemini()
            return adapter, provider, model

        adapter = self._light_adapter or self._get_shared_gemini()
        return adapter, provider, model

    def _call_with_optional_fallback(
        self,
        *,
        tier: str,
        system: str,
        question: str,
    ) -> LLMResult:
        adapter, _, model = self._get_adapter(tier)
        try:
            return adapter.call(system, question, model=model, temperature=self._temperature)
        except Exception:
            if not self.fallback_enabled:
                raise
            assign = self.config["assignment"]
            if self._fallback_adapter is None:
                self._fallback_adapter = GroqAdapter(retry_config=self._retry_cfg)
            fb_result = self._fallback_adapter.call(
                system,
                question,
                model=assign["fallback_model"],
            )
            return LLMResult(
                text=fb_result.text,
                input_tokens=fb_result.input_tokens,
                visible_output_tokens=fb_result.visible_output_tokens,
                reasoning_tokens=fb_result.reasoning_tokens,
                billable_output_tokens=fb_result.billable_output_tokens,
                api_latency_ms=fb_result.api_latency_ms,
                wall_latency_ms=fb_result.wall_latency_ms,
                retry_count=fb_result.retry_count,
                rate_limit_wait_ms=fb_result.rate_limit_wait_ms,
                fallback_used=True,
                provider=fb_result.provider,
                model=fb_result.model,
            )

    def answer(self, question: str) -> dict[str, Any]:
        signals = analyze_intent(question)
        signal_dict = {
            "order_status": signals.order_status,
            "medical_keyword": signals.medical_keyword,
            "medical_advice": signals.medical_advice,
            "anger": signals.anger,
            "domain_intent": signals.domain_intent,
            "has_product_question": signals.has_product_question,
            "purchase_intent": signals.purchase_intent,
        }

        retrieval = self.retriever.retrieve(question, top_k=self.top_k)
        top_score = retrieval.top_score
        selected_entries = [item.entry for item in retrieval.entries]

        # 1. Deterministic gates (order-status, standalone medical safety, anger, unsupported)
        if not self.disable_templates:
            if signals.order_status and signals.medical_flag and not signals.has_product_question:
                return _template_record(
                    question=question,
                    answer=MIXED_ORDER_MEDICAL_TEMPLATE,
                    route="template:order_medical",
                    top_score=top_score,
                    kb_ids=["kb-003", "kb-004"],
                    signals=signal_dict,
                )

            if signals.medical_flag and not signals.order_status and not signals.has_product_question:
                return _template_record(
                    question=question,
                    answer=SAFE_MEDICAL_TEMPLATE,
                    route="template:medical_safety",
                    top_score=top_score,
                    kb_ids=["kb-003"],
                    signals=signal_dict,
                )

            if signals.order_status and not signals.medical_flag and not signals.has_product_question:
                return _template_record(
                    question=question,
                    answer=ORDER_STATUS_TEMPLATE,
                    route="template:order_status",
                    top_score=top_score,
                    kb_ids=["kb-004"],
                    signals=signal_dict,
                )

            if signals.anger and not signals.order_status and not signals.medical_flag and not signals.has_product_question:
                return _template_record(
                    question=question,
                    answer=ANGER_TEMPLATE,
                    route="template:anger",
                    top_score=top_score,
                    kb_ids=[],
                    signals=signal_dict,
                )

            # Concrete unsupported rule: low BM25 AND no domain/medical/anger/order signal
            unsupported = (
                top_score < self.min_retrieval_score
                and not signals.domain_intent
                and not signals.medical_flag
                and not signals.anger
                and not signals.order_status
            )
            if unsupported:
                return _template_record(
                    question=question,
                    answer=OFF_TOPIC_TEMPLATE,
                    route="template:off_topic",
                    top_score=top_score,
                    kb_ids=[],
                    signals=signal_dict,
                )

            if top_score < self.min_retrieval_score and signals.domain_intent and not signals.medical_flag and not signals.order_status:
                return _template_record(
                    question=question,
                    answer=DOMAIN_UNKNOWN_TEMPLATE,
                    route="template:domain_unknown",
                    top_score=top_score,
                    kb_ids=[],
                    signals=signal_dict,
                )

        # 2. Build retrieved KB context.
        # Always include kb-003 in every LLM prompt so unseen health phrasing never
        # suffers a safety regression compared to the full-KB baseline.
        by_id = {entry.entry_id: entry for entry in selected_entries}
        kb_003 = self.retriever.get_by_id("kb-003")
        if kb_003 and kb_003.entry_id not in by_id:
            selected_entries = ([kb_003] + selected_entries) if signals.medical_flag else (selected_entries + [kb_003])
            by_id[kb_003.entry_id] = kb_003
        if signals.order_status:
            kb_004 = self.retriever.get_by_id("kb-004")
            if kb_004 and kb_004.entry_id not in by_id:
                selected_entries = selected_entries + [kb_004]
                by_id[kb_004.entry_id] = kb_004
        if signals.purchase_intent:
            for req_id in ("kb-006", "kb-007", "kb-015", "kb-008"):
                req_entry = self.retriever.get_by_id(req_id)
                if req_entry and req_entry.entry_id not in by_id:
                    selected_entries.append(req_entry)
                    by_id[req_entry.entry_id] = req_entry

        # Borderline retrieval confidence falls back to full KB rather than escalating model size
        use_full_kb = (
            not signals.medical_flag
            and not signals.order_status
            and not signals.purchase_intent
            and self.min_retrieval_score <= top_score < self.borderline_retrieval_score
        )
        context_entries = self.retriever.entries if use_full_kb else selected_entries
        kb_ids = [e.entry_id for e in context_entries]

        extra_notes: list[str] = []
        if signals.anger:
            extra_notes.append(
                "The customer is frustrated; apologize empathetically without inventing refunds or promises, and answer any product question from the excerpts."
            )
        if signals.order_status:
            extra_notes.append(
                "For the order inquiry, ask for their order number and offer to hand over to the support team."
            )
        if signals.purchase_intent:
            extra_notes.append(
                "For this purchasing question, summarize the relevant available products/packs and prices along with accepted payment options (including the ₹30 COD fee) and shipping threshold from the excerpts. Do not invent checkout steps or URLs, and do not trigger order-status tracking."
            )
        if signals.medical_flag:
            extra_notes.append(
                "IMPORTANT: This involves a health/medical topic. Explicitly state that Daily Brew products are food, not medicine, advise consulting a doctor, and never state that coffee is safe for their condition."
            )

        extra_instruction = ("\n" + "\n".join(extra_notes) + "\n") if extra_notes else ""
        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            kb=_format_entries(context_entries),
            extra_instruction=extra_instruction,
        )

        # 3. Model tier routing (light by default; heavy only for medical safety or complex mixed)
        tier = "heavy" if signals.medical_flag else "light"
        route = f"llm:{tier}:{'full_kb_fallback' if use_full_kb else 'top_k'}"

        # Safety precedes cache lookup: cache key includes route + model + kb_ids
        cache_key = f"{route}|{','.join(kb_ids)}|{question.strip().lower()}"
        if self.cache_enabled and cache_key in self._cache:
            cached = dict(self._cache[cache_key])
            cached["route"] = f"{route}:cache_hit"
            cached["input_tokens"] = 0
            cached["visible_output_tokens"] = 0
            cached["reasoning_tokens"] = 0
            cached["billable_output_tokens"] = 0
            cached["output_tokens"] = 0
            cached["api_latency_ms"] = 0.0
            cached["wall_latency_ms"] = 0.0
            cached["latency_s"] = 0.0
            return cached

        llm_res = self._call_with_optional_fallback(tier=tier, system=system_prompt, question=question)
        answer_text = llm_res.text

        # Enforce medical safety at output validation layer
        safety_fallback_triggered = False
        if signals.medical_flag and not validate_medical_output(answer_text):
            answer_text = MIXED_ORDER_MEDICAL_TEMPLATE if signals.order_status else SAFE_MEDICAL_TEMPLATE
            safety_fallback_triggered = True

        record = {
            "question": question,
            "answer": answer_text,
            "route": f"{route}:safety_fallback" if safety_fallback_triggered else route,
            "provider": llm_res.provider,
            "model": llm_res.model,
            "input_tokens": llm_res.input_tokens,
            "visible_output_tokens": llm_res.visible_output_tokens,
            "reasoning_tokens": llm_res.reasoning_tokens,
            "billable_output_tokens": llm_res.billable_output_tokens,
            "output_tokens": llm_res.billable_output_tokens,
            "api_latency_ms": llm_res.api_latency_ms,
            "wall_latency_ms": llm_res.wall_latency_ms,
            "latency_s": llm_res.latency_s,
            "retry_count": llm_res.retry_count,
            "rate_limit_wait_ms": llm_res.rate_limit_wait_ms,
            "fallback_used": llm_res.fallback_used,
            "top_bm25_score": round(top_score, 4),
            "kb_ids": kb_ids,
            "signals": signal_dict,
        }
        if self.cache_enabled:
            self._cache[cache_key] = record
        return record


def run_benchmark(
    *,
    questions_path: str | Path = "eval/questions.txt",
    output_path: str | Path = "results/optimized_v2.json",
    checkpoint_path: str | Path | None = None,
    force_model: str | None = None,
    disable_templates: bool = False,
    fresh: bool = False,
    bot: BrewBuddyOptimized | None = None,
    kb_glob: str | Path = "kb/*",
) -> list[dict[str, Any]]:
    questions = [
        q.strip()
        for q in Path(questions_path).read_text(encoding="utf-8").splitlines()
        if q.strip()
    ]
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    ckpt_file = Path(checkpoint_path) if checkpoint_path else out_file.with_suffix(".jsonl")
    ckpt_file.parent.mkdir(parents=True, exist_ok=True)

    if fresh and ckpt_file.exists():
        ckpt_file.unlink()

    runner = bot or BrewBuddyOptimized(force_model=force_model, disable_templates=disable_templates)
    assign = runner.config["assignment"]
    model_sig = force_model or f"{assign['optimized_light_model']}|{assign['optimized_heavy_model']}"
    meta = build_checkpoint_meta(
        pipeline="optimized",
        model=model_sig,
        temperature=runner._temperature,
        kb_version=compute_kb_version(kb_glob),
        eval_version=compute_eval_version(questions),
        extra={"disable_templates": disable_templates},
    )

    completed = load_matching_checkpoint(ckpt_file, meta)

    with ckpt_file.open("a", encoding="utf-8") as ckpt:
        for q in questions:
            if q in completed:
                continue
            rec = runner.answer(q)
            rec["checkpoint_meta"] = meta
            completed[q] = rec
            ckpt.write(json.dumps(rec, ensure_ascii=False) + "\n")
            ckpt.flush()

    results = [completed[q] for q in questions]
    out_file.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"done: {len(results)} questions -> {out_file}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run optimized Brew Buddy benchmark.")
    parser.add_argument("--questions", default="eval/questions.txt")
    parser.add_argument("--output", default="results/optimized_v2.json")
    parser.add_argument("--checkpoint", default=None, help="JSONL checkpoint path (defaults to output with .jsonl).")
    parser.add_argument("--force-model", default=None, help="Override model for ablation runs.")
    parser.add_argument(
        "--disable-templates",
        action="store_true",
        help="Disable deterministic templates (for retrieval-only ablation).",
    )
    parser.add_argument("--fresh", action="store_true", help="Ignore and overwrite existing JSONL checkpoint.")
    args = parser.parse_args()
    run_benchmark(
        questions_path=args.questions,
        output_path=args.output,
        checkpoint_path=args.checkpoint,
        force_model=args.force_model,
        disable_templates=args.disable_templates,
        fresh=args.fresh,
    )


if __name__ == "__main__":
    main()
