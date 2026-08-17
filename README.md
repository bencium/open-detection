# open-detection

A transparent, local-first **text provenance inspector**. Point it at a text
file and it reports the *evidence* of AI involvement — watermark signal and
where it survives, hidden characters, Content Credentials — instead of a
fear-based "97% AI" score.

```bash
python3 -m aidetect.cli inspect essay.txt              # JSON evidence report
python3 -m aidetect.cli inspect essay.txt --html report.html   # + survival map
```

It never claims to know who wrote a text. Verdicts are deliberately narrow:

- **Provenance:** `VERIFIED` / `DETECTED` / `INDETERMINATE` / `NO_SIGNAL` —
  and `NO_SIGNAL` explicitly is *not* evidence a human wrote it.
- **Integrity:** `CLEAN` / `OBFUSCATION_SUSPECTED` — an attempt to *hide*
  provenance (invisible characters, lookalike letters) is itself evidence,
  reported with exact character offsets.

## Why this exists (August 2026)

Anthropic now watermarks all Claude text with a private-key statistical
watermark; Google's SynthID-Text works the same way; C2PA 2.4 Content
Credentials can live inside plain text and Markdown; and the EU AI Act
requires machine-readable marking of AI content. Everyone can generate marked
text — almost no one can *inspect* it honestly. Commercial detectors answer
with a black-box score. This tool answers with located, explained evidence.

## What it does today (V1)

1. **Forensic census** on the raw bytes, before any normalization: zero-width
   characters, direction controls, TAG characters, out-of-place variation
   selectors, exotic spaces, mixed-alphabet words and lookalike letters
   (vendored Unicode UTS#39 data) — each finding located by byte and character
   offset with a plain-language explanation.
2. **Content Credentials (C2PA 2.4) in text**: recognizes both the invisible
   A.8 wrapper and A.9 ASCII-armour blocks in Markdown. A legitimate
   credential is *reserved* so it is never reported as obfuscation. Without
   official validation tooling the status is honestly `present-unchecked` —
   this tool never implements C2PA cryptography itself, never fetches external
   manifest URLs, and never says "tampered" (only a content-binding check
   could justify that word).
3. **Keyed watermark scoring** with an exact analytic null (no trained
   calibration model): per-window survival map showing *where* signal
   survives, e.g. after someone rewrote the middle of a document.
4. **Canonicalize-then-score**: laundering tricks (zero-widths, homoglyphs)
   are stripped/mapped — with every transform logged — before scoring, so they
   flip the integrity verdict *without* breaking detection. Measured on the
   checked-in corpus: 20/20 obfuscated docs still detected.

## What it honestly cannot do

- **It cannot detect Claude, Gemini or ChatGPT text.** Provider watermark keys
  are private; only their verifiers can check them (Anthropic has announced a
  detection API — an adapter slot is waiting). The V1 supported configuration
  is a **self-owned, word-level lab config** — real detection math, published
  key, pseudo-English corpus. See `eval/SCOREBOARD.md` for exactly what was
  measured and on what.
- **It cannot prove human authorship.** Nothing can.
- Statistical "AI-style" classifiers are deliberately absent: they are weak
  evidence and V1 refuses to headline them. (The legacy classifier/plagiarism
  scaffold from v0 still exists behind its original commands.)

## Quickstart

```bash
git clone https://github.com/bencium/open-detection.git && cd open-detection
python3 -m venv .venv && source .venv/bin/activate
pip install click pyyaml pytest        # inspect needs nothing heavier
PYTHONPATH=src python3 -m aidetect.cli inspect samples/text.txt
python3 -m pytest -q                   # 115 tests, the readable spec
```

Evaluation corpus and scoreboard (all rates labeled, nothing universal):

```bash
python3 scripts/build_corpus.py && python3 scripts/run_scoreboard.py
```

## Project documents

- `PRD-V1.md` — the build contract (scope, verdict rules, threat model)
- `prd.md` — the longer-term vision (provider adapters, research track)
- `docs/ARCHITECTURE.md` — live architecture map and decision log
- `eval/SCOREBOARD.md` — measured rates with their exact corpus labels

## Legacy v0 scaffold

The original classifier + plagiarism prototype remains available (`detect`,
`plagiarism`, `combined`, FastAPI server) and needs `pip install -e .[ml]`
plus a config file. It is unchanged and not part of the provenance pipeline.
