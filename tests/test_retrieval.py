"""Acceptance tests for BM25 retrieval and Hinglish query-side expansion."""

from __future__ import annotations

from part_b.retrieval import BM25Retriever


def test_hinglish_storage_retrieves_kb001():
    retriever = BM25Retriever()
    res = retriever.retrieve("cold brew kitne din chalega?", top_k=3)
    ids = [item.entry.entry_id for item in res.entries]
    assert "kb-001" in ids
    assert res.top_score > 0.65


def test_hinglish_brewing_retrieves_kb002():
    retriever = BM25Retriever()
    res = retriever.retrieve("cold brew kaise banaye?", top_k=3)
    ids = [item.entry.entry_id for item in res.entries]
    assert "kb-002" in ids
    assert res.top_score > 0.65


def test_supplied_kb_entries_preserved_verbatim():
    retriever = BM25Retriever()
    kb1 = retriever.get_by_id("kb-001")
    kb3 = retriever.get_by_id("kb-003")
    assert kb1 is not None and "2–6°C" in kb1.text and "7 days" in kb1.text
    assert kb3 is not None and "Daily Brew products are food, not medicine." in kb3.text


def test_off_topic_has_low_bm25_score():
    retriever = BM25Retriever()
    res = retriever.retrieve("who won the IPL?", top_k=3)
    assert res.top_score < 0.65
