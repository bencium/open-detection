"""Windowed scoring: one scale (512 tokens, 256 stride), signal localization.

A whole-document statistic washes out a partially rewritten document; windows
are how the survival map can say WHERE signal survived. These tests pin the
window geometry, the char-span mapping, and the localization property itself:
splice watermarked and unwatermarked halves and the early windows must light
up while the late ones stay dark.
"""

from aidetect.provenance.watermark import WatermarkConfig, synthetic_stream
from aidetect.provenance.windows import (
    TokenizedText,
    score_windows,
    token_windows,
    whitespace_tokenize,
)

CFG = WatermarkConfig(key=b"unit-test-key", context_width=4)


class TestWindowGeometry:
    def test_standard_overlapping_windows(self):
        assert token_windows(1000, size=512, stride=256) == [
            (0, 512), (256, 768), (512, 1000)]

    def test_short_document_is_one_window(self):
        assert token_windows(300, size=512, stride=256) == [(0, 300)]

    def test_exact_fit_has_no_stub_window(self):
        assert token_windows(512, size=512, stride=256) == [(0, 512)]

    def test_empty_document(self):
        assert token_windows(0) == []


class TestWhitespaceTokenizer:
    def test_offsets_point_at_the_words(self):
        t = whitespace_tokenize("ab cd  ef")
        assert t.offsets == [(0, 2), (3, 5), (7, 9)]
        assert len(t.ids) == 3

    def test_ids_are_stable_across_runs_and_processes(self):
        a = whitespace_tokenize("same words same ids")
        b = whitespace_tokenize("same words same ids")
        assert a.ids == b.ids
        assert a.ids[0] == a.ids[2]  # "same" == "same"


class TestScoreWindows:
    def _spliced(self):
        marked = synthetic_stream(CFG, n_tokens=400, seed=11, watermarked=True)
        plain = synthetic_stream(CFG, n_tokens=400, seed=12, watermarked=False)
        ids = marked + plain
        offsets = [(i, i + 1) for i in range(len(ids))]
        return TokenizedText(ids=ids, offsets=offsets)

    def test_signal_localizes_to_the_watermarked_half(self):
        doc, windows = score_windows(self._spliced(), CFG, size=128, stride=64)
        first, last = windows[0], windows[-1]
        assert first.result.p_value < 1e-6
        assert last.result.p_value > 1e-3
        assert first.result.z_score > last.result.z_score

    def test_windows_carry_char_spans_from_offsets(self):
        _, windows = score_windows(self._spliced(), CFG, size=128, stride=64)
        w = windows[0]
        assert w.char_start == 0
        assert w.char_end == 128  # dummy offsets: one char per token

    def test_document_level_result_is_also_returned(self):
        doc, _ = score_windows(self._spliced(), CFG, size=128, stride=64)
        # 400 of 800 tokens watermarked: the whole-doc stat still fires here,
        # but windows are what tell you WHERE.
        assert doc.scored_positions > 700

    def test_empty_tokenization(self):
        doc, windows = score_windows(TokenizedText(ids=[], offsets=[]), CFG)
        assert windows == []
        assert doc.p_value == 1.0
