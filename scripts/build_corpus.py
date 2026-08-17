"""Build the bounded V1 evaluation corpus (PRD-V1 §7). Deterministic.

Usage: python3 scripts/build_corpus.py [--human-src DIR]

Writes eval/corpus/{watermarked,human,obfuscated,edited}/ plus MANIFEST.md.
Human baseline texts are chunked from pre-2022 public-domain books; pass the
directory containing the raw Project Gutenberg files (pride.txt, moby.txt).
Everything is labeled: corpus, language, configuration, seeds, length range.
"""

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from aidetect.provenance.lab import (  # noqa: E402
    partial_rewrite,
    plant_homoglyphs,
    plant_zero_widths,
    render_watermarked_text,
)
from aidetect.provenance.watermark import default_lab_config  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORPUS = ROOT / "eval" / "corpus"
N_DOCS = 10
N_WORDS = 600


def gutenberg_body(raw: str) -> str:
    """Strip the Project Gutenberg boilerplate header/footer."""
    start = raw.find("*** START")
    end = raw.find("*** END")
    body = raw[raw.index("\n", start) + 1: end] if start != -1 and end != -1 else raw
    return " ".join(body.split())


def human_chunks(path: pathlib.Path, n_chunks: int, n_words: int):
    words = gutenberg_body(path.read_text(encoding="utf-8-sig")).split(" ")
    # skip front matter; deterministic evenly spaced chunks
    usable = words[2000: 2000 + n_chunks * n_words]
    for i in range(n_chunks):
        yield " ".join(usable[i * n_words: (i + 1) * n_words])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--human-src", default="/tmp", type=pathlib.Path)
    args = parser.parse_args()

    cfg = default_lab_config()
    for sub in ("watermarked", "human", "obfuscated", "edited"):
        (CORPUS / sub).mkdir(parents=True, exist_ok=True)

    for i in range(N_DOCS):
        marked = render_watermarked_text(cfg, n_words=N_WORDS, seed=100 + i)
        (CORPUS / "watermarked" / f"wm_{i:02}.txt").write_text(marked, encoding="utf-8")
        (CORPUS / "obfuscated" / f"wm_zw_{i:02}.txt").write_text(
            plant_zero_widths(marked, seed=200 + i), encoding="utf-8")
        (CORPUS / "obfuscated" / f"wm_hg_{i:02}.txt").write_text(
            plant_homoglyphs(marked, seed=300 + i), encoding="utf-8")
        (CORPUS / "edited" / f"wm_edit_{i:02}.txt").write_text(
            partial_rewrite(marked, seed=400 + i, fraction=0.9, region=(0.35, 0.65)),
            encoding="utf-8")

    human_docs = []
    for book, fname in (("pride", "pride.txt"), ("moby", "moby.txt")):
        src = args.human_src / fname
        for i, chunk in enumerate(human_chunks(src, N_DOCS // 2, N_WORDS)):
            out = CORPUS / "human" / f"{book}_{i:02}.txt"
            out.write_text(chunk, encoding="utf-8")
            human_docs.append(out.name)

    (CORPUS / "MANIFEST.md").write_text(f"""# Evaluation corpus manifest

Every rate measured on this corpus must cite this manifest.

| Set | Docs | Words/doc | What it is |
|---|---|---|---|
| watermarked | {N_DOCS} | {N_WORDS} | pseudo-English word sequences sampled with the **published lab key** (`gumbel-exact/context=4/word-crc32`), seeds 100–109. NOT fluent language — the V1 config is word-level (ARCHITECTURE decision 9). |
| human | {N_DOCS} | {N_WORDS} | pre-2022 public-domain English prose: *Pride and Prejudice* (Gutenberg #1342) and *Moby-Dick* (Gutenberg #2701), Gutenberg boilerplate stripped, whitespace-normalized chunks. |
| obfuscated | {N_DOCS * 2} | {N_WORDS} | the watermarked docs after zero-width injection (seeds 200–209) and Cyrillic homoglyph substitution (seeds 300–309). |
| edited | {N_DOCS} | {N_WORDS} | the watermarked docs with 90% of words replaced inside the 35–65% region (seeds 400–409) — the partial-rewrite case the survival map exists for. |

Language: English (pseudo-English for generated sets). Regenerate with
`scripts/build_corpus.py`; all generation is seeded and deterministic.
""", encoding="utf-8")
    print(f"corpus written under {CORPUS}")


if __name__ == "__main__":
    main()
