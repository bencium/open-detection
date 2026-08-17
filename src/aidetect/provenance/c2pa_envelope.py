"""C2PA text-envelope recognition (C2PA 2.4, appendices A.8 and A.9).

Runs BEFORE the forensic census (docs/ARCHITECTURE.md decision 3): a plain-text
Content Credential is encoded with exactly the invisible characters the census
treats as laundering, so a syntactically valid envelope must be recognized and
its character range reserved first.

A.8 (unstructured text): U+FEFF prefix + contiguous variation selectors, each
encoding one byte (b in 0..15 -> U+FE00+b, b in 16..255 -> U+E0100+(b-16)),
wrapping: 8-byte magic "C2PATXT\\0", 1-byte version, 4-byte big-endian manifest
length, then the JUMBF manifest store. The spec marks this mechanism as under
review.

A.9 (structured text, e.g. Markdown): an ASCII-armour block between
-----BEGIN C2PA MANIFEST----- and -----END C2PA MANIFEST----- containing either
an external URL (reported, NEVER fetched) or a data: URI with the manifest.

Validation is deliberately not implemented here: we recognize and decode
syntax only. Cryptographic validation belongs to official C2PA tooling; when
none is available the honest answer is "present-unchecked", never a verdict.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field

from .document import RawDocument

MAGIC = b"C2PATXT\x00"
HEADER_LEN = len(MAGIC) + 1 + 4  # magic + version + manifestLength
ARMOUR_BEGIN = "-----BEGIN C2PA MANIFEST-----"
ARMOUR_END = "-----END C2PA MANIFEST-----"


@dataclass(frozen=True)
class TextEnvelope:
    kind: str  # "a8-wrapper" | "a9-armour"
    status: str  # "well-formed" | "corrupted"
    char_start: int
    char_end: int  # exclusive; A.8 range includes the U+FEFF prefix
    byte_start: int
    byte_end: int
    version: int | None = None
    manifest_bytes: bytes | None = None
    manifest_url: str | None = None
    problems: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CredentialAssessment:
    credential_status: str  # PRD-V1 vocabulary: present-unchecked | malformed | ...
    note: str


def _vs_to_byte(cp: int) -> int | None:
    if 0xFE00 <= cp <= 0xFE0F:
        return cp - 0xFE00
    if 0xE0100 <= cp <= 0xE01EF:
        return (cp - 0xE0100) + 16
    return None


def find_envelopes(doc: RawDocument) -> list[TextEnvelope]:
    envelopes = _find_a8_wrappers(doc) + _find_a9_armour(doc)
    well_formed = [e for e in envelopes if e.status == "well-formed"]
    if len(well_formed) > 1:
        # spec: manifest.text.multipleWrappers — surface on every envelope
        flagged = tuple(["multiple manifest envelopes found in one document"])
        envelopes = [
            TextEnvelope(**{**e.__dict__, "problems": e.problems + flagged})
            for e in envelopes
        ]
    return sorted(envelopes, key=lambda e: e.char_start)


def reserved_ranges(envelopes: list[TextEnvelope]) -> list[tuple[int, int]]:
    """Char ranges the census must treat as claimed by a credential.

    Corrupted-but-magic-matching wrappers are reserved too: they are reported
    through credential findings (as malformed), not as obfuscation."""
    return [(e.char_start, e.char_end) for e in envelopes]


def assess(envelope: TextEnvelope, official_tool_available: bool) -> CredentialAssessment:
    """Syntax-level assessment only. The vocabulary is deliberately narrow:
    no tampering language exists here because only a content-binding check —
    which requires official validation — could ever justify it."""
    if envelope.status == "corrupted":
        return CredentialAssessment(
            credential_status="malformed",
            note="a C2PA text wrapper's magic number was found but the structure "
                 "is incomplete or inconsistent (manifest.text.corruptedWrapper)")
    if envelope.manifest_url and envelope.manifest_bytes is None:
        return CredentialAssessment(
            credential_status="present-unchecked",
            note=f"credential references an external manifest at "
                 f"{envelope.manifest_url}; offline mode never fetches it")
    if not official_tool_available:
        return CredentialAssessment(
            credential_status="present-unchecked",
            note="CREDENTIAL_PRESENT_VALIDATION_UNSUPPORTED: no official C2PA "
                 "tool available to validate text envelopes (spec A.8 is under "
                 "review); we do not implement C2PA cryptography ourselves")
    return CredentialAssessment(
        credential_status="present-unchecked",
        note="official tool integration pending — validation not yet run")


def _find_a8_wrappers(doc: RawDocument) -> list[TextEnvelope]:
    text = doc.text
    found: list[TextEnvelope] = []
    i = 0
    while (i := text.find("﻿", i)) != -1:
        run_start = i + 1
        j = run_start
        decoded = bytearray()
        while j < len(text) and (b := _vs_to_byte(ord(text[j]))) is not None:
            decoded.append(b)
            j += 1
        if len(decoded) < len(MAGIC) or not decoded.startswith(MAGIC):
            i += 1
            continue
        if len(decoded) < HEADER_LEN:
            found.append(_a8(doc, i, j, "corrupted", None, None))
            i = j
            continue
        version = decoded[len(MAGIC)]
        declared = int.from_bytes(decoded[len(MAGIC) + 1: HEADER_LEN], "big")
        available = len(decoded) - HEADER_LEN
        if available < declared:
            found.append(_a8(doc, i, j, "corrupted", version, None))
            i = j
            continue
        consumed_chars = run_start + HEADER_LEN + declared
        manifest = bytes(decoded[HEADER_LEN: HEADER_LEN + declared])
        found.append(_a8(doc, i, consumed_chars, "well-formed", version, manifest))
        i = consumed_chars
    return found


def _a8(doc, start, end, status, version, manifest) -> TextEnvelope:
    return TextEnvelope(
        kind="a8-wrapper", status=status, char_start=start, char_end=end,
        byte_start=doc.char_to_byte(start), byte_end=doc.char_to_byte(end),
        version=version, manifest_bytes=manifest)


_ARMOUR_RE = re.compile(
    re.escape(ARMOUR_BEGIN) + r"\s*(.*?)\s*" + re.escape(ARMOUR_END), re.DOTALL)
_DATA_URI_RE = re.compile(r"^data:application/c2pa;base64,([A-Za-z0-9+/=\s]+)$")


def _find_a9_armour(doc: RawDocument) -> list[TextEnvelope]:
    found = []
    for m in _ARMOUR_RE.finditer(doc.text):
        reference = m.group(1).strip()
        url, manifest, status, problems = None, None, "well-formed", ()
        if data_uri := _DATA_URI_RE.match(reference):
            try:
                manifest = base64.b64decode(data_uri.group(1), validate=False)
            except Exception:
                status, problems = "corrupted", ("data URI payload is not valid base64",)
        elif reference.startswith(("http://", "https://")):
            url = reference
        else:
            continue  # prose that merely mentions a delimiter, or empty block
        found.append(TextEnvelope(
            kind="a9-armour", status=status,
            char_start=m.start(), char_end=m.end(),
            byte_start=doc.char_to_byte(m.start()), byte_end=doc.char_to_byte(m.end()),
            manifest_bytes=manifest, manifest_url=url, problems=problems))
    return found
