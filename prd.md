# Open AI/Plagiarism Detector — Product Requirements Document

## 1. Objective
Build a transparent, open-source AI-origin and plagiarism detection toolkit that prioritizes low false positives, user control, and privacy. Ship a CLI + API with reproducible evals so institutions can self-host and tune thresholds instead of relying on fear-based black boxes.

## 1.1 Strategic Philosophy
We position this project as the **"Anti-Black Box"** alternative to commercial "AI Doomer" companies.
- **Glass Box vs. Black Box:** We provide evidence and open logic (RoBERTa, Jaccard) rather than a single, obscure "truth" score.
- **Tunable Thresholds:** We empower users to set their own risk tolerance (precision vs. recall) rather than imposing a hidden "God Mode" judgment.
- **Privacy First:** Local-first execution ensures data sovereignty; no uploading unpublished work to the cloud.
- **Distinct Concerns:** We clearly separate objective plagiarism ("text matches source") from subjective AI probability ("text looks statistical"), avoiding the conflation common in commercial tools.

## 2. Users & Use Cases
- **Educators / Academic integrity teams:** Check assignments for AI-generated text and direct plagiarism; export annotated evidence.
- **Editors / Newsrooms:** Verify originality of submissions; flag AI-heavy passages for rewrite.
- **Developers / Legal / Enterprises:** Embed detection in workflows; run locally for privacy; integrate with DLP.
- **Researchers:** Benchmark detectors and contribute datasets/models.

## 3. Scope (v1)
- Text-focused (English-first; multilingual optional module).
- Inputs: plain text, DOCX, PDF (text layer), Markdown; per-chunk size ≤ 8k tokens.
- Outputs: per-chunk AI likelihood (0–1), binary recommendation with threshold, highlighted spans, plagiarism matches with sources, JSON + HTML + CLI stdout.
- Interfaces: CLI, REST API (FastAPI), Python SDK stub.
- Privacy: local-first; optional remote model endpoints configurable.
- Licensing: code under MIT/Apache-2.0; optional GPL modules isolated.

## 4. Out of Scope (v1)
- Image/audio/video detection.
- Stylometry-based author attribution.
- Watermark detection of proprietary models.
- Real-time streaming latency targets (<200ms) — focus on batch.

## 5. Success Metrics
- False positive rate (human flagged as AI) ≤ 1% at ≥ 85% recall on internal benchmark.
- Plagiarism: ≥ 0.8 precision / 0.8 recall on PAN-like datasets for near-duplicate detection.
- Throughput: 50k tokens/min on a single consumer GPU or CPU-only fallback at 10k tokens/min.
- Usability: < 5 min from clone to first detection (documented quickstart); CLI exit codes reliable.
- Transparency: public eval scripts and leaderboard; reproducible seeds.

## 6. Functional Requirements
- **Normalization:** language detect, sentence split, Unicode fold, remove boilerplate; chunking with overlap.
- **AI-origin classifier:** load default open-weight model; allow custom checkpoints; return per-span scores; configurable threshold.
- **Plagiarism:** shingling/winnowing + MinHash; semantic search via embeddings + FAISS/ScaNN; show top-k matches with offsets and similarity scores.
- **Adversarial defense:** optional robustness mode trained on “humanizer” transformations; toggle in config.
- **Reporting:** HTML and JSON with highlighted spans; CLI pretty table; include model + threshold metadata.
- **API:** `/health`, `/detect`, `/plagiarism`, `/combined`; accept file upload or text body; batch endpoints.
- **CLI:** `detect file.txt`, `plagiarism file.txt`, `combined file.txt --html report.html`; config via `--config` or env vars.
- **Config:** single YAML with model paths, thresholds, chunk sizes, plagiarism index locations, privacy flags.
- **Storage:** optional local plagiarism index directory; no document retention unless `--cache` is set.

## 7. Non-Functional Requirements
- **Privacy/Security:** No outbound network calls by default; redact PII in logs; opt-in telemetry only.
- **Reliability:** Deterministic seeds; graceful degradation if GPU missing; timeouts per request.
- **Performance:** Streaming chunk evaluation to keep memory bounded; multiprocessing for throughput.
- **Observability:** Structured logs; metrics endpoints (Prometheus); request IDs in responses.

## 8. Data & Models
- **Human corpus:** Public-domain essays/news/blogs; ESL set for robustness.
- **AI corpus:** Outputs from GPT-4o, Claude, Gemini at varied temperatures; include “humanized” paraphrases.
- **Embeddings:** `bge-large-en` or similar Apache-2.0; multilingual via `bge-m3`.
- **Classifier start:** RoBERTa-base detector fine-tuned; optionally ensemble with Llama Guard logits.
- **Plagiarism index:** Local FAISS over sentence embeddings; configurable external corpora paths.

## 9. Risks & Mitigations
- **High false positives:** expose thresholds; default conservative; publish evals; add human-in-the-loop guidance.
- **License contamination (GPL):** sandbox GPL modules (e.g., JPlag) behind optional flag/process boundary.
- **Adversarial “humanizers”:** include augmented training; periodic regression tests with popular tools.
- **Dataset bias:** diversify human corpus; track per-domain metrics; allow community submissions.

## 10. Milestones
- **Week 1–2:** Baseline detector + CLI/API; local-only; simple JSON/CLI output.
- **Week 3–4:** Plagiarism pipeline (winnowing + FAISS); HTML report; config system.
- **Week 5–6:** Robustness training; multilingual option; public benchmark scripts + docs.
- **Week 7+:** Integrations (VS Code, Docs add-on), packaging (Docker/pip), community leaderboard.

## 11. Acceptance Criteria
- `detect` and `/detect` return probabilities, recommendation, and spans on sample texts.
- `plagiarism` returns at least k=3 matches with offsets from a seeded index.
- `combined` endpoint merges both with consistent request/response schema.
- Quickstart succeeds end-to-end on CPU-only machine; tests cover core pipelines and API happy path.

