"""Canonicalizer: the scoring-ready text, with every change logged.

The watermark scorer must see text the way a reader does — an attacker's
zero-widths, lookalike letters and exotic spaces must not be able to break
tokenization (docs/ARCHITECTURE.md decision 3: canonicalize-then-score defeats
the obfuscation attack). At the same time nothing here may happen silently:
every change is a Transform with raw offsets, and every canonical character
maps back to the raw character it came from.

The strip/keep decisions deliberately reuse the census's own predicates
(legitimate_joiner, expected_variation_selector, the character tables), so the
census and the canonicalizer can never disagree about what is suspicious.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from .document import RawDocument
from .forensics import (
    BIDI_CONTROLS,
    INFO_SPACES,
    SUSPECT_SPACES,
    ZERO_WIDTH,
    confusables_to_latin,
    expected_variation_selector,
    legitimate_joiner,
    word_level_findings,
)


@dataclass(frozen=True)
class Transform:
    kind: str  # removed-envelope | removed-invisible | mapped-confusable |
    #            normalized-space | normalized-nfc
    raw_char_start: int
    raw_char_end: int  # exclusive
    original: str
    replacement: str
    why: str


@dataclass(frozen=True)
class CanonicalText:
    text: str
    transforms: tuple[Transform, ...]
    _canon_to_raw: tuple[int, ...]

    def to_raw_char(self, canonical_index: int) -> int:
        """Raw char index this canonical character came from."""
        if not 0 <= canonical_index < len(self.text):
            raise IndexError(
                f"canonical index {canonical_index} out of range 0..{len(self.text) - 1}")
        return self._canon_to_raw[canonical_index]


def canonicalize(doc: RawDocument, drop_char_ranges=()) -> CanonicalText:
    text = doc.text
    transforms: list[Transform] = []
    # (raw_index, char) pairs surviving the character-level pass
    pairs: list[tuple[int, str]] = []

    dropped = sorted(drop_char_ranges)
    confusable_at = {
        f.char_start: f.suggestion
        for f in word_level_findings(doc)
        if f.kind == "confusable" and f.suggestion
    }

    def in_dropped(i: int) -> bool:
        return any(start <= i < end for start, end in dropped)

    for start, end in dropped:
        transforms.append(Transform(
            kind="removed-envelope", raw_char_start=start, raw_char_end=end,
            original=text[start:end], replacement="",
            why="recognized C2PA text envelope — credential, not content"))

    for i, ch in enumerate(text):
        if in_dropped(i):
            continue
        cp = ord(ch)
        if cp in ZERO_WIDTH:
            if cp in (0x200C, 0x200D) and legitimate_joiner(text, i):
                pairs.append((i, ch))
                continue
            transforms.append(_removed(i, ch, "invisible zero-width character"))
        elif cp in BIDI_CONTROLS or 0xE0000 <= cp <= 0xE007F:
            transforms.append(_removed(i, ch, "invisible direction/tag control"))
        elif 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:
            prev = text[i - 1] if i > 0 else ""
            if expected_variation_selector(prev, ch):
                pairs.append((i, ch))
            else:
                transforms.append(_removed(i, ch, "out-of-place variation selector"))
        elif unicodedata.category(ch) == "Cc" and ch not in "\t\n\r":
            transforms.append(_removed(i, ch, "control character"))
        elif cp in INFO_SPACES or cp in SUSPECT_SPACES:
            transforms.append(Transform(
                kind="normalized-space", raw_char_start=i, raw_char_end=i + 1,
                original=ch, replacement=" ",
                why=f"U+{cp:04X} unified to a plain space for scoring"))
            pairs.append((i, " "))
        elif i in confusable_at:
            replacement = confusable_at[i]
            transforms.append(Transform(
                kind="mapped-confusable", raw_char_start=i, raw_char_end=i + 1,
                original=ch, replacement=replacement,
                why=f"U+{cp:04X} {unicodedata.name(ch, '?')} restored to the "
                    f"Latin text it visually mimics"))
            pairs.extend((i, c) for c in replacement)
        else:
            pairs.append((i, ch))

    out_chars: list[str] = []
    canon_to_raw: list[int] = []
    for cluster in _combining_clusters(pairs):
        raw_first, raw_last = cluster[0][0], cluster[-1][0]
        original = "".join(c for _, c in cluster)
        composed = unicodedata.normalize("NFC", original)
        if composed != original:
            transforms.append(Transform(
                kind="normalized-nfc", raw_char_start=raw_first,
                raw_char_end=raw_last + 1, original=original, replacement=composed,
                why="Unicode NFC composition for stable tokenization and hashing"))
        out_chars.append(composed)
        canon_to_raw.extend([raw_first] * len(composed))

    transforms.sort(key=lambda t: (t.raw_char_start, t.kind))
    return CanonicalText(
        text="".join(out_chars),
        transforms=tuple(transforms),
        _canon_to_raw=tuple(canon_to_raw))


def _removed(i: int, ch: str, why: str) -> Transform:
    return Transform(
        kind="removed-invisible", raw_char_start=i, raw_char_end=i + 1,
        original=ch, replacement="", why=f"{why} (U+{ord(ch):04X}) removed")


def _combining_clusters(pairs):
    """Group (raw_index, char) pairs into base+combining-mark clusters; NFC is
    applied per cluster so offset mapping stays exact."""
    cluster: list[tuple[int, str]] = []
    for pair in pairs:
        if cluster and unicodedata.combining(pair[1]) > 0:
            cluster.append(pair)
        else:
            if cluster:
                yield cluster
            cluster = [pair]
    if cluster:
        yield cluster
