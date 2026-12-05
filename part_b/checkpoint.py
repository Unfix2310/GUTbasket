"""Fingerprint-verified JSONL checkpoint helpers to prevent stale-result reuse."""

from __future__ import annotations

import glob
import hashlib
import json
from pathlib import Path
from typing import Any


def compute_kb_version(kb_glob: str | Path = "kb/*") -> str:
    """Deterministic SHA-256 prefix over sorted KB filenames and exact contents."""
    hasher = hashlib.sha256()
    for path in sorted(glob.glob(str(kb_glob))):
        p = Path(path)
        if not p.is_file():
            continue
        hasher.update(p.name.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(p.read_bytes())
        hasher.update(b"\x00")
    return hasher.hexdigest()[:16]


def compute_eval_version(questions: list[str]) -> str:
    """Deterministic SHA-256 prefix over ordered evaluation questions."""
    hasher = hashlib.sha256()
    for q in questions:
        hasher.update(q.strip().encode("utf-8"))
        hasher.update(b"\n")
    return hasher.hexdigest()[:16]


def build_checkpoint_meta(
    *,
    pipeline: str,
    model: str,
    temperature: float,
    kb_version: str,
    eval_version: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "pipeline": pipeline,
        "model": model,
        "temperature": float(temperature),
        "kb_version": kb_version,
        "eval_version": eval_version,
    }
    if extra:
        meta.update(extra)
    return meta


def load_matching_checkpoint(
    jsonl_path: str | Path,
    expected_meta: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Load only JSONL records whose `checkpoint_meta` matches `expected_meta`."""
    path = Path(jsonl_path)
    done: dict[str, dict[str, Any]] = {}
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("checkpoint_meta") == expected_meta and "question" in rec:
            done[rec["question"]] = rec
    return done
