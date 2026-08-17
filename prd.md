# open-detection v2 — Text Provenance Forensics Engine

Product Requirements Document. Supersedes the v1 PRD (AI classifier + plagiarism scaffold).

## 1. Objective

Build a transparent, open-source, local-first **text provenance inspector**: a tool that examines a piece of text and reports the *evidence* of AI involvement — provider watermarks, cryptographic Content Credentials, hidden-character forensics, and traces of deliberate laundering — instead of a single fear-based "97% AI" score.

The product is not an "AI detector." It is a forensic instrument. It answers *"what provenance evidence does this text carry, and where?"* — and it says plainly when the answer is "none," because absence of evidence is not evidence of human authorship.

## 2. Why now (the August 2026 landscape)

- The **EU AI Act transparency obligations** took effect 2 August 2026: providers must mark AI-generated content machine-readably.
- **Anthropic** now watermarks all Claude text (models released after 2 Aug 2026) using a SynthID-Text-style statistical watermark keyed with a private key, attaches C2PA Content Credentials to supported files, and has announced a detection API.
- **Google** open-sourced SynthID-Text (reference detectors in Hugging Face Transformers); its production keys remain private.
- **OpenAI** applies C2PA + SynthID to supported images and audio with a public verification tool and API. It has **no documented text watermark** today.
- **C2PA 2.4** added Content Credentials embedding for HTML, unstructured text, and structured text (Markdown and similar) — cryptographic provenance is now a *text* concern, not just an image one.
- A market of "humanizer" and watermark-removal tools exists whose purpose is to launder these signals.

Everyone can now generate marked text; almost no one can *inspect* it honestly. That is the gap.

## 3. Philosophy (carried over from v1, sharpened)

- **Glass box.** Every verdict ships with the evidence that produced it, located by character offset.
- **Evidence hierarchy.** Cryptographic provenance > keyed watermark verification > forensic anomalies > statistical style guesses. A lower layer can never overrule a higher one, and stylometry can never, by itself, produce a positive verdict.
- **Absence is not innocence, presence is not guilt.** "No signal" does not mean human-written. A watermark proves a model *processed* text, not who authored the work or that anything dishonest happened.
- **An evasion attempt is itself a signal.** Hidden zero-width characters, mixed-alphabet lookalike letters, and paraphrase artifacts are reported as first-class findings ("obfuscation traces"), separate from the provenance verdict.
- **Local-first.** Nothing leaves the machine unless the user explicitly turns on a remote verification adapter, with a visible warning.

## 4. Users

- **Editors, newsrooms, publishers** — inspect submissions; get located evidence, not accusations.
- **Educators and integrity teams** — evidence reports that are defensible precisely because they refuse to overclaim.
- **Developers and platforms** — a local HTTP API to embed provenance checks in pipelines.
- **Researchers** — a reproducible harness for measuring watermark survival under transformation.

## 5. Threat model — what evaders do, what we hunt

| Evasion move | Observable trace | Countermeasure |
|---|---|---|
| Copy-paste as plain text | Token-choice watermarks **survive** copy-paste (they live in word choice, not formatting) | watermark scoring |
| Strip metadata / invisible characters | Statistical text watermarks survive; C2PA loss is detectable when a text container should carry credentials; suspiciously sterile typography is a weak tell | forensics census |
| Insert zero-widths / lookalike letters (homoglyphs) to break detector tokenization | Zero-width characters, mixed-script words, variation selectors, exotic spaces | forensics census flags OBFUSCATION; canonicalize-then-score defeats the attack |
| Paraphrase / second-model rewrite / round-trip translation | Watermark degrades gradually; **unchanged spans keep signal**; paraphrasers leave stylistic artifacts | overlapping-window scoring; survival map |
| Splice human + AI text | Signal strength jumps at splice boundaries | per-segment scoring + change-point detection |
| Inject typos and perturbations | Typo rate inconsistent across the document; edit-tolerant detectors still fire | forensics + robust scoring |
| "Humanizer" tools | Their own fingerprints (odd synonym choices, burstiness spikes) | weak stylometric layer only |
| Partial replacement (keep intro, rewrite middle) | Whole-document statistics wash out; windows don't | multi-scale windows (e.g. 256/512/1024 tokens) |
| Regenerate with an unwatermarked local model | Nothing reliable | report NO SIGNAL honestly — this is the hard limit |

