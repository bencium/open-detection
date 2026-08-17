# Evaluation corpus manifest

Every rate measured on this corpus must cite this manifest.

| Set | Docs | Words/doc | What it is |
|---|---|---|---|
| watermarked | 10 | 600 | pseudo-English word sequences sampled with the **published lab key** (`gumbel-exact/context=4/word-crc32`), seeds 100–109. NOT fluent language — the V1 config is word-level (ARCHITECTURE decision 9). |
| human | 10 | 600 | pre-2022 public-domain English prose: *Pride and Prejudice* (Gutenberg #1342) and *Moby-Dick* (Gutenberg #2701), Gutenberg boilerplate stripped, whitespace-normalized chunks. |
| obfuscated | 20 | 600 | the watermarked docs after zero-width injection (seeds 200–209) and Cyrillic homoglyph substitution (seeds 300–309). |
| edited | 10 | 600 | the watermarked docs with 90% of words replaced inside the 35–65% region (seeds 400–409) — the partial-rewrite case the survival map exists for. |

Language: English (pseudo-English for generated sets). Regenerate with
`scripts/build_corpus.py`; all generation is seeded and deterministic.
