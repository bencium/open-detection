"""Evaluation lab: corpus generation and the PRD acceptance criteria as tests.

Each test here IS one of PRD-V1 §13's acceptance criteria, run on lab-generated
material: detection on self-watermarked text, obfuscation survival
(canonicalization wins, integrity flips), honest silence on plain text, and
survival-map localization after a partial rewrite.
"""

from aidetect.provenance.document import RawDocument
from aidetect.provenance.inspect import inspect_document
from aidetect.provenance.lab import (
    partial_rewrite,
    plant_homoglyphs,
    plant_zero_widths,
    pseudo_vocabulary,
    render_plain_text,
    render_watermarked_text,
)
from aidetect.provenance.watermark import WatermarkConfig

CFG = WatermarkConfig(key=b"unit-test-key", context_width=4)


def inspect_text(text: str):
    doc = RawDocument.from_bytes(text.encode("utf-8"), source="<lab>")
    return inspect_document(doc, config=CFG)


class TestCorpusBuildingBlocks:
    def test_vocabulary_is_deterministic_and_unique(self):
        a = pseudo_vocabulary(n=500, seed=13)
        b = pseudo_vocabulary(n=500, seed=13)
        assert a == b
        assert len(set(a)) == 500

    def test_watermarked_text_is_reproducible(self):
        assert render_watermarked_text(CFG, n_words=50, seed=1) == \
            render_watermarked_text(CFG, n_words=50, seed=1)

    def test_planters_change_text_but_not_words(self):
        text = render_plain_text(n_words=100, seed=2)
        zw = plant_zero_widths(text, seed=3)
        hg = plant_homoglyphs(text, seed=3)
        assert zw != text and hg != text
        assert zw.replace("​", "").replace("⁠", "") == text


class TestAcceptanceCriteria:
    def test_watermarked_text_is_detected(self):
        r = inspect_text(render_watermarked_text(CFG, n_words=600, seed=11))
        assert r.provenance == "DETECTED"
        assert r.integrity == "CLEAN"

    def test_plain_text_is_no_signal_and_clean(self):
        r = inspect_text(render_plain_text(n_words=600, seed=12))
        assert r.provenance == "NO_SIGNAL"
        assert r.integrity == "CLEAN"

    def test_zero_width_obfuscation_does_not_break_detection(self):
        marked = render_watermarked_text(CFG, n_words=600, seed=13)
        r = inspect_text(plant_zero_widths(marked, seed=14))
        assert r.provenance == "DETECTED"  # canonicalization wins
        assert r.integrity == "OBFUSCATION_SUSPECTED"
        assert any(f.kind == "zero-width" for f in r.findings)

    def test_homoglyph_obfuscation_does_not_break_detection(self):
        marked = render_watermarked_text(CFG, n_words=600, seed=15)
        r = inspect_text(plant_homoglyphs(marked, seed=16))
        assert r.provenance == "DETECTED"
        assert r.integrity == "OBFUSCATION_SUSPECTED"
        assert any(f.kind in ("confusable", "mixed-script-word") for f in r.findings)

    def test_partial_rewrite_localizes_in_the_survival_map(self):
        marked = render_watermarked_text(CFG, n_words=1500, seed=17)
        edited = partial_rewrite(marked, seed=18, fraction=0.9,
                                 region=(0.35, 0.65))
        r = inspect_text(edited)
        zs = [w.result.z_score for w in r.survival_map]
        middle = min(zs)
        edges = max(zs[0], zs[-1])
        assert edges > middle + 2.0  # untouched regions carry visibly more signal
