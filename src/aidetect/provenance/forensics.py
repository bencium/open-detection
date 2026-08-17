"""Forensic census: deterministic scan of raw text for hidden-character evidence.

Runs BEFORE any normalization (see docs/ARCHITECTURE.md decision 1). Reports
only what is mechanically true — a character is present at an offset — with a
plain-language description. No statistics, no style guessing.

Judgment calls encoded here (and pinned by tests/test_forensics.py):
- ZWJ/ZWNJ are orthographic in emoji sequences and Arabic-family scripts, so
  they are only findings outside those contexts.
- Variation selectors are expected after emoji (VS16) and CJK ideographs; a
  selector after a Latin letter has no honest purpose.
- A BOM at position 0 is normal tooling residue (info); a BOM mid-file is not.
- NBSP and narrow NBSP are common word-processor residue (info); other exotic
  spaces are suspect.
"""

from __future__ import annotations

import importlib.resources
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from .document import RawDocument


@dataclass(frozen=True)
class Finding:
    kind: str
    severity: str  # "info" | "suspect"
    char_start: int
    char_end: int  # exclusive
    byte_start: int
    byte_end: int  # exclusive
    what: str  # plain-language description, names the codepoint(s)
    suggestion: str | None = None  # e.g. the Latin letter a confusable mimics


ZERO_WIDTH = {
    0x200B: "ZERO WIDTH SPACE",
    0x200C: "ZERO WIDTH NON-JOINER",
    0x200D: "ZERO WIDTH JOINER",
    0x2060: "WORD JOINER",
    0xFEFF: "ZERO WIDTH NO-BREAK SPACE (BOM)",
    0x00AD: "SOFT HYPHEN",
    0x180E: "MONGOLIAN VOWEL SEPARATOR",
}
BIDI_CONTROLS = {
    0x202A: "LEFT-TO-RIGHT EMBEDDING", 0x202B: "RIGHT-TO-LEFT EMBEDDING",
    0x202C: "POP DIRECTIONAL FORMATTING", 0x202D: "LEFT-TO-RIGHT OVERRIDE",
    0x202E: "RIGHT-TO-LEFT OVERRIDE", 0x2066: "LEFT-TO-RIGHT ISOLATE",
    0x2067: "RIGHT-TO-LEFT ISOLATE", 0x2068: "FIRST STRONG ISOLATE",
    0x2069: "POP DIRECTIONAL ISOLATE", 0x200E: "LEFT-TO-RIGHT MARK",
    0x200F: "RIGHT-TO-LEFT MARK", 0x061C: "ARABIC LETTER MARK",
}
INFO_SPACES = {0x00A0: "NO-BREAK SPACE", 0x202F: "NARROW NO-BREAK SPACE"}
SUSPECT_SPACES = {0x1680: "OGHAM SPACE MARK", 0x205F: "MEDIUM MATHEMATICAL SPACE",
                  0x3000: "IDEOGRAPHIC SPACE"}
SUSPECT_SPACES.update({cp: unicodedata.name(chr(cp)) for cp in range(0x2000, 0x200B)})

_LATIN = ((0x0041, 0x005A), (0x0061, 0x007A), (0x00C0, 0x024F), (0x1E00, 0x1EFF))
_CYRILLIC = ((0x0400, 0x052F), (0xA640, 0xA69F), (0x1C80, 0x1C8F))
_GREEK = ((0x0370, 0x03FF), (0x1F00, 0x1FFF))
_ARABIC_FAMILY = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                  (0x0900, 0x0DFF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))
_PICTOGRAPHIC = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF),
                 (0x2300, 0x23FF), (0x2190, 0x21FF), (0x1F1E6, 0x1F1FF))
_CJK = ((0x2E80, 0x9FFF), (0xF900, 0xFAFF), (0x20000, 0x2FA1F))


def _in_ranges(cp: int, ranges) -> bool:
    return any(lo <= cp <= hi for lo, hi in ranges)


def legitimate_joiner(text: str, i: int) -> bool:
    """Is the ZWJ/ZWNJ at index i orthographic (emoji sequence, Arabic-family
    script) rather than a hidden character? Shared by census and canonicalizer
    so what one flags the other strips — never more, never less."""
    cp = ord(text[i])
    prev = text[i - 1] if i > 0 else ""
    nxt = text[i + 1] if i + 1 < len(text) else ""
    joins_emoji = cp == 0x200D and any(
        n and _in_ranges(ord(n), _PICTOGRAPHIC) for n in (prev, nxt))
    joins_arabic = any(
        n and _in_ranges(ord(n), _ARABIC_FAMILY) for n in (prev, nxt))
    return joins_emoji or joins_arabic


def expected_variation_selector(prev: str, ch: str) -> bool:
    """VS16 after emoji and any selector after a CJK ideograph are normal."""
    prev_cp = ord(prev) if prev else -1
    return (ord(ch) == 0xFE0F and _in_ranges(prev_cp, _PICTOGRAPHIC)) or \
        _in_ranges(prev_cp, _CJK)


