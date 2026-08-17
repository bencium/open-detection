"""The inspection pipeline: one function that runs the stages in order.

Reading order IS the data flow (docs/ARCHITECTURE.md): envelopes are
recognized first and reserved, the census scans what remains, the
canonicalizer produces scoring-ready text with a log, windows score the
watermark, and the report applies the verdict rules.
"""

from __future__ import annotations

from .c2pa_envelope import assess, find_envelopes, reserved_ranges
from .canonicalize import canonicalize
from .document import RawDocument
from .forensics import census
from .report import InspectionReport, build_report
from .watermark import WatermarkConfig, default_lab_config
from .windows import score_windows, whitespace_tokenize


def inspect_document(doc: RawDocument, config: WatermarkConfig | None = None,
                     tokenize=None) -> InspectionReport:
    config = config or default_lab_config()
    tokenize = tokenize or whitespace_tokenize

    envelopes = find_envelopes(doc)
    reserved = reserved_ranges(envelopes)
    assessments = [assess(e, official_tool_available=False) for e in envelopes]
    findings = census(doc, reserved_char_ranges=reserved)
    canonical = canonicalize(doc, drop_char_ranges=reserved)
    document_result, window_scores = score_windows(tokenize(canonical.text), config)

    label = (f"gumbel-exact/context={config.context_width}/"
             f"tokenizer=word-crc32 (self-owned lab key)")
    return build_report(
        source=doc.source, findings=findings, transforms=list(canonical.transforms),
        envelopes=envelopes, assessments=assessments,
        document_result=document_result, window_scores=window_scores,
        config_label=label)
