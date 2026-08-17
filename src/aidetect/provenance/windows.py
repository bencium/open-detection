"""Windowed watermark scoring over canonical text — one scale in V1.

Per-position score terms are computed once for the whole document (with the
global repeated-context mask), then each overlapping window aggregates its
slice. That keeps window scores consistent with the document score and makes
the survival map cheap: one pass of keyed hashing, many aggregations.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

from .watermark import DetectionResult, WatermarkConfig, aggregate, score_terms

WINDOW_SIZE = 512
WINDOW_STRIDE = 256


@dataclass(frozen=True)
class TokenizedText:
    ids: list[int]
    offsets: list[tuple[int, int]]  # char span of each token in canonical text


@dataclass(frozen=True)
class WindowScore:
    token_start: int
    token_end: int  # exclusive
    char_start: int
    char_end: int  # exclusive
    result: DetectionResult


def token_windows(n_tokens: int, size: int = WINDOW_SIZE,
                  stride: int = WINDOW_STRIDE) -> list[tuple[int, int]]:
    if n_tokens == 0:
        return []
    if n_tokens <= size:
        return [(0, n_tokens)]
    starts = list(range(0, n_tokens - size, stride))
    windows = [(s, s + size) for s in starts]
    windows.append((starts[-1] + stride, n_tokens))  # tail window reaches the end
    return windows


def score_windows(tokenized: TokenizedText, config: WatermarkConfig,
                  size: int = WINDOW_SIZE, stride: int = WINDOW_STRIDE,
                  ) -> tuple[DetectionResult, list[WindowScore]]:
    terms = score_terms(tokenized.ids, config)
    document = aggregate(terms)
    windows = []
    for start, end in token_windows(len(tokenized.ids), size, stride):
        windows.append(WindowScore(
            token_start=start, token_end=end,
            char_start=tokenized.offsets[start][0],
            char_end=tokenized.offsets[end - 1][1],
            result=aggregate(terms[start:end])))
    return document, windows


def whitespace_tokenize(text: str) -> TokenizedText:
    """Fallback tokenizer: words by whitespace, ids by CRC32 (stable across
    processes, unlike hash()). The real config uses the HF tokenizer; this one
    keeps tests and degraded no-dependency runs deterministic."""
    ids, offsets = [], []
    i, n = 0, len(text)
    while i < n:
        if text[i].isspace():
            i += 1
            continue
        start = i
        while i < n and not text[i].isspace():
            i += 1
        ids.append(zlib.crc32(text[start:i].encode("utf-8")))
        offsets.append((start, i))
    return TokenizedText(ids=ids, offsets=offsets)


def hf_tokenize(text: str, tokenizer) -> TokenizedText:
    """Tokenize with a Hugging Face fast tokenizer, keeping char offsets."""
    enc = tokenizer(text, return_offsets_mapping=True, add_special_tokens=False)
    return TokenizedText(ids=list(enc["input_ids"]),
                         offsets=[tuple(o) for o in enc["offset_mapping"]])
