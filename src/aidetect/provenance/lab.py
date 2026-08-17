"""Evaluation laboratory: corpus generation and adversarial transformations.

The V1 supported configuration is word-level (ARCHITECTURE decision 9), so the
lab renders watermarked *word sequences*: candidates are vocabulary words, ids
are the same CRC32 the whitespace tokenizer uses, and the sampler is the real
watermark sampler. The texts read as pseudo-English word salad — stated
plainly in the scoreboard — but the math the pipeline exercises end to end is
exactly the production path: file -> census -> canonicalize -> tokenize ->
keyed scoring.

Transformations model the PRD threat table: zero-width injection, homoglyph
substitution, and partial rewriting for the survival-map story.
"""

from __future__ import annotations

import random
import zlib

from .watermark import WatermarkConfig, watermark_sample

_ONSETS = ["b", "br", "c", "cl", "d", "dr", "f", "fl", "g", "gr", "h", "j",
           "k", "l", "m", "n", "p", "pr", "r", "s", "st", "t", "tr", "v", "w"]
_NUCLEI = ["a", "e", "i", "o", "u", "ai", "ea", "ou"]
_CODAS = ["", "n", "r", "s", "t", "l", "nd", "rt", "st"]

# The homoglyphs an actual laundering pass swaps in: Latin -> Cyrillic lookalike
_HOMOGLYPHS = {"a": "а", "e": "е", "o": "о", "p": "р", "c": "с", "x": "х", "y": "у"}


def pseudo_vocabulary(n: int = 1500, seed: int = 13) -> list[str]:
    """Deterministic pseudo-English vocabulary — reproducible on any machine,
    no downloads, unique words."""
    rng = random.Random(seed)
    words: list[str] = []
    seen = set()
    while len(words) < n:
        syllables = rng.randrange(2, 4)
        word = "".join(
            rng.choice(_ONSETS) + rng.choice(_NUCLEI) + rng.choice(_CODAS)
            for _ in range(syllables))
        if word not in seen:
            seen.add(word)
            words.append(word)
    return words


def render_watermarked_text(config: WatermarkConfig, n_words: int = 600,
                            seed: int = 1, vocab: list[str] | None = None) -> str:
    """Real watermark sampling over word candidates whose ids are exactly what
    the whitespace tokenizer will recompute at detection time."""
    vocab = vocab or pseudo_vocabulary()
    ids = {w: zlib.crc32(w.encode("utf-8")) for w in vocab}
    rng = random.Random(seed)
    words = [rng.choice(vocab) for _ in range(config.context_width)]
    for _ in range(n_words - config.context_width):
        candidates = rng.sample(vocab, 40)
        weights = [rng.random() + 0.05 for _ in candidates]
        total = sum(weights)
        probs = [w / total for w in weights]
        context = [ids[w] for w in words[-config.context_width:]]
        chosen_id = watermark_sample([ids[c] for c in candidates], probs,
                                     config, context)
        words.append(next(c for c in candidates if ids[c] == chosen_id))
    return " ".join(words)


def render_plain_text(n_words: int = 600, seed: int = 1,
                      vocab: list[str] | None = None) -> str:
    vocab = vocab or pseudo_vocabulary()
    rng = random.Random(seed)
    return " ".join(rng.choice(vocab) for _ in range(n_words))


def plant_zero_widths(text: str, seed: int, rate: float = 0.01) -> str:
    """Inject ZWSP/word-joiner inside words, the way laundering tools do."""
    rng = random.Random(seed)
    out = []
    for ch in text:
        out.append(ch)
        if ch.isalpha() and rng.random() < rate:
            out.append(rng.choice("​⁠"))
    return "".join(out)


def plant_homoglyphs(text: str, seed: int, rate: float = 0.02) -> str:
    rng = random.Random(seed)
    return "".join(
        _HOMOGLYPHS[ch] if ch in _HOMOGLYPHS and rng.random() < rate else ch
        for ch in text)


def partial_rewrite(text: str, seed: int, fraction: float = 0.4,
                    region: tuple[float, float] = (0.3, 0.7),
                    vocab: list[str] | None = None) -> str:
    """Replace `fraction` of the words inside `region` (relative positions)
    with random vocabulary words — the keep-the-intro-rewrite-the-middle
    pattern the survival map exists to expose."""
    vocab = vocab or pseudo_vocabulary()
    rng = random.Random(seed)
    words = text.split(" ")
    lo, hi = int(len(words) * region[0]), int(len(words) * region[1])
    for i in range(lo, hi):
        if rng.random() < fraction:
            words[i] = rng.choice(vocab)
    return " ".join(words)
