"""Report layer: the verdict rules as code.

PRD-V1 rules pinned here:
- provenance VERIFIED needs a valid credential AND an AI disclosure — nothing
  V1 can produce, and the rule function proves it structurally.
- DETECTED needs enough scored tokens AND a p-value under the published alpha
  (with Bonferroni correction for per-window claims).
- Too few scored tokens -> INDETERMINATE no matter how small the p-value.
- integrity is a separate axis: any suspect census finding flips it.
- NO_SIGNAL always carries the not-proof-of-human sentence, verbatim.
- The word "tamper" cannot appear anywhere in a V1 report.
"""

import json

from aidetect.provenance.document import RawDocument
from aidetect.provenance.forensics import Finding
from aidetect.provenance.inspect import inspect_document
from aidetect.provenance.report import (
    MIN_SCORED_TOKENS,
    NO_SIGNAL_SENTENCE,
    integrity_verdict,
    provenance_verdict,
)
from aidetect.provenance.watermark import (
    DetectionResult,
    WatermarkConfig,
    synthetic_stream,
)
from aidetect.provenance.windows import TokenizedText

CFG = WatermarkConfig(key=b"unit-test-key", context_width=4)


def result(n=500, p=0.5):
    import math
    return DetectionResult(scored_positions=n, statistic=float(n), z_score=0.0,
                           p_value=p, log10_p=math.log10(p) if p > 0 else -400.0)


def finding(severity="suspect", kind="zero-width"):
    return Finding(kind=kind, severity=severity, char_start=0, char_end=1,
                   byte_start=0, byte_end=3, what="test finding")


class TestProvenanceRules:
    def test_no_signal_on_quiet_long_document(self):
        assert provenance_verdict("absent", "unknown", result(p=0.4), []) == "NO_SIGNAL"

    def test_detected_when_document_p_clears_alpha(self):
        assert provenance_verdict("absent", "unknown", result(p=1e-9), []) == "DETECTED"

    def test_short_text_is_indeterminate_even_with_tiny_p(self):
        weak = result(n=MIN_SCORED_TOKENS - 1, p=1e-12)
        assert provenance_verdict("absent", "unknown", weak, []) == "INDETERMINATE"

    def test_one_hot_window_detects_with_bonferroni(self):
        windows = [result(p=0.5)] * 9 + [result(p=1e-9)]
        quiet_doc = result(p=0.2)
        assert provenance_verdict("absent", "unknown", quiet_doc, windows) == "DETECTED"

    def test_window_that_fails_bonferroni_does_not_detect(self):
        windows = [result(p=0.5)] * 99 + [result(p=1e-7)]  # alpha/100 = 1e-8
        assert provenance_verdict("absent", "unknown", result(p=0.2), windows) == "NO_SIGNAL"

    def test_verified_requires_valid_credential_and_ai_disclosure(self):
        assert provenance_verdict("valid", "present", result(p=0.9), []) == "VERIFIED"
        assert provenance_verdict("valid", "absent", result(p=0.9), []) == "NO_SIGNAL"
        assert provenance_verdict("present-unchecked", "present", result(p=0.9), []) == "NO_SIGNAL"


class TestIntegrityRules:
    def test_clean_without_findings(self):
        assert integrity_verdict([]) == "CLEAN"

    def test_info_findings_stay_clean(self):
        assert integrity_verdict([finding(severity="info")]) == "CLEAN"

    def test_any_suspect_finding_flips_it(self):
        assert integrity_verdict([finding(severity="info"),
                                  finding(severity="suspect")]) == "OBFUSCATION_SUSPECTED"


class TestEndToEndReport:
    def _report(self, text, tokenize=None):
        doc = RawDocument.from_bytes(text.encode("utf-8"), source="<test>")
        return inspect_document(doc, config=CFG, tokenize=tokenize)

    def test_watermarked_tokens_yield_detected(self):
        ids = synthetic_stream(CFG, n_tokens=400, seed=5)
        fake_tokenize = lambda text: TokenizedText(
            ids=ids, offsets=[(0, 1)] * len(ids))
        r = self._report("irrelevant visible text", tokenize=fake_tokenize)
        assert r.provenance == "DETECTED"
        assert len(r.survival_map) >= 1

    def test_short_clean_text_is_indeterminate_and_clean(self):
        r = self._report("A short and perfectly ordinary sentence.")
        assert r.provenance == "INDETERMINATE"
        assert r.integrity == "CLEAN"

    def test_planted_zwsp_flips_integrity_only(self):
        r = self._report("A short and per​fectly ordinary sentence.")
        assert r.integrity == "OBFUSCATION_SUSPECTED"
        assert r.provenance == "INDETERMINATE"

    def test_repetitive_text_is_honestly_indeterminate(self):
        # 400 words but only one repeated bigram: repeated-context masking
        # leaves almost nothing scorable, and the honest verdict is
        # INDETERMINATE, not a confident NO_SIGNAL.
        r = self._report("Plain text " * 200)
        assert r.provenance == "INDETERMINATE"

    def test_json_carries_the_honesty_sentence_and_no_tampering_language(self):
        r = self._report(" ".join(f"word{i}" for i in range(400)))
        payload = r.to_json()
        parsed = json.loads(payload)
        assert parsed["provenance"] == "NO_SIGNAL"
        assert NO_SIGNAL_SENTENCE in payload
        assert "tamper" not in payload.lower()

    def test_html_renders_survival_map(self):
        r = self._report("word " * 600)
        html = r.to_html()
        assert "survival" in html.lower()
        assert "<html" in html.lower()

    def test_transforms_and_findings_are_reported_with_offsets(self):
        r = self._report("ab​cd")
        parsed = json.loads(r.to_json())
        assert parsed["findings"][0]["char_start"] == 2
        assert parsed["transforms"][0]["kind"] == "removed-invisible"

    def test_c2pa_envelope_is_credential_not_obfuscation(self):
        vs = "".join(chr(0xFE00 + b) if b < 16 else chr(0xE0100 + b - 16)
                     for b in b"C2PATXT\x00" + bytes([1]) + (2).to_bytes(4, "big") + b"mm")
        r = self._report("Visible body text here." + "﻿" + vs)
        assert r.integrity == "CLEAN"
        assert r.credential_status == "present-unchecked"
        assert r.ai_disclosure == "unknown"

    def test_no_credential_reads_absent_never_stripped(self):
        r = self._report("Nothing embedded here at all.")
        assert r.credential_status == "absent"
        assert "stripped" not in r.to_json().lower()
