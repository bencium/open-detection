"""Lossless ingestion: raw bytes, strict UTF-8, and the char<->byte tables.

Everything downstream reports evidence *at a location*. Those locations only
mean something if the mapping between the bytes on disk and the characters we
inspect is exact — so this module refuses malformed input loudly instead of
papering over it with replacement characters, and keeps the raw bytes for the
life of the pipeline.
"""

from __future__ import annotations

import bisect
import pathlib
from dataclasses import dataclass, field

PLAIN_TEXT_SUFFIXES = {".txt", ".md"}


class MalformedUtf8Error(ValueError):
    """The input is not valid UTF-8. Refused visibly, never silently repaired."""


class UnsupportedFileTypeError(ValueError):
    """V1 reads UTF-8 plain text only (.txt, .md)."""


@dataclass(frozen=True)
class RawDocument:
    raw: bytes
    text: str
    source: str
    # byte offset where each character starts, plus one end sentinel
    _char_starts: tuple[int, ...] = field(repr=False)

    @classmethod
    def from_bytes(cls, raw: bytes, source: str) -> "RawDocument":
        try:
            # errors="strict" and plain "utf-8" (not utf-8-sig): a BOM is a
            # zero-width character and the forensic census must get to see it.
            text = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as err:
            raise MalformedUtf8Error(
                f"{source}: not valid UTF-8 — undecodable data at byte {err.start} "
                f"({err.reason}). Refusing rather than silently replacing characters."
            ) from err
        starts = [0]
        for ch in text:
            starts.append(starts[-1] + len(ch.encode("utf-8")))
        return cls(raw=raw, text=text, source=source, _char_starts=tuple(starts))

    @property
    def byte_length(self) -> int:
        return self._char_starts[-1]

    def char_to_byte(self, char_index: int) -> int:
        """Byte offset where character `char_index` starts. Accepts the
        one-past-end index as a sentinel."""
        if not 0 <= char_index <= len(self.text):
            raise IndexError(f"char index {char_index} out of range 0..{len(self.text)}")
        return self._char_starts[char_index]

    def byte_to_char(self, byte_offset: int) -> int:
        """Index of the character that owns `byte_offset` (interior bytes of a
        multibyte character map to that character). Accepts the one-past-end
        offset as a sentinel."""
        if not 0 <= byte_offset <= self.byte_length:
            raise IndexError(f"byte offset {byte_offset} out of range 0..{self.byte_length}")
        if byte_offset == self.byte_length:
            return len(self.text)
        return bisect.bisect_right(self._char_starts, byte_offset) - 1


def read_document(path: str | pathlib.Path) -> RawDocument:
    p = pathlib.Path(path)
    if p.suffix.lower() not in PLAIN_TEXT_SUFFIXES:
        raise UnsupportedFileTypeError(
            f"{p}: unsupported file type '{p.suffix}'. V1 reads UTF-8 plain text "
            f"({', '.join(sorted(PLAIN_TEXT_SUFFIXES))}); .md is treated as plain text."
        )
    return RawDocument.from_bytes(p.read_bytes(), source=str(p))
