"""Deterministic text helpers for the evidence ledger: passages, quote matching, ranking.

Nothing here calls a model. Passage offsets always index into the stored document text,
so a citation can be traced back to the exact characters it came from.
"""

import math
import re
import unicodedata
from collections import Counter

# Passages aim for this many characters; a single long sentence may exceed it.
PASSAGE_TARGET_CHARS = 700
MIN_QUOTE_WORDS = 3

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the this to "
    "was were will with what which who how why when".split()
)
# Typographic characters that commonly differ between a page and a quote copied from it.
_CHAR_FOLDS = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"',
    "–": "-", "—": "-", "−": "-", " ": " ",
    "­": None, "​": None,
})


def split_passages(text: str, target: int = PASSAGE_TARGET_CHARS) -> list[tuple[int, int]]:
    """Split text into (start, end) passage spans of about `target` chars.

    Consecutive short paragraphs (list items, menu lines, table rows) are packed into one
    passage; paragraphs longer than `target` are split on sentence boundaries.
    """
    paragraphs: list[tuple[int, int]] = []
    para_start = 0
    for match in [*_PARAGRAPH_BREAK.finditer(text), None]:
        para_end = match.start() if match else len(text)
        span = _trim(text, para_start, para_end)
        if span[1] > span[0]:
            paragraphs.append(span)
        if match:
            para_start = match.end()

    spans: list[tuple[int, int]] = []
    pending: tuple[int, int] | None = None
    for start, end in paragraphs:
        if end - start > target:
            if pending:
                spans.append(pending)
                pending = None
            spans.extend(_pack_sentences(text, start, end, target))
        elif pending and end - pending[0] <= target:
            pending = (pending[0], end)
        else:
            if pending:
                spans.append(pending)
            pending = (start, end)
    if pending:
        spans.append(pending)
    return spans


def _pack_sentences(text: str, start: int, end: int, target: int) -> list[tuple[int, int]]:
    """Greedily pack the sentences of text[start:end] into spans of about `target` chars."""
    paragraph = text[start:end]
    if not paragraph.strip():
        return []
    bounds = [0, *(m.end() for m in _SENTENCE_END.finditer(paragraph)), len(paragraph)]
    spans: list[tuple[int, int]] = []
    chunk_start = bounds[0]
    for i in range(1, len(bounds)):
        is_last = i == len(bounds) - 1
        if bounds[i] - chunk_start >= target or is_last:
            spans.append(_trim(text, start + chunk_start, start + bounds[i]))
            chunk_start = bounds[i]
    return [s for s in spans if s[1] > s[0]]


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    """Shrink a span so it doesn't start or end on whitespace."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _normalise_with_map(text: str) -> tuple[str, list[int]]:
    """Fold case, typography and whitespace; return the folded text and an offset map.

    map[i] is the index in `text` of the character that produced folded[i], so a match in
    the folded text can be converted back to original offsets.
    """
    out: list[str] = []
    index: list[int] = []
    prev_space = True
    for i, ch in enumerate(text):
        folded = unicodedata.normalize("NFKC", ch).translate(_CHAR_FOLDS).lower()
        for c in folded:
            if c.isspace():
                if prev_space:
                    continue
                c = " "
                prev_space = True
            else:
                prev_space = False
            out.append(c)
            index.append(i)
    if out and out[-1] == " ":
        out.pop()
        index.pop()
    return "".join(out), index


def normalise(text: str) -> str:
    """Fold case, typography and whitespace so near-identical strings compare equal."""
    return _normalise_with_map(text)[0]


def locate_quote(document: str, quote: str) -> tuple[str, int, int] | None:
    """Find `quote` in `document`.

    Returns ("exact" | "normalised", start, end) with offsets into `document`, or None.
    "normalised" means the quote matched after folding case, curly quotes, dashes and
    whitespace, which covers copy-paste differences without allowing paraphrase.
    """
    start = document.find(quote)
    if start != -1:
        return "exact", start, start + len(quote)
    folded_doc, index = _normalise_with_map(document)
    folded_quote = normalise(quote)
    if not folded_quote:
        return None
    pos = folded_doc.find(folded_quote)
    if pos == -1:
        return None
    return "normalised", index[pos], index[pos + len(folded_quote) - 1] + 1


def tokens(text: str) -> list[str]:
    """Lowercase word tokens with stopwords removed."""
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]


def bm25_rank(
    query: str, docs: list[str], k1: float = 1.5, b: float = 0.75
) -> list[tuple[int, float]]:
    """Rank `docs` against `query` with BM25; return (index, score) for scores > 0, best first."""
    query_terms = set(tokens(query))
    if not query_terms or not docs:
        return []
    doc_tokens = [tokens(d) for d in docs]
    avg_len = sum(len(t) for t in doc_tokens) / len(docs) or 1.0
    doc_freq: Counter[str] = Counter()
    for toks in doc_tokens:
        doc_freq.update(set(toks) & query_terms)
    scored: list[tuple[int, float]] = []
    for i, toks in enumerate(doc_tokens):
        counts = Counter(toks)
        score = 0.0
        for term in query_terms:
            tf = counts.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + (len(docs) - doc_freq[term] + 0.5) / (doc_freq[term] + 0.5))
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(toks) / avg_len))
        if score > 0:
            scored.append((i, score))
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored


def shingles(text: str, size: int = 5) -> set[int]:
    """Hashes of overlapping `size`-word windows, for near-duplicate detection."""
    words = _TOKEN.findall(text.lower())
    return {hash(tuple(words[i:i + size])) for i in range(max(len(words) - size + 1, 0))}


def jaccard(a: set[int], b: set[int]) -> float:
    """Jaccard similarity of two sets (0.0 when both are empty)."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)
