# open-detection V1 — Text Provenance Inspector (vertical slice)

Build contract for the first release. This narrows `prd.md` (the long-term vision) to one
complete vertical slice, buildable in roughly 35–45 hours. Where the two documents
disagree, this one wins for V1.

## 1. Objective

One command — `aidetect inspect FILE` — that examines a UTF-8 text file and reports,
with character-offset precision:

1. hidden-character forensics (deterministic, no guessing),
2. a keyed watermark score for one self-owned SynthID configuration, drawn as a
   survival map,
3. Content Credentials (C2PA) status, honestly bounded by what official tooling
   can validate.

It shows provenance evidence and its location. It never claims to know who wrote
the text.

## 2. Scope

**In:** CLI `inspect` with JSON output and `--html`; UTF-8 `.txt` (`.md` treated as
plain text); deterministic Unicode forensics; one watermark configuration; one
survival-map scale; time-boxed C2PA check; bounded, fully labeled evaluation corpus.

**Out (deferred, not abandoned — see `prd.md`):** `POST /inspect` and all server
surfaces; every remote adapter; HTML parsing; stylometry, typographic-sterility,
humanizer-fingerprint, paraphrase-artifact and typo-pattern heuristics; Bayesian
detector training; Hungarian calibration; multi-scale window fusion, quote
recognition, change-point detection; translation/paraphrase transformation ladder;
Claude output archive; any universal false-positive-rate claim; private provider
watermark detection; C2PA cryptography implemented by us.

The V1 trust boundary is simple: local files enter the process, nothing leaves the
machine. External manifest URLs discovered inside a file are reported but never
fetched.

## 3. Pipeline

```
raw bytes ──► UTF-8 decode (malformed input rejected with a visible error)
   │              raw-to-canonical offset mapping maintained end to end
   │
   ├─ Stage 0a  C2PA ENVELOPE RECOGNITION (before any obfuscation judgment)
   │            C2PA 2.4 A.8 encodes plain-text credentials as a zero-width
   │            marker followed by Unicode variation selectors — the same
   │            characters the forensic census treats as laundering. A
   │            syntactically valid envelope is recognized and RESERVED first;
   │            its characters are reported under credential findings, not
   │            obfuscation. Only the remainder is scanned for anomalies.
   │            (The spec marks this text mechanism as under review.)
   │
   ├─ Stage 0b  FORENSIC CENSUS on the remaining raw text — deterministic only:
   │            zero-width characters, unexpected variation selectors, bidi
   │            controls, suspicious mixed-script words, UTS#39 confusables,
   │            exotic spaces. Every finding located by raw byte offset and
   │            canonical character offset.
   │
   ├─ Stage 1   CANONICALIZE — NFC, strip zero-widths, map confusables;
   │            every transform logged; offsets preserved.
   │
   ├─ Stage 2   WINDOWS — one scale: 512 tokens, 256-token stride.
   │
   ├─ Stage 3   WATERMARK SCORING — one fixed (model, tokenizer, SynthID
   │            configuration) triple, self-owned key, English, training-free
   │            detector. The minimum useful sample length is measured on the
   │            V1 corpus and published in the README and in every report.
   │
   └─ Stage 4   REPORT — JSON + HTML with survival map.
```

## 4. Verdict model

Two orthogonal axes, per window and per document:

- **provenance:** `VERIFIED` / `DETECTED` / `INDETERMINATE` / `NO_SIGNAL`
- **integrity:** `CLEAN` / `OBFUSCATION_SUSPECTED`

Credentials are reported on two separate fields, because a valid credential does
not by itself prove AI involvement:

- **credential_status:** `absent` · `present-unchecked` · `valid` ·
  `binding-mismatch` · `untrusted-signer` · `malformed` · `unsupported`
- **ai_disclosure:** `present` · `absent` · `unknown`

Rules:

- `VERIFIED` requires **both** a `valid` credential **and** an applicable
  AI-generation / digital-source disclosure (or, in later versions, an official
  provider verifier confirmation).
- Only a **content-binding mismatch** justifies a tampering finding. An
  untrusted signer, an offline-unverifiable certificate, an unavailable external
  manifest, an unsupported format or a malformed wrapper are each reported as
  exactly what they are — never as "tampered."
- An unsigned file is reported as "no credential found," never as "credential
  stripped." Without a prior version, an external record, or a policy requiring
  credentials, stripping cannot be inferred.
