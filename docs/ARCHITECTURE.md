# Architecture — open-detection V1

Scope contract: `PRD-V1.md`. This document is the live map: it must be updated
in the same PR as any structural change.

## Data flow

```
file path
  │
  ▼
RawDocument                    provenance/document.py
  raw bytes kept for life of pipeline
  strict UTF-8 decode (malformed input = visible error, never silent)
  char_to_byte / byte_to_char offset tables
  │
  ▼
C2PA envelope recognition      provenance/c2pa_envelope.py
  finds & RESERVES syntactically valid C2PA 2.4 A.8 text envelopes
  (zero-width marker + variation-selector payload) so a legitimate
  credential is never counted as obfuscation
  │
  ▼
Forensic census                provenance/forensics.py
  deterministic scan of the UNRESERVED raw text:
  zero-widths, unexpected variation selectors, bidi controls,
  mixed-script words, UTS#39 confusables, exotic spaces
  → list[Finding], each with raw byte offset + char offset
  │
  ▼
CanonicalText                  provenance/canonicalize.py
  NFC, strip zero-widths, map confusables
  every transform logged; canonical_to_raw offset table
  │
  ▼
Windows                        provenance/windows.py
  one scale: 512 tokens, 256 stride, over canonical text
  │
  ▼
Watermark scoring              provenance/watermark.py
  one self-owned SynthID-style config (fixed model+tokenizer+key)
  training-free detector with closed-form null → z, p per window
  │
  ▼
InspectionReport               provenance/report.py
  two axes: provenance × integrity, per window + document
  credential_status and ai_disclosure as separate fields
  verdict-language rules encoded HERE as code
  survival map data for JSON + HTML
  │
  ▼
CLI `aidetect inspect`         cli.py (thin wiring only)
```

## Module map

| Module | Responsibility | Depends on |
|---|---|---|
| `provenance/document.py` | lossless ingestion, strict decode, offset tables | stdlib |
| `provenance/c2pa_envelope.py` | A.8 envelope recognition + reservation; time-boxed validation via official tool or honest fallback | stdlib |
| `provenance/forensics.py` | deterministic unicode census | stdlib + vendored UTS#39 data (`provenance/data/`) |
| `provenance/canonicalize.py` | canonical text + transform log + offset table | stdlib |
| `provenance/windows.py` | overlapping windows over tokens | stdlib |
| `provenance/watermark.py` | keyed g-scoring, closed-form null, per-window stats | tokenizer (optional heavy dep, isolated here) |
| `provenance/report.py` | verdict rules, report schema, survival map, HTML | stdlib |
| `provenance/inspect.py` | pipeline orchestrator: stages in reading order | all provenance modules |
| `provenance/lab.py` | evaluation lab: corpus rendering + adversarial transforms | watermark |
| `scripts/build_corpus.py`, `scripts/run_scoreboard.py` | thin wrappers over lab.py; write `eval/` artifacts | lab |
| `provenance/report.py` | verdict rules, report schema, survival map, HTML | stdlib |
| `cli.py` | `inspect` command wiring; legacy commands lazy-import their heavy deps | click |
| legacy (`detection.py`, `plagiarism.py`, `server.py`, …) | untouched v1 scaffold; imports moved inside commands | — |

## Decisions (ADR-lite — date, decision, why)

1. **2026-08-17 — Forensics before normalization.** The v1 scaffold's
   `normalize()` collapsed whitespace on ingest, destroying the exact evidence
   this product hunts. Raw bytes are retained for the pipeline's life; nothing
   upstream of the census may transform text.
2. **2026-08-17 — Offset tables are load-bearing.** "Evidence and its location"
   is the product promise. Every stage that changes text must emit a mapping
   back to raw offsets; findings carry both raw byte and canonical char
   positions. Built first, tested hardest.
3. **2026-08-17 — Reserve C2PA envelopes before the obfuscation scan.** C2PA 2.4
   A.8 encodes plain-text credentials with the same invisible characters an
   attacker uses for laundering. Recognition runs first; reserved ranges are
   excluded from obfuscation findings and reported as credential findings.
4. **2026-08-17 — Verdict language is code.** Tampering wording only on a
   content-binding mismatch; `VERIFIED` requires valid credential + applicable
   AI disclosure; `NO_SIGNAL` carries the not-proof-of-human sentence verbatim.
   Centralized in `report.py` so no caller can improvise stronger claims.
5. **2026-08-17 — One watermark config, training-free detector.** Gumbel-style
   per-token scores have an exact closed-form null (sum of Exp(1) = Gamma(n,1)),
   so v1 needs no trained calibration model: verifiable math over an opaque
   model. Bayesian/trained detectors deferred.
6. **2026-08-17 — Stdlib-first; heavy deps quarantined in `watermark.py`.**
   Forensics/C2PA/canonicalize/report import nothing heavy, so the core stays
   installable and testable in seconds. The tokenizer/model dependency is
   isolated to one module and optional.
7. **2026-08-17 — New code in `src/aidetect/provenance/`, legacy untouched.**
   The v1 classifier scaffold (RoBERTa/plagiarism) keeps working as-is; the
   provenance slice is additive, so nothing existing can regress.
8. **2026-08-17 — Stacked PRs.** Later stages depend on earlier ones; each
   branch bases on the previous so every PR diff is exactly one feature.
9. **2026-08-17 — The V1 supported watermark configuration is word-level.**
   Tokens are whitespace words (CRC32 ids), the key is the published lab key,
   the scheme is Gumbel-exact. This keeps the entire pipeline stdlib-only and
   end-to-end testable with zero downloads. The cost, stated plainly: lab
   corpus texts are watermarked word sequences, not fluent language, and the
   config detects nothing produced by real LLMs. The HF fast-tokenizer adapter
   (`load_hf_tokenizer` / `hf_tokenize`) is in place for a future subword
   config with a real model behind the `[ml]` extra.
10. **2026-08-17 — Verdict thresholds are published constants.** ALPHA = 1e-6
    document-level, Bonferroni-corrected per window; MIN_SCORED_TOKENS = 80
    below which the verdict is INDETERMINATE regardless of p-value. Both live
    in `report.py`, appear in every report, and are owned by the evaluation
    scoreboard, not hand-tuning.
