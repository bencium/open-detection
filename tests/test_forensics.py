"""Forensic census: deterministic scan of RAW text for hidden-character evidence.

The census runs before any normalization and reports exact locations. These
tests plant artifacts at known positions and require the census to find all of
them, at those positions, and nothing else.
"""

from aidetect.provenance.document import RawDocument
from aidetect.provenance.forensics import census


def scan(text: str, reserved=()):
    doc = RawDocument.from_bytes(text.encode("utf-8"), source="<test>")
    return census(doc, reserved_char_ranges=reserved)


def kinds(findings):
    return [f.kind for f in findings]


class TestCleanTextStaysClean:
    def test_plain_english(self):
        assert scan("A perfectly ordinary sentence.\nTwo lines.\tTabbed.") == []

    def test_hungarian_accents_are_not_findings(self):
        assert scan("árvíztűrő tükörfúrógép ÁÉÍÓÖŐÚÜŰ") == []

    def test_pure_cyrillic_text_is_not_mixed_script(self):
        assert scan("привет мир, это обычный текст") == []

    def test_emoji_with_zwj_and_vs16_are_not_findings(self):
        # Family emoji (ZWJ sequence) and VS16 presentation selector are
        # legitimate; flagging them would bury real evidence in noise.
        assert scan("hello 👨‍👩‍👧 world ⬆️ ok") == []


class TestZeroWidthCharacters:
    def test_zwsp_found_at_exact_offsets(self):
        findings = scan("ab​cd")
        assert len(findings) == 1
        f = findings[0]
        assert f.kind == "zero-width"
        assert (f.char_start, f.char_end) == (2, 3)
        assert (f.byte_start, f.byte_end) == (2, 5)  # ZWSP is 3 bytes in UTF-8
        assert f.severity == "suspect"
        assert "U+200B" in f.what

    def test_bom_at_start_is_info_elsewhere_suspect(self):
        at_start = scan("﻿hello")
        assert kinds(at_start) == ["zero-width"] and at_start[0].severity == "info"
        elsewhere = scan("hel﻿lo")
        assert elsewhere[0].severity == "suspect"

    def test_zwnj_in_latin_word_is_flagged_but_not_in_arabic(self):
        assert kinds(scan("goo‌gle")) == ["zero-width"]
        assert scan("می‌خواهم") == []  # ZWNJ is orthographic in Persian


class TestDirectionAndTags:
    def test_rlo_bidi_control_is_flagged(self):
        findings = scan("invoice‮txt.exe")
        assert kinds(findings) == ["bidi-control"]
        assert findings[0].severity == "suspect"

    def test_tag_characters_are_flagged(self):
        # TAG chars (U+E00xx) can smuggle an entire hidden message.
        findings = scan("clean\U000E0041\U000E0042text")
        assert kinds(findings) == ["tag-character", "tag-character"]


class TestVariationSelectors:
    def test_vs_after_latin_letter_is_flagged(self):
        findings = scan("a︁b")
        assert kinds(findings) == ["variation-selector"]

    def test_supplementary_vs_is_flagged(self):
        findings = scan("x\U000E0100y")
        assert kinds(findings) == ["variation-selector"]


class TestSpaces:
    def test_nbsp_is_info_not_suspect(self):
        findings = scan("word word")
        assert kinds(findings) == ["exotic-space"]
        assert findings[0].severity == "info"

    def test_hair_space_is_suspect(self):
        findings = scan("word word")
        assert findings[0].kind == "exotic-space" and findings[0].severity == "suspect"


class TestHomoglyphs:
    def test_cyrillic_a_in_latin_word_yields_mixed_script_and_confusable(self):
        findings = scan("pаypal")  # Cyrillic а
        ks = kinds(findings)
        assert "mixed-script-word" in ks and "confusable" in ks
        conf = next(f for f in findings if f.kind == "confusable")
        assert conf.suggestion == "a"
        assert (conf.char_start, conf.char_end) == (1, 2)
        mixed = next(f for f in findings if f.kind == "mixed-script-word")
        assert (mixed.char_start, mixed.char_end) == (0, 6)

    def test_greek_omicron_in_latin_word(self):
        findings = scan("gοogle")  # Greek ο
        assert "mixed-script-word" in kinds(findings)


class TestControlCharacters:
    def test_bell_is_flagged_but_tab_and_newline_are_not(self):
        findings = scan("a\x07b\tc\nd")
        assert kinds(findings) == ["control-character"]


class TestReservedRanges:
    def test_findings_inside_reserved_ranges_are_suppressed(self):
        # A recognized C2PA envelope reserves its chars; the census must not
        # double-report them as obfuscation.
        text = "ab​cd​ef"
        unreserved = scan(text)
        assert len(unreserved) == 2
        partially = scan(text, reserved=[(2, 3)])
        assert len(partially) == 1
        assert partially[0].char_start == 5


class TestOrdering:
    def test_findings_come_back_in_document_order(self):
        findings = scan("x‮y​z w")
        assert [f.char_start for f in findings] == [1, 3, 5]