def _script(ch: str) -> str | None:
    cp = ord(ch)
    if _in_ranges(cp, _LATIN):
        return "latin"
    if _in_ranges(cp, _CYRILLIC):
        return "cyrillic"
    if _in_ranges(cp, _GREEK):
        return "greek"
    return None


@lru_cache(maxsize=1)
def confusables_to_latin() -> dict[str, str]:
    """Vendored UTS#39 slice: non-ASCII char -> the ASCII text it mimics."""
    data = importlib.resources.files("aidetect.provenance").joinpath(
        "data/confusables_latin.tsv").read_text(encoding="utf-8")
    table = {}
    for line in data.splitlines():
        if not line or line.startswith("#"):
            continue
        cp_hex, target = line.split("\t")
        table[chr(int(cp_hex, 16))] = target
    return table


def census(doc: RawDocument, reserved_char_ranges=()) -> list[Finding]:
    """Scan raw text; return findings in document order.

    `reserved_char_ranges` are (start, end) char spans already claimed by a
    recognized structure (a C2PA text envelope) — anything inside them belongs
    to that structure's findings, not to the obfuscation census.
    """
    text = doc.text
    findings: list[Finding] = []

    def add(kind, severity, start, end, what, suggestion=None):
        findings.append(Finding(
            kind=kind, severity=severity, char_start=start, char_end=end,
            byte_start=doc.char_to_byte(start), byte_end=doc.char_to_byte(end),
            what=what, suggestion=suggestion))

    def neighbor(i: int, step: int) -> str:
        j = i + step
        return text[j] if 0 <= j < len(text) else ""

    for i, ch in enumerate(text):
        cp = ord(ch)
        label = f"U+{cp:04X} {ZERO_WIDTH.get(cp) or ''}".strip()

        if cp in ZERO_WIDTH:
            if cp in (0x200C, 0x200D) and legitimate_joiner(text, i):
                continue
            severity = "info" if cp == 0xFEFF and i == 0 else "suspect"
            add("zero-width", severity, i, i + 1,
                f"invisible character {label}")
        elif cp in BIDI_CONTROLS:
            add("bidi-control", "suspect", i, i + 1,
                f"text-direction control U+{cp:04X} {BIDI_CONTROLS[cp]} — can make "
                f"displayed text differ from its actual order")
        elif 0xE0000 <= cp <= 0xE007F:
            add("tag-character", "suspect", i, i + 1,
                f"U+{cp:04X} TAG character — invisible, can smuggle hidden text")
        elif 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:
            if not expected_variation_selector(neighbor(i, -1), ch):
                add("variation-selector", "suspect", i, i + 1,
                    f"U+{cp:04X} variation selector after a character that does "
                    f"not take one — a known hidden-data channel")
        elif cp in INFO_SPACES:
            add("exotic-space", "info", i, i + 1,
                f"U+{cp:04X} {INFO_SPACES[cp]} (common word-processor residue)")
        elif cp in SUSPECT_SPACES:
            add("exotic-space", "suspect", i, i + 1,
                f"U+{cp:04X} {SUSPECT_SPACES[cp]} used as an ordinary space")
        elif unicodedata.category(ch) == "Cc" and ch not in "\t\n\r":
            add("control-character", "suspect", i, i + 1,
                f"control character U+{cp:04X}")

    findings.extend(word_level_findings(doc))
    findings = [f for f in findings
                if not _overlaps_any(f, reserved_char_ranges)]
    findings.sort(key=lambda f: (f.char_start, f.kind))
    return findings


def word_level_findings(doc: RawDocument) -> list[Finding]:
    """Mixed-script words and Latin-lookalike confusables, per alphabetic run."""
    text = doc.text
    table = confusables_to_latin()
    findings: list[Finding] = []
    i, n = 0, len(text)
    while i < n:
        if not text[i].isalpha():
            i += 1
            continue
        start = i
        while i < n and text[i].isalpha():
            i += 1
        word = text[start:i]
        scripts = {s for ch in word if (s := _script(ch))}
        if len(scripts) >= 2:
            findings.append(Finding(
                kind="mixed-script-word", severity="suspect",
                char_start=start, char_end=i,
                byte_start=doc.char_to_byte(start), byte_end=doc.char_to_byte(i),
                what=f"word '{word}' mixes alphabets ({', '.join(sorted(scripts))}) "
                     f"— the classic lookalike-letter substitution"))
        if "latin" in scripts:
            for j, ch in enumerate(word):
                if not ch.isascii() and ch in table and _script(ch) != "latin":
                    findings.append(Finding(
                        kind="confusable", severity="suspect",
                        char_start=start + j, char_end=start + j + 1,
                        byte_start=doc.char_to_byte(start + j),
                        byte_end=doc.char_to_byte(start + j + 1),
                        what=f"U+{ord(ch):04X} {unicodedata.name(ch, '?')} looks "
                             f"like '{table[ch]}' but is not",
                        suggestion=table[ch]))
    return findings


def _overlaps_any(f: Finding, ranges) -> bool:
    return any(f.char_start < end and f.char_end > start for start, end in ranges)
