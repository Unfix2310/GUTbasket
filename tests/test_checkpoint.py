"""Offline tests for fingerprint-verified JSONL checkpointing and crash recovery."""

from __future__ import annotations

import json
from pathlib import Path

from part_b.llm.base import LLMError, LLMResult
from part_b.optimized import BrewBuddyOptimized, run_benchmark


class CrashingThenRecoveringAdapter:
    """Fails on a chosen question on first run, then succeeds on restart."""

    def __init__(self, fail_on_substring: str | None = None) -> None:
        self.fail_on_substring = fail_on_substring
        self.calls: list[str] = []

    def call(self, system: str, user: str, *, model: str, temperature: float = 0.2) -> LLMResult:
        self.calls.append(user)
        if self.fail_on_substring and self.fail_on_substring in user:
            raise LLMError("429 PerDay quota hit", permanent=True, status_code=429)
        return LLMResult(
            text=f"Answer for: {user}",
            input_tokens=150,
            visible_output_tokens=20,
            reasoning_tokens=0,
            billable_output_tokens=20,
            api_latency_ms=50.0,
            wall_latency_ms=50.0,
            retry_count=0,
            rate_limit_wait_ms=0.0,
            fallback_used=False,
            provider="gemini",
            model=model,
        )


def test_jsonl_checkpoint_saves_progress_and_skips_done_questions_on_restart(tmp_path: Path):
    q_file = tmp_path / "questions.txt"
    q_file.write_text(
        "How do I make cold brew at home using ground coffee?\n"
        "How should I store my coffee beans after opening the pack?\n"
        "How much caffeine is in one 200 ml bottle of Daily Brew cold brew vs instant coffee?\n",
        encoding="utf-8",
    )
    out_file = tmp_path / "optimized.json"
    ckpt_file = tmp_path / "optimized.jsonl"

    failing_adapter = CrashingThenRecoveringAdapter(fail_on_substring="store my coffee beans")
    bot1 = BrewBuddyOptimized(light_adapter=failing_adapter, heavy_adapter=failing_adapter)
    try:
        run_benchmark(
            questions_path=q_file,
            output_path=out_file,
            checkpoint_path=ckpt_file,
            bot=bot1,
        )
        assert False, "Expected crash on second question"
    except LLMError:
        pass

    lines = ckpt_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["question"] == "How do I make cold brew at home using ground coffee?"

    recovering_adapter = CrashingThenRecoveringAdapter(fail_on_substring=None)
    bot2 = BrewBuddyOptimized(light_adapter=recovering_adapter, heavy_adapter=recovering_adapter)
    results = run_benchmark(
        questions_path=q_file,
        output_path=out_file,
        checkpoint_path=ckpt_file,
        bot=bot2,
    )

    assert len(results) == 3
    assert len(recovering_adapter.calls) == 2
    assert results[0]["question"] == "How do I make cold brew at home using ground coffee?"
    assert out_file.exists()


