"""C2PA text envelopes: recognize-and-reserve BEFORE the obfuscation census.

C2PA 2.4 A.8 encodes a credential as U+FEFF + a run of variation selectors
(byte b -> U+FE00+b for 0-15, U+E0100+(b-16) for 16-255) wrapping a
C2PATXT\\0-magic structure. A.9 uses ASCII-armour comment blocks. A legitimate
credential is made of exactly the characters the census calls laundering, so
recognition must run first and reserve those ranges.
"""

from aidetect.provenance.c2pa_envelope import (
    assess,
    find_envelopes,
    reserved_ranges,
)
from aidetect.provenance.document import RawDocument
from aidetect.provenance.forensics import census


def vs_encode(data: bytes) -> str:
    return "".join(
        chr(0xFE00 + b) if b < 16 else chr(0xE0100 + (b - 16)) for b in data
    )


def wrapper_text(manifest: bytes = b"jumbf-bytes", version: int = 1) -> str:
    payload = b"C2PATXT\x00" + bytes([version]) + len(manifest).to_bytes(4, "big") + manifest
    return "﻿" + vs_encode(payload)


def doc(text: str) -> RawDocument:
    return RawDocument.from_bytes(text.encode("utf-8"), source="<test>")


class TestA8Wrapper:
    def test_well_formed_wrapper_is_found_and_decoded(self):
        text = "Visible prose here." + wrapper_text(b"MANIFEST")
        envs = find_envelopes(doc(text))
        assert len(envs) == 1
        env = envs[0]
        assert env.kind == "a8-wrapper"
        assert env.status == "well-formed"
        assert env.version == 1
        assert env.manifest_bytes == b"MANIFEST"
        assert env.char_start == len("Visible prose here.")  # includes U+FEFF prefix
        assert env.char_end == len(text)

    def test_wrapper_chars_are_reserved_so_census_stays_quiet(self):
        text = "Visible prose here." + wrapper_text()
        d = doc(text)
        envs = find_envelopes(d)
        assert census(d, reserved_char_ranges=reserved_ranges(envs)) == []
        # ...and WITHOUT reservation the same chars would be findings.
        assert len(census(d)) > 0

    def test_truncated_wrapper_is_corrupted_but_still_reserved(self):
        full = wrapper_text(b"0123456789")
        text = "prose" + full[: len(full) - 4]  # cut mid-manifest
        envs = find_envelopes(doc(text))
        assert len(envs) == 1
        assert envs[0].status == "corrupted"
        # magic matched -> it belongs to credential reporting, not obfuscation
        assert reserved_ranges(envs) == [(5, len(text))]

    def test_vs_run_without_magic_is_not_an_envelope(self):
        text = "prose﻿" + vs_encode(b"NOTC2PA!") + " tail"
        assert find_envelopes(doc(text)) == []
        # census still sees the raw material (BOM + selectors)
        assert len(census(doc(text))) > 0

    def test_plain_bom_is_not_an_envelope(self):
        assert find_envelopes(doc("﻿just a BOM")) == []

    def test_two_wrappers_are_both_found_and_flagged(self):
        text = wrapper_text(b"one") + "middle" + wrapper_text(b"two")
        envs = find_envelopes(doc(text))
        assert len(envs) == 2
        assert all("multiple" in p for env in envs for p in env.problems)

    def test_trailing_selectors_beyond_declared_length_stay_unreserved(self):
        text = "p" + wrapper_text(b"ok") + vs_encode(b"\x01\x02")
        d = doc(text)
        envs = find_envelopes(d)
        assert len(envs) == 1
        leftover = census(d, reserved_char_ranges=reserved_ranges(envs))
        assert [f.kind for f in leftover] == ["variation-selector"] * 2


class TestA9Armour:
    def test_markdown_comment_with_url_reference(self):
        text = ("<!-- -----BEGIN C2PA MANIFEST----- "
                "https://example.com/m.c2pa "
                "-----END C2PA MANIFEST----- -->\n# Doc\nBody.\n")
        envs = find_envelopes(doc(text))
        assert len(envs) == 1
        env = envs[0]
        assert env.kind == "a9-armour"
        assert env.manifest_url == "https://example.com/m.c2pa"
        assert env.manifest_bytes is None  # external URL is reported, never fetched

    def test_data_uri_manifest_is_decoded(self):
        import base64
        payload = base64.b64encode(b"jumbf-store").decode()
        text = (f"# Doc\n\n<!-- -----BEGIN C2PA MANIFEST----- "
                f"data:application/c2pa;base64,{payload} "
                f"-----END C2PA MANIFEST----- -->\n")
        envs = find_envelopes(doc(text))
        assert envs[0].manifest_bytes == b"jumbf-store"

    def test_prose_mentioning_delimiter_once_is_not_an_envelope(self):
        text = "The delimiter -----BEGIN C2PA MANIFEST----- is used by C2PA."
        assert find_envelopes(doc(text)) == []


class TestAssessment:
    def test_without_official_tooling_status_is_present_unchecked(self):
        env = find_envelopes(doc("x" + wrapper_text(b"m")))[0]
        result = assess(env, official_tool_available=False)
        assert result.credential_status == "present-unchecked"
        assert "unsupported" in result.note.lower()

    def test_corrupted_wrapper_assesses_as_malformed(self):
        full = wrapper_text(b"0123456789")
        env = find_envelopes(doc(full[:-4]))[0]
        result = assess(env, official_tool_available=False)
        assert result.credential_status == "malformed"

    def test_no_tampering_language_without_binding_check(self):
        # "Tampered" is only ever justified by a content-binding mismatch,
        # which V1 cannot check. The word must not appear in any assessment.
        for env in find_envelopes(doc("x" + wrapper_text(b"m"))):
            result = assess(env, official_tool_available=False)
            assert "tamper" not in result.note.lower()
            assert "tamper" not in result.credential_status