- `NO_SIGNAL` is explicitly not a claim of human authorship; the report schema
  carries this sentence verbatim.
- `DETECTED` applies only to the one supported self-owned configuration; the
  report names the configuration it was checked against.

## 5. C2PA (time-boxed: one evening)

Attempt validation with an **official C2PA library/tool only** against real
C2PA 2.4 text fixtures. If official tooling cannot validate text-embedded
credentials yet, report `CREDENTIAL_PRESENT_VALIDATION_UNSUPPORTED` and stop
there — no `VERIFIED`, no `binding-mismatch`, no tampering language. We do not
implement C2PA cryptography ourselves under any circumstances.

External manifest URLs are surfaced in findings but never fetched. (A future
server version that fetches them needs private-network blocking, redirect and
size limits, and timeouts, because a crafted file could otherwise make the
server contact an internal address. Out of scope here; recorded so it is not
forgotten.)

## 6. Provider registry (V1: data file only)

Two independent axes — deployment and verifiability are different questions:

- **deployment_status:** `documented-deployed` · `announced` · `not-documented` · `suspected`
- **verification_status:** `local` · `official-api` · `official-portal` · `unavailable`

| Provider | Watermark family | deployment_status | verification_status |
|---|---|---|---|
| Anthropic | SynthID-Text-style, private key | documented-deployed | unavailable (API announced) |
| Google | SynthID-Text, private production keys | documented-deployed | official-portal |
| OpenAI (text) | none documented | not-documented | unavailable |
| Self / custom | SynthID open reference, own key | documented-deployed (ours) | local |

Each entry also records: models and dates, tokenizer and version, minimum useful
sample, known transformation robustness. The tool never claims to detect a
mechanism its provider has not documented. In V1 only `self/custom` is scored;
the registry exists so the report can say *why* the others are not.

## 7. Evaluation corpus (bounded, fully labeled)

Checked into the repo:

1. Real outputs from the supported self-watermarked configuration.
2. Real pre-2022 public-domain English prose (human baseline).
3. Planted-artifact variants of both: zero-widths, homoglyphs, mixed-script words.
4. Partial-edit variants of (1): a fraction of windows rewritten, to demonstrate
   the survival map localizing surviving signal.

Every measured rate is labeled with the exact corpus, language, model,
key/configuration, and sample-length range it was measured on. No universal
percentages.

## 8. Build order (~35–45 h)

1. **Ingestion + offsets** (~4 h) — raw-byte retention, strict UTF-8 decode,
   raw-to-canonical offset mapping. This mapping is load-bearing for everything.
2. **Forensic census** (~8 h) — Stage 0b detectors + vendored UTS#39 confusables
   data; golden-file tests where every planted artifact must be found at its
   exact offset.
3. **C2PA envelope recognition + time-boxed validation** (~4 h) — Stage 0a
   reserve-before-flag logic; official-tool validation attempt; honest fallback
   state.
4. **Canonicalizer** (~3 h) — with transform log.
5. **Watermark lab + scoring** (~10 h) — generate the corpus with the one
   configuration; training-free detector; windows; measure and publish minimum
   useful sample length.
6. **Report** (~6 h) — JSON schema, HTML with survival map, verdict rules above
   encoded as code, not prose.
7. **Evaluation run + README** (~5 h) — scoreboard for this corpus; quickstart.

## 9. Acceptance criteria

- Self-watermarked text → `DETECTED`, survival map correct; after rewriting some
  windows, the map shows signal surviving precisely in the untouched windows.
- The same file with planted zero-widths/homoglyphs → still `DETECTED`
  (canonicalization wins) and integrity flips to `OBFUSCATION_SUSPECTED`, every
  artifact located by offset.
- A file carrying a syntactically valid C2PA A.8 envelope → envelope characters
  reported as credential findings, **not** obfuscation; `credential_status` set
  by official tooling or `CREDENTIAL_PRESENT_VALIDATION_UNSUPPORTED`.
- `VERIFIED` appears only with a valid credential **plus** an AI disclosure.
- No tampering language anywhere except on a content-binding mismatch.
- Human public-domain prose → `NO_SIGNAL`, `CLEAN`, with the not-proof-of-human
  sentence present in the report.
- Malformed UTF-8 → visible refusal, not silent replacement characters.
- Every number in the scoreboard names its corpus and configuration.
- Quickstart: clone to first `inspect` in under 5 minutes on CPU.
