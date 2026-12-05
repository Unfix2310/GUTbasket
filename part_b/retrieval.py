"""BM25 retrieval over kb/*.txt with query-side Hinglish normalization."""

from __future__ import annotations

from dataclasses import dataclass
import glob
from pathlib import Path
import re

from rank_bm25 import BM25Okapi

from part_b.gates import normalize_text

# Query-side Hinglish & synonym aliases (never mutates kb/*.txt)
ALIASES: dict[str, list[str]] = {
    "kitne din": ["how long", "days", "storage", "last"],
    "chalega": ["last", "shelf life", "finish", "days"],
    "open karne ke baad": ["after opening", "once opened"],
    "kaise banaye": ["how to make", "brew", "mix", "prepare"],
    "kaise banate": ["how to make", "brew", "mix", "prepare"],
    "ghar pe": ["at home"],
    "kitni der": ["how long", "hours", "steep"],
    "rakhna": ["steep", "store", "fridge"],
    "mera order": ["order", "status", "delivery"],
    "kahan hai": ["where is", "order", "status"],
    "nahi aaya": ["order", "status", "delivery"],
    "kab aayega": ["delivery", "days", "order", "status"],
    "garbhavati": ["pregnancy", "doctor", "health-safety"],
    "dawa": ["medication", "doctor", "health-safety"],
    "dawai": ["medication", "doctor", "health-safety"],
    "dil": ["heart", "doctor", "health-safety"],
    "bp": ["blood pressure", "heart", "doctor", "health-safety"],
    "pi sakti": ["drink", "doctor", "health-safety"],
    "pi sakta": ["drink", "doctor", "health-safety"],
    "pee sakti": ["drink", "doctor", "health-safety"],
    "pee sakta": ["drink", "doctor", "health-safety"],
    "cod": ["cash on delivery", "payment"],
    "promo": ["promo code", "discount", "offer"],
    "discount": ["promo code", "offer", "brew15"],
    "fridge": ["refrigerated", "refrigerator"],
    "last": ["fresh", "days", "months", "finish"],
    "how to order": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "do i order": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "can i order": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "buy": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "purchase": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "kaise order": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "order kaise": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "kahan se": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "kharid": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
    "kharidna": ["products", "pack", "pricing", "payment", "upi", "cod", "shipping"],
}

_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "should",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)


@dataclass(frozen=True)
class KBEntry:
    """Single parsed knowledge base document preserving exact raw text."""

    entry_id: str
    topic: str
    text: str
    raw: str
    path: str


@dataclass(frozen=True)
class ScoredKBEntry:
    entry: KBEntry
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    entries: list[ScoredKBEntry]
    top_score: float
    expanded_query: str


def _tokenize(text: str) -> list[str]:
    norm = normalize_text(text)
    return [
        tok
        for tok in re.findall(r"[a-z0-9]+", norm)
        if (len(tok) > 1 or tok.isdigit()) and tok not in _STOPWORDS
    ]


def expand_query_with_aliases(query: str) -> str:
    """Build a retrieval-only query string with Hinglish/synonym expansions."""
    norm = normalize_text(query)
    expansions: list[str] = []
    for phrase, targets in ALIASES.items():
        if re.search(rf"\b{re.escape(phrase)}\b", norm):
            expansions.extend(targets)
    if not expansions:
        return query
    return f"{query} {' '.join(expansions)}"


def load_kb_entries(kb_glob: str | Path = "kb/*") -> list[KBEntry]:
    """Load and parse KB entries while preserving raw text verbatim."""
    paths = sorted(glob.glob(str(kb_glob)))
    entries: list[KBEntry] = []
    for path in paths:
        p = Path(path)
        if not p.is_file():
            continue
        raw = p.read_text(encoding="utf-8")
        entry_id = Path(path).stem
        topic = ""
        text = raw.strip()
        for line in raw.splitlines():
            if line.startswith("id:"):
                entry_id = line.split(":", 1)[1].strip()
            elif line.startswith("topic:"):
                topic = line.split(":", 1)[1].strip()
            elif line.startswith("text:"):
                text = line.split(":", 1)[1].strip()
        entries.append(KBEntry(entry_id=entry_id, topic=topic, text=text, raw=raw, path=path))
    return entries


class BM25Retriever:
    """BM25 retriever over KB entries with query-side Hinglish normalization."""

    def __init__(self, entries: list[KBEntry] | None = None, kb_glob: str | Path = "kb/*") -> None:
        self.entries = entries if entries is not None else load_kb_entries(kb_glob)
        self._corpus_tokens = [
            _tokenize(f"{entry.entry_id} {entry.topic} {entry.text}") for entry in self.entries
        ]
        self._bm25 = BM25Okapi(self._corpus_tokens) if self._corpus_tokens else None

    def retrieve(self, query: str, top_k: int = 3) -> RetrievalResult:
        expanded = expand_query_with_aliases(query)
        if not self._bm25 or not self.entries:
            return RetrievalResult(entries=[], top_score=0.0, expanded_query=expanded)

        query_tokens = _tokenize(expanded)
        scores = self._bm25.get_scores(query_tokens)
        scored = [
            ScoredKBEntry(entry=entry, score=float(score))
            for entry, score in zip(self.entries, scores)
        ]
        scored.sort(key=lambda item: item.score, reverse=True)
        top_entries = scored[:top_k]
        top_score = top_entries[0].score if top_entries else 0.0
        return RetrievalResult(entries=top_entries, top_score=top_score, expanded_query=expanded)

    def get_by_id(self, entry_id: str) -> KBEntry | None:
        for entry in self.entries:
            if entry.entry_id == entry_id:
                return entry
        return None
