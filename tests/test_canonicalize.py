"""Canonicalizer: produce scoring-ready text with every change logged.

Canonical text is what the watermark scorer sees. The contract: obfuscation
must not survive (zero-widths gone, confusables mapped back, spaces unified,
NFC applied), nothing may happen silently (every change is a logged Transform
with raw offsets), and every canonical character must map back to the raw
character it came from.
"""

import pytest

from aidetect.provenance.canonicalize import canonicalize
from aidetect.provenance.document import RawDocument


def canon(text: str, drop=()):
    doc = RawDocument.from_bytes(text.encode("utf-8"), source="<test>")
    return canonicalize(doc, drop_char_ranges=drop)


class TestCleanTextPassesThrough:
    def test_untouched_and_unlogged(self):
        c = canon("Ordinary sentence, nothing hidden.")
        assert c.text == "Ordinary sentence, nothing hidden."
        assert c.transforms == ()

    def test_hungarian_precomposed_is_untouched(self):
        c = canon("árvíztűrő tükörfúrógép")
        assert c.text == "árvíztűrő tükörfúrógép"
        assert c.transforms == ()

    def test_idempotent(self):
        once = canon("pа​ypal étude")  # confusable + ZWSP + combining accent
        twice = canon(once.text)
        assert twice.text == once.text
        assert twice.transforms == ()


class TestInvisibleRemoval:
    def test_zero_widths_removed_and_logged(self):
        c = canon("ab​cd")  # ZWSP at raw char 2
        assert c.text == "abcd"
        (t,) = c.transforms
        assert t.kind == "removed-invisible"
        assert (t.raw_char_start, t.raw_char_end) == (2, 3)
        assert t.replacement == ""

    def test_bidi_and_tag_chars_removed(self):
        c = canon("in‮voice\U000E0041x")
        assert c.text == "invoicex"
        assert {t.kind for t in c.transforms} == {"removed-invisible"}

    def test_emoji_zwj_sequence_survives(self):
        c = canon("👨‍👩‍👧 ok ⬆️")
        assert c.text == "👨‍👩‍👧 ok ⬆️"
        assert c.transforms == ()

    def test_unexpected_variation_selector_removed(self):
        c = canon("a︁b")
        assert c.text == "ab"
        assert c.transforms[0].kind == "removed-invisible"


class TestConfusableMapping:
    def test_cyrillic_a_becomes_latin_a_with_provenance(self):
        c = canon("pаypal")  # Cyrillic а at raw char 1
        assert c.text == "paypal"
        (t,) = c.transforms
        assert t.kind == "mapped-confusable"
        assert (t.original, t.replacement) == ("а", "a")
        assert c.to_raw_char(1) == 1  # the mapped 'a' points back at the Cyrillic char

    def test_pure_cyrillic_is_not_mapped(self):
        c = canon("привет мир")
        assert c.text == "привет мир"
        assert c.transforms == ()


class TestSpacesAndNfc:
    def test_exotic_spaces_become_plain_spaces(self):
        c = canon("a b c")  # NBSP, hair space
        assert c.text == "a b c"
        assert all(t.kind == "normalized-space" for t in c.transforms)
        assert len(c.transforms) == 2

    def test_combining_accent_composes_to_nfc(self):
        c = canon("étude")  # e + combining acute
        assert c.text == "étude"
        (t,) = c.transforms
        assert t.kind == "normalized-nfc"
        assert c.to_raw_char(0) == 0  # é maps to the raw 'e'
        assert c.to_raw_char(1) == 2  # 't' maps past the two raw chars


class TestOffsets:
    def test_canonical_chars_map_to_their_raw_origin(self):
        c = canon("ab​cd")  # ZWSP removed at raw 2
        assert [c.to_raw_char(i) for i in range(4)] == [0, 1, 3, 4]

    def test_out_of_range_raises(self):
        c = canon("abc")
        with pytest.raises(IndexError):
            c.to_raw_char(3)


class TestEnvelopeDrop:
    def test_dropped_ranges_are_removed_and_logged_once(self):
        text = "body text" + "﻿︀︀︀"  # pretend-envelope: BOM + selectors
        c = canon(text, drop=[(9, 13)])
        assert c.text == "body text"
        (t,) = c.transforms
        assert t.kind == "removed-envelope"
        assert (t.raw_char_start, t.raw_char_end) == (9, 13)