def test_optimized_checkpoint_never_reuses_different_model_kb_or_eval(tmp_path: Path):
    kb_dir = tmp_path / "kb"
    kb_dir.mkdir()
    kb_file = kb_dir / "kb-001.txt"
    kb_file.write_text("id: kb-001\ntopic: storage\ntext: Store beans airtight.\n", encoding="utf-8")

    q_file = tmp_path / "questions.txt"
    q_file.write_text("How do I store coffee beans?\n", encoding="utf-8")
    out_file = tmp_path / "optimized.json"
    ckpt_file = tmp_path / "optimized.jsonl"

    adapter1 = CrashingThenRecoveringAdapter()
    bot1 = BrewBuddyOptimized(light_adapter=adapter1, heavy_adapter=adapter1)
    run_benchmark(
        questions_path=q_file,
        output_path=out_file,
        checkpoint_path=ckpt_file,
        bot=bot1,
        kb_glob=str(kb_dir / "*"),
    )
    assert len(adapter1.calls) == 1

    # 1. Changing KB must invalidate checkpoint reuse
    kb_file.write_text("id: kb-001\ntopic: storage\ntext: Store beans airtight for 4 weeks.\n", encoding="utf-8")
    adapter2 = CrashingThenRecoveringAdapter()
    bot2 = BrewBuddyOptimized(light_adapter=adapter2, heavy_adapter=adapter2)
    run_benchmark(
        questions_path=q_file,
        output_path=out_file,
        checkpoint_path=ckpt_file,
        bot=bot2,
        kb_glob=str(kb_dir / "*"),
    )
    assert len(adapter2.calls) == 1

    # 2. Changing model must invalidate checkpoint reuse
    adapter3 = CrashingThenRecoveringAdapter()
    bot3 = BrewBuddyOptimized(light_adapter=adapter3, heavy_adapter=adapter3, force_model="other-model")
    run_benchmark(
        questions_path=q_file,
        output_path=out_file,
        checkpoint_path=ckpt_file,
        force_model="other-model",
        bot=bot3,
        kb_glob=str(kb_dir / "*"),
    )
    assert len(adapter3.calls) == 1

    # 3. Changing eval dataset must invalidate checkpoint reuse
    q_file.write_text(
        "How do I store coffee beans?\nHow do I make cold brew at home?\n",
        encoding="utf-8",
    )
    adapter4 = CrashingThenRecoveringAdapter()
    bot4 = BrewBuddyOptimized(light_adapter=adapter4, heavy_adapter=adapter4)
    run_benchmark(
        questions_path=q_file,
        output_path=out_file,
        checkpoint_path=ckpt_file,
        bot=bot4,
        kb_glob=str(kb_dir / "*"),
    )
    assert len(adapter4.calls) == 2


def test_baseline_jsonl_checkpoint_saves_progress_resumes_and_checks_fingerprint(tmp_path: Path, monkeypatch):
    import baseline

    kb_dir = tmp_path / "kb"
    kb_dir.mkdir()
    kb_file = kb_dir / "kb-001.txt"
    kb_file.write_text("id: kb-001\ntopic: storage\ntext: Store beans.\n", encoding="utf-8")

    q_file = tmp_path / "questions.txt"
    q_file.write_text("Q1\nQ2\nQ3\n", encoding="utf-8")
    ckpt_file = tmp_path / "baseline.jsonl"
    out_file = tmp_path / "results_baseline.json"
    mirror_file = tmp_path / "results_mirror.json"

    calls: list[str] = []

    def fail_on_q2(question: str):
        calls.append(question)
        if question == "Q2":
            raise LLMError("429 PerDay exhausted", permanent=True, status_code=429)
        return {
            "question": question,
            "answer": f"A:{question}",
            "provider": "gemini",
            "model": "gemini-3.5-flash-lite",
            "input_tokens": 500,
            "output_tokens": 20,
            "api_latency_ms": 120.0,
            "wall_latency_ms": 120.0,
            "rate_limit_wait_ms": 0.0,
            "retry_count": 0,
            "latency_s": 0.12,
        }

    monkeypatch.setattr(baseline, "answer", fail_on_q2)
    try:
        baseline.run_baseline(
            questions_path=q_file,
            checkpoint_path=ckpt_file,
            output_path=out_file,
            mirror_path=mirror_file,
            kb_glob=str(kb_dir / "*"),
        )
        assert False, "Expected LLMError on Q2"
    except LLMError:
        pass

    assert len(ckpt_file.read_text(encoding="utf-8").splitlines()) == 1
    assert calls == ["Q1", "Q2"]

    resume_calls: list[str] = []

    def succeed_remaining(question: str):
        resume_calls.append(question)
        return {
            "question": question,
            "answer": f"A:{question}",
            "provider": "gemini",
            "model": "gemini-3.5-flash-lite",
            "input_tokens": 500,
            "output_tokens": 20,
            "api_latency_ms": 120.0,
            "wall_latency_ms": 120.0,
            "rate_limit_wait_ms": 0.0,
            "retry_count": 0,
            "latency_s": 0.12,
        }

    monkeypatch.setattr(baseline, "answer", succeed_remaining)
    results = baseline.run_baseline(
        questions_path=q_file,
        checkpoint_path=ckpt_file,
        output_path=out_file,
        mirror_path=mirror_file,
        kb_glob=str(kb_dir / "*"),
    )

    assert resume_calls == ["Q2", "Q3"]
    assert [r["question"] for r in results] == ["Q1", "Q2", "Q3"]

    # Changing baseline model must ignore old checkpoint and re-run all 3
    monkeypatch.setattr(baseline, "_BASELINE_MODEL", "different-model")
    rerun_calls: list[str] = []

    def succeed_new_model(question: str):
        rerun_calls.append(question)
        return {
            "question": question,
            "answer": f"B:{question}",
            "provider": "gemini",
            "model": "different-model",
            "input_tokens": 500,
            "output_tokens": 20,
            "api_latency_ms": 120.0,
            "wall_latency_ms": 120.0,
            "rate_limit_wait_ms": 0.0,
            "retry_count": 0,
            "latency_s": 0.12,
        }

    monkeypatch.setattr(baseline, "answer", succeed_new_model)
    baseline.run_baseline(
        questions_path=q_file,
        checkpoint_path=ckpt_file,
        output_path=out_file,
        mirror_path=mirror_file,
        kb_glob=str(kb_dir / "*"),
    )
    assert rerun_calls == ["Q1", "Q2", "Q3"]


