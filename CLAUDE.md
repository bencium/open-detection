# open-detection — agent working rules

Text provenance inspector. Build contract: `PRD-V1.md` (wins over `prd.md`, the
long-term vision). Architecture and decisions: `docs/ARCHITECTURE.md`.

## Non-negotiable workflow

- **Tests first or alongside, always.** The tests are the readable spec — the
  reviewer reads tests to understand behavior, not the implementation. Every
  behavior change lands with the test that pins it, in the same commit or PR.
- **Maintain the map.** Any structural change (new module, moved responsibility,
  new dependency, changed data flow) updates `docs/ARCHITECTURE.md` in the same
  PR. If the map and the code disagree, that is a bug in the PR.
- **One feature = one branch = one PR.** Branches stack (each feature branches
  off the previous, PR base = previous branch) so every PR diff is one feature.
  Merge in order.
- **End-of-run walkthrough.** Every long autonomous run ends with: what changed,
  why, and what to flag for human judgment.

## Project invariants

- Forensics run on raw bytes BEFORE any normalization. Never normalize first.
- Every finding carries both a raw byte offset and a canonical character offset.
- Verdict language rules are encoded in `provenance/report.py`, not prose:
  "tampered" only on a C2PA content-binding mismatch; `VERIFIED` only with a
  valid credential plus an AI disclosure; `NO_SIGNAL` is never a claim of human
  authorship.
- No watermark-removal or laundering capability, ever.
- New V1 code lives in `src/aidetect/provenance/`; the legacy classifier and
  plagiarism modules stay untouched.
- Stdlib-first: forensics, C2PA envelope, canonicalizer and report must not
  import heavy dependencies. Only the watermark lab may (optionally).
- Nothing leaves the machine. External URLs found in files are reported, never
  fetched.

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # light; ml extras NOT needed for provenance tests
python3 -m pytest tests/ -q      # run everything
python3 -m aidetect.cli inspect samples/text.txt
```