## 6. Architecture

```
raw bytes (never pre-normalized — lossless ingestion)
 │
 ├─ Stage 0  FORENSIC SCAN — on raw text, BEFORE any normalization
 │           unicode census: zero-widths, bidi controls, variation selectors,
 │           UTS#39 confusables/homoglyphs, exotic spaces, script mixing,
 │           typographic-sterility check
 │           C2PA manifest check for text containers (HTML, Markdown, plain text
 │           per C2PA 2.4 A.7–A.9): validate signature, cert chain, hashes,
 │           AI-disclosure assertions
 │
 ├─ Stage 1  CANONICALIZE — NFC fold, strip zero-widths, map confusables;
 │           every transform logged as evidence (nothing silent)
 │
 ├─ Stage 2  SEGMENT — paragraphs, quotes/citations excluded from authorship
 │           scoring, overlapping multi-scale windows, change-point candidates
 │
 ├─ Stage 3  DETECTOR ADAPTERS (registry, pluggable; scored per segment + doc)
 │           local:   custom-synthid   (HF Transformers Mean/Bayesian detectors,
 │                                      configs you own — lab & self-marking)
 │                    stylometry       (weak layer; can never produce a positive
 │                                      verdict alone)
 │           remote (opt-in, off by default, loud "text leaves your machine"):
 │                    anthropic-verify (stub until the announced API ships)
 │                    google-verify    (stub — SynthID portal, no public API)
 │                    openai-verify    (no text mechanism documented; stub)
 │
 ├─ Stage 4  EVIDENCE FUSION — length-aware calibrated thresholds; lower
 │           layers never overrule higher ones
 │
 └─ Stage 5  REPORT — two orthogonal axes, per segment and per document
             provenance: VERIFIED / DETECTED / INDETERMINATE / NO_SIGNAL
             integrity:  CLEAN / OBFUSCATION_SUSPECTED
             plus a watermark survival map (per-window signal heat bar)
```

Verdict states, precisely:

- **VERIFIED** — cryptographic provenance (valid C2PA) or a provider's official verifier confirmed a mark. Includes an **INVALID/TAMPERED** sub-state when credentials are present but fail validation — forensically the most interesting outcome.
- **DETECTED** — a keyed watermark we can check locally scored above its calibrated threshold.
- **INDETERMINATE** — not enough text or signal to say anything (short samples, heavily factual text). Reported as such, never rounded up or down.
- **NO_SIGNAL** — nothing found. Explicitly **not** a claim of human authorship.
- **OBFUSCATION_SUSPECTED** (integrity axis, can co-occur with any of the above) — traces consistent with deliberate laundering.

## 7. Provider registry

No generic `detectWatermark()`. Each adapter is a described entry:

```
providers/<name>:
  status:               known-deployed | announced | verifiable | suspected/unknown
  modalities:           text
  models & dates:       which models, marked since when
  watermark family:     tournament / gumbel / n-gram-keyed / none documented
  tokenizer:            required tokenizer + version, if local scoring possible
  verification:         local (key required) | remote endpoint | none yet
  minimum useful sample and calibration data
  known transformation robustness
```

Current truth table (kept accurate in-repo, updated as providers move):

| Provider | Text mechanism | Status | Verifiable today |
|---|---|---|---|
| Anthropic | SynthID-Text-style, private key | known-deployed | not yet (API announced) |
| Google | SynthID-Text, private production keys | known-deployed | portal only, no public API |
| OpenAI | none documented for text | not deployed (text) | n/a |
| Self / custom | SynthID open reference, your keys | verifiable | yes, locally |

The tool never claims to detect a mechanism its provider hasn't documented.

## 8. Functional requirements (v2)

- **CLI:** `aidetect inspect FILE` — headline command. JSON to stdout; `--html report.html` for the annotated report with survival map. Existing `detect` / `plagiarism` commands remain unchanged.
- **API:** `POST /inspect` on the existing FastAPI server; same report schema as the CLI. Existing endpoints untouched.
- **Report schema:** findings list (type, severity, offsets, explanation in plain language), per-segment two-axis verdicts, survival map, transform log from canonicalization, provider registry snapshot used.
- **Config:** extends the existing YAML; `privacy.offline: true` (default) hard-gates all remote adapters.
- **Ingestion:** `.txt`, `.md`, HTML in v2 (lossless — raw bytes retained); `.docx`/`.pdf` text extraction later.
- **Plagiarism/FAISS path:** parked, untouched, still available.

