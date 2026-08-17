"""The report layer: verdict rules as code, JSON and HTML rendering.

Every wording rule from PRD-V1 lives here and only here, so no caller can
improvise a stronger claim than the evidence allows:
- VERIFIED requires a valid credential AND an applicable AI disclosure.
- DETECTED requires enough scored tokens and the published alpha, Bonferroni-
  corrected for window claims.
- Too little text is INDETERMINATE regardless of p-value.
- NO_SIGNAL always ships with the not-proof-of-human sentence.
- No tampering vocabulary exists in V1 output at all: only a C2PA
  content-binding mismatch could ever justify it, and V1 cannot check one.
"""

from __future__ import annotations

import html as html_lib
import json
from dataclasses import asdict, dataclass

from .c2pa_envelope import CredentialAssessment, TextEnvelope
from .canonicalize import Transform
from .forensics import Finding
from .watermark import DetectionResult
from .windows import WindowScore

ALPHA = 1e-6  # published document-level false-positive budget
# Below this many scored tokens the exact null is real but the evidence is
# intrinsically weak (short/repetitive text). Published, and revisited by the
# evaluation scoreboard rather than hand-tuned.
MIN_SCORED_TOKENS = 80

NO_SIGNAL_SENTENCE = ("No provenance signal was found. This is NOT evidence "
                      "that a human wrote the text: unmarked models, heavy "
                      "editing, or translation all leave no signal.")

VERDICT_EXPLANATIONS = {
    "VERIFIED": "a validated credential with an explicit AI disclosure",
    "DETECTED": "the supported keyed watermark scored above the published threshold",
    "INDETERMINATE": "too little scorable text to say anything either way",
    "NO_SIGNAL": NO_SIGNAL_SENTENCE,
}


def provenance_verdict(credential_status: str, ai_disclosure: str,
                       document: DetectionResult,
                       window_results: list[DetectionResult]) -> str:
    if credential_status == "valid" and ai_disclosure == "present":
        return "VERIFIED"
    if document.scored_positions < MIN_SCORED_TOKENS:
        return "INDETERMINATE"
    if document.p_value <= ALPHA:
        return "DETECTED"
    window_alpha = ALPHA / max(1, len(window_results))
    scorable = [w for w in window_results if w.scored_positions >= MIN_SCORED_TOKENS]
    if any(w.p_value <= window_alpha for w in scorable):
        return "DETECTED"
    return "NO_SIGNAL"


def integrity_verdict(findings: list[Finding]) -> str:
    if any(f.severity == "suspect" for f in findings):
        return "OBFUSCATION_SUSPECTED"
    return "CLEAN"


