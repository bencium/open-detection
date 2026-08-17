"""RawDocument: lossless ingestion, strict UTF-8, offset tables.

These tests are the spec. The product promise is "evidence and its location",
so the char<->byte offset tables are load-bearing for every later stage.
"""

import pytest

from aidetect.provenance.document import (
    MalformedUtf8Error,
    RawDocument,
    UnsupportedFileTypeError,
    read_document,
)


def doc(text: str) -> RawDocument:
    return RawDocument.from_bytes(text.encode("utf-8"), source="<test>")


class TestStrictDecoding:
    def test_ascii_roundtrips(self):
        d = doc("hello world")
        assert d.text == "hello world"
        assert d.raw == b"hello world"

    def test_hungarian_accents_preserved(self):
        d = doc("árvíztűrő tükörfúrógép ÁÉÍÓÖŐÚÜŰ")
        assert "tűrő" in d.text and "ŐÚÜŰ" in d.text

    def test_malformed_utf8_is_a_visible_refusal(self):
        with pytest.raises(MalformedUtf8Error) as exc:
            RawDocument.from_bytes(b"ok so far \xff\xfe broken", source="<test>")
        # The error must name where the garbage starts — no silent U+FFFD.
        assert "byte 10" in str(exc.value)
        assert "<test>" in str(exc.value)

    def test_bom_survives_as_a_visible_character(self):
        # U+FEFF is forensically interesting (it IS a zero-width char);
        # decoding must not eat it, so the census can report it.
        d = RawDocument.from_bytes(b"\xef\xbb\xbfhi", source="<test>")
        assert d.text[0] == "﻿"
        assert d.text[1:] == "hi"


class TestOffsetTables:
    def test_ascii_offsets_are_identity(self):
        d = doc("abc")
        assert [d.char_to_byte(i) for i in range(3)] == [0, 1, 2]
        assert [d.byte_to_char(i) for i in range(3)] == [0, 1, 2]

    def test_multibyte_chars_shift_byte_offsets(self):
        # "aőb😀c": a=1 byte, ő=2, b=1, 😀=4, c=1
        d = doc("aőb😀c")
        assert d.char_to_byte(0) == 0  # a
        assert d.char_to_byte(1) == 1  # ő
        assert d.char_to_byte(2) == 3  # b
        assert d.char_to_byte(3) == 4  # 😀
        assert d.char_to_byte(4) == 8  # c
        assert d.byte_length == 9

    def test_byte_inside_a_char_maps_to_that_char(self):
        d = doc("aőb")
        # ő occupies bytes 1-2; both bytes belong to char index 1.
        assert d.byte_to_char(1) == 1
        assert d.byte_to_char(2) == 1
        assert d.byte_to_char(3) == 2

    def test_end_sentinels(self):
        d = doc("aő")
        assert d.char_to_byte(2) == 3  # one-past-end char -> total bytes
        assert d.byte_to_char(3) == 2  # one-past-end byte -> total chars

    def test_out_of_range_raises(self):
        d = doc("ab")
        with pytest.raises(IndexError):
            d.char_to_byte(5)
        with pytest.raises(IndexError):
            d.byte_to_char(99)


class TestReadDocument:
    def test_reads_txt_and_md_as_plain_text(self, tmp_path):
        for name in ("a.txt", "b.md"):
            p = tmp_path / name
            p.write_text("szöveg", encoding="utf-8")
            d = read_document(p)
            assert d.text == "szöveg"
            assert d.source == str(p)

    def test_refuses_other_extensions_and_names_the_reason(self, tmp_path):
        p = tmp_path / "report.docx"
        p.write_bytes(b"PK\x03\x04fake")
        with pytest.raises(UnsupportedFileTypeError) as exc:
            read_document(p)
        assert ".docx" in str(exc.value)

    def test_malformed_file_error_names_the_file(self, tmp_path):
        p = tmp_path / "bad.txt"
        p.write_bytes(b"fine until \x80 here")
        with pytest.raises(MalformedUtf8Error) as exc:
            read_document(p)
        assert "bad.txt" in str(exc.value)