def test_cli_defaults_unchanged_and_custom_flags_isolated(tmp_path: Path, monkeypatch):
    import inspect
    import sys
    import baseline
    from part_b import optimized

    # 1. Verify baseline.py CLI defaults
    b_args = baseline.build_parser().parse_args([])
    assert b_args.questions == "eval/questions.txt"
    assert b_args.output == "results_baseline.json"

    b_sig = inspect.signature(baseline.run_baseline)
    assert b_sig.parameters["questions_path"].default == "eval/questions.txt"
    assert b_sig.parameters["checkpoint_path"].default == "results/baseline.jsonl"
    assert b_sig.parameters["output_path"].default == "results_baseline.json"
    assert b_sig.parameters["mirror_path"].default == "results/baseline.json"

    # 2. Verify part_b.optimized CLI defaults
    o_sig = inspect.signature(optimized.run_benchmark)
    assert o_sig.parameters["questions_path"].default == "eval/questions.txt"
    assert o_sig.parameters["output_path"].default == "results/optimized_v2.json"

    captured_opt = {}

    def fake_run_benchmark(**kwargs):
        captured_opt.update(kwargs)
        return []

    monkeypatch.setattr(optimized, "run_benchmark", fake_run_benchmark)
    monkeypatch.setattr(sys, "argv", ["part_b.optimized"])
    optimized.main()
    assert captured_opt["questions_path"] == "eval/questions.txt"
    assert captured_opt["output_path"] == "results/optimized_v2.json"

    # 3. Verify custom --questions / --output on baseline.py routes cleanly without touching default files
    captured_base = {}

    def fake_run_baseline(**kwargs):
        captured_base.update(kwargs)
        return []

    monkeypatch.setattr(baseline, "run_baseline", fake_run_baseline)
    custom_q = str(tmp_path / "heldout_questions.txt")
    custom_out = str(tmp_path / "heldout_baseline.json")
    baseline.main(["--questions", custom_q, "--output", custom_out])
    assert captured_base["questions_path"] == custom_q
    assert captured_base["output_path"] == custom_out
    assert captured_base["checkpoint_path"] == str(tmp_path / "heldout_baseline.jsonl")
    assert captured_base["mirror_path"] is None
