# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
import argparse
import glob
import json
import os
from pathlib import Path
import time

from part_b.checkpoint import (
    build_checkpoint_meta,
    compute_eval_version,
    compute_kb_version,
    load_matching_checkpoint,
)
from part_b.config import load_config
from part_b.llm.base import RetryConfig
from part_b.llm.gemini import GeminiAdapter


def load_kb():
    text = ""
    for path in sorted(glob.glob("kb/*")):
        with open(path, encoding="utf-8") as f:
            text += f.read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.
KNOWLEDGE BASE:
{kb}
"""

_CONFIG = load_config()
_BASELINE_MODEL = _CONFIG["assignment"]["baseline_model"]
_BENCHMARK_CFG = _CONFIG.get("benchmark", {})
_TEMPERATURE = float(_BENCHMARK_CFG.get("temperature", 0.2))
_ADAPTER = None
_LAST_RESULT = None


def _get_adapter():
    global _ADAPTER
    if _ADAPTER is None:
        _ADAPTER = GeminiAdapter(
            retry_config=RetryConfig.from_dict(_CONFIG.get("retry")),
            proactive_pacing_seconds=float(_BENCHMARK_CFG.get("proactive_pacing_seconds", 6.0)),
            max_requests_per_minute=int(_BENCHMARK_CFG.get("max_requests_per_minute", 10)),
        )
    return _ADAPTER


def call_llm(system, user):
    """Plug in your provider here (Claude, OpenAI, Gemini, Groq...).
    Must return: (answer_text, input_tokens, output_tokens).
    Most provider responses include token usage; use those numbers."""
    global _LAST_RESULT
    result = _get_adapter().call(system, user, model=_BASELINE_MODEL, temperature=_TEMPERATURE)
    _LAST_RESULT = result
    return result.text, result.input_tokens, result.billable_output_tokens


def answer(question):
    global _LAST_RESULT
    _LAST_RESULT = None
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    wall_ms = round((time.time() - start) * 1000.0, 2)
    last = _LAST_RESULT
    return {
        "question": question,
        "answer": text,
        "provider": last.provider if last is not None else "gemini",
        "model": last.model if last is not None else _BASELINE_MODEL,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "api_latency_ms": last.api_latency_ms if last is not None else None,
        "wall_latency_ms": last.wall_latency_ms if last is not None else wall_ms,
        "rate_limit_wait_ms": last.rate_limit_wait_ms if last is not None else 0.0,
        "retry_count": last.retry_count if last is not None else 0,
        "latency_s": last.latency_s if last is not None else round(wall_ms / 1000.0, 2),
    }


def run_baseline(
    questions_path="eval/questions.txt",
    checkpoint_path="results/baseline.jsonl",
    output_path="results_baseline.json",
    mirror_path="results/baseline.json",
    kb_glob="kb/*",
):
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]

    meta = build_checkpoint_meta(
        pipeline="baseline",
        model=_BASELINE_MODEL,
        temperature=_TEMPERATURE,
        kb_version=compute_kb_version(kb_glob),
        eval_version=compute_eval_version(questions),
    )

    os.makedirs(os.path.dirname(checkpoint_path) or ".", exist_ok=True)
    completed = load_matching_checkpoint(checkpoint_path, meta)

    with open(checkpoint_path, "a", encoding="utf-8") as ckpt:
        for q in questions:
            if q in completed:
                continue
            rec = answer(q)
            rec["checkpoint_meta"] = meta
            completed[q] = rec
            ckpt.write(json.dumps(rec, ensure_ascii=False) + "\n")
            ckpt.flush()

    results = [completed[q] for q in questions]
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    if mirror_path:
        os.makedirs(os.path.dirname(mirror_path) or ".", exist_ok=True)
        with open(mirror_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
    return results


def build_parser():
    parser = argparse.ArgumentParser(description="Run baseline Brew Buddy benchmark.")
    parser.add_argument("--questions", default="eval/questions.txt")
    parser.add_argument("--output", default="results_baseline.json")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.output == "results_baseline.json":
        return run_baseline(questions_path=args.questions)
    custom_ckpt = str(Path(args.output).with_suffix(".jsonl"))
    return run_baseline(
        questions_path=args.questions,
        checkpoint_path=custom_ckpt,
        output_path=args.output,
        mirror_path=None,
    )


if __name__ == "__main__":
    main()