@dataclass(frozen=True)
class InspectionReport:
    source: str
    provenance: str
    integrity: str
    credential_status: str  # absent | present-unchecked | valid | malformed | ...
    ai_disclosure: str  # present | absent | unknown
    credential_notes: tuple[str, ...]
    findings: tuple[Finding, ...]
    transforms: tuple[Transform, ...]
    envelopes: tuple[TextEnvelope, ...]
    document_result: DetectionResult
    survival_map: tuple[WindowScore, ...]
    config_label: str

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "provenance": self.provenance,
            "provenance_meaning": VERDICT_EXPLANATIONS[self.provenance],
            "integrity": self.integrity,
            "credential_status": self.credential_status,
            "ai_disclosure": self.ai_disclosure,
            "credential_notes": list(self.credential_notes),
            "watermark": {
                "config": self.config_label,
                "scored_tokens": self.document_result.scored_positions,
                "minimum_useful_tokens": MIN_SCORED_TOKENS,
                "alpha": ALPHA,
                "z_score": round(self.document_result.z_score, 3),
                "log10_p": round(self.document_result.log10_p, 3),
            },
            "survival_map": [
                {
                    "char_start": w.char_start, "char_end": w.char_end,
                    "scored_tokens": w.result.scored_positions,
                    "z_score": round(w.result.z_score, 3),
                    "log10_p": round(w.result.log10_p, 3),
                }
                for w in self.survival_map
            ],
            "findings": [asdict(f) for f in self.findings],
            "transforms": [asdict(t) for t in self.transforms],
            "envelopes": [
                {
                    "kind": e.kind, "status": e.status,
                    "char_start": e.char_start, "char_end": e.char_end,
                    "manifest_url": e.manifest_url,
                    "problems": list(e.problems),
                }
                for e in self.envelopes
            ],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def to_html(self) -> str:
        d = self.to_dict()
        bars = []
        for w in d["survival_map"]:
            # bar height from evidence strength; -log10 p of 12+ is a full bar
            strength = min(1.0, max(0.0, -w["log10_p"] / 12.0))
            blocks = "█" * max(1, round(strength * 8)) if w["scored_tokens"] else "·"
            bars.append(
                f"<div class='w'><span class='bar'>{blocks}</span> "
                f"chars {w['char_start']}–{w['char_end']} · "
                f"z={w['z_score']} · log10(p)={w['log10_p']} · "
                f"{w['scored_tokens']} tokens</div>")
        finding_rows = "".join(
            f"<li><b>{html_lib.escape(f['kind'])}</b> ({f['severity']}) at chars "
            f"{f['char_start']}–{f['char_end']}: {html_lib.escape(f['what'])}</li>"
            for f in d["findings"])
        notes = "".join(f"<li>{html_lib.escape(n)}</li>" for n in d["credential_notes"])
        return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Provenance inspection — {html_lib.escape(self.source)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:52rem;margin:2rem auto;
padding:0 1rem}}.verdict{{font-size:1.4rem}}.w{{font-family:ui-monospace,monospace;
white-space:pre}}.bar{{color:#2563eb}}</style></head><body>
<h1>Provenance inspection</h1>
<p><i>{html_lib.escape(self.source)}</i></p>
<p class="verdict">Provenance: <b>{self.provenance}</b> · Integrity:
<b>{self.integrity}</b></p>
<p>{html_lib.escape(d["provenance_meaning"])}</p>
<h2>Watermark survival map</h2>
<p>Checked against configuration <code>{html_lib.escape(self.config_label)}</code>
(needs ≥{MIN_SCORED_TOKENS} scorable tokens; alpha {ALPHA}).</p>
{"".join(bars) or "<p>No scorable windows.</p>"}
<h2>Credential</h2>
<p>Status: <b>{self.credential_status}</b> · AI disclosure:
<b>{self.ai_disclosure}</b></p><ul>{notes}</ul>
<h2>Forensic findings</h2>
<ul>{finding_rows or "<li>None.</li>"}</ul>
<h2>Canonicalization log</h2>
<p>{len(self.transforms)} transform(s) applied before scoring; every one is in
the JSON report with exact offsets.</p>
</body></html>"""


def build_report(source: str, findings, transforms, envelopes,
                 assessments: list[CredentialAssessment],
                 document_result: DetectionResult,
                 window_scores: list[WindowScore],
                 config_label: str) -> InspectionReport:
    if envelopes:
        # weakest status wins the headline; each note is preserved
        order = ["malformed", "present-unchecked", "valid"]
        statuses = [a.credential_status for a in assessments]
        credential_status = next((s for s in order if s in statuses), statuses[0])
        ai_disclosure = "unknown"  # only real validation could read assertions
    else:
        credential_status, ai_disclosure = "absent", "unknown"
    return InspectionReport(
        source=source,
        provenance=provenance_verdict(
            credential_status, ai_disclosure, document_result,
            [w.result for w in window_scores]),
        integrity=integrity_verdict(findings),
        credential_status=credential_status,
        ai_disclosure=ai_disclosure,
        credential_notes=tuple(a.note for a in assessments),
        findings=tuple(findings),
        transforms=tuple(transforms),
        envelopes=tuple(envelopes),
        document_result=document_result,
        survival_map=tuple(window_scores),
        config_label=config_label,
    )