## 9. Evaluation harness (the moat)

The differentiator is not any single detector — it is the corpus and the feedback loop.

1. **Watermark laboratory:** generate corpora with known SynthID configurations (HF Transformers; optionally the Rust `ruflo-watermark` crate as a fast dev-time generator — dev tooling only, not a runtime dependency) across genres, languages (EN/HU), lengths, and temperatures.
2. **Transformation ladder:** for every sample, produce graded variants — light edit → sentence restructuring → partial rewrite → paraphrase → translation → human/AI splice → obfuscation (zero-widths, homoglyphs, via the watermarks-remover red-team scripts). This measures each signal's **decay curve**.
3. **Human baseline:** pre-2022 public-domain prose (EN + HU) for false-positive measurement.
4. **Scoreboard in-repo:** every change to detection logic re-runs the suite; results committed so regressions are visible. Targets: false-positive rate ≤ 1% at the default threshold; obfuscation-flag recall ≥ 95% on planted artifacts; detection retention curves published, not summarized away.
5. **Real Claude corpus:** archive dated Claude outputs now (all post-Aug-2026 output is watermarked); they become verifiable the day Anthropic's API ships — instant integration test.

## 10. Research track (explicitly not v2)

Promising, deliberately deferred until the forensic core ships and earns them:

- **Key-agnostic proxy detection** (TTP-Detect-style relative hypothesis testing, arXiv:2603.14968): train a detector on the *class* of keyed token-selection interventions using the watermark laboratory, so provider marks can be suspected without keys. Research-grade effort; ideas only — no external code dependency.
- **Provider fingerprint atlas:** periodically probe commercial models with a stable corpus; change-point analysis over time can reveal when a provider's output distribution shifts (e.g., a watermark quietly turned on). Recurring API cost — needs an explicit budget decision.
- **LLM evidence integrator:** a model that reasons over the numeric findings (never the raw text alone) to rank hypotheses — human / direct AI / AI+editing / mixed authorship / insufficient evidence. Cheap to prototype once Stage 5 exists; prompts kept swappable.
- **Relative statistical features:** token-level surprisal profiles compared against *matched* reference corpora (same genre/language), not generic baselines.

## 11. Out of scope

- Images, audio, video, and code files (text prose only).
- Author attribution and stylometry-as-verdict.
- Any watermark-removal or laundering capability.
- Real-time streaming latency targets.

## 12. Milestones

1. **Forensic core** — Stage 0–1: unicode census, C2PA-in-text check, canonicalizer with transform log. Pure stdlib + vendored UTS#39 data. Golden-file tests.
2. **Segmentation + local watermark scoring** — Stage 2–3: windows, change-points, HF SynthID detectors, length-aware calibration.
3. **Red-team harness** — transformation ladder, scoreboard, obfuscation-flag tuning.
4. **Provider registry + remote stubs** — adapter protocol, privacy gate, Anthropic adapter ready to activate.
5. **Reporting** — two-axis verdicts, survival map, `inspect` CLI + `/inspect` endpoint, HTML report.

## 13. Acceptance criteria

- Text watermarked with a known local config → `inspect` reports DETECTED with a correct survival map.
- Same text after homoglyph/zero-width obfuscation → still DETECTED (canonicalization wins) **and** integrity flips to OBFUSCATION_SUSPECTED with each artifact located by offset.
- A Markdown/HTML file carrying valid C2PA credentials → VERIFIED; with tampered credentials → INVALID/TAMPERED.
- Human public-domain prose → NO_SIGNAL, CLEAN; the report's own wording forbids reading this as proof of human authorship.
- Real Claude output today → INDETERMINATE or NO_SIGNAL locally (honest: the key is private), with the Anthropic registry entry explaining why.
- Scoreboard runs green in CI; quickstart from clone to first `inspect` in under 5 minutes on CPU.
