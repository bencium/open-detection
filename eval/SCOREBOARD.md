# V1 Scoreboard

Configuration: `gumbel-exact/context=4/word-crc32`, published lab key,
alpha=1e-06, MIN_SCORED_TOKENS=80. Corpus: see
`eval/corpus/MANIFEST.md` (English / pseudo-English, 600-word docs).
Regenerate: `python3 scripts/build_corpus.py && python3 scripts/run_scoreboard.py`.

| Set (n) | DETECTED | NO_SIGNAL | INDETERMINATE | OBFUSCATION_SUSPECTED |
|---|---|---|---|---|
| watermarked (10) | 10/10 | 0/10 | 0/10 | 0/10 |
| human (10) | 0/10 | 10/10 | 0/10 | 0/10 |
| obfuscated (20) | 20/20 | 0/20 | 0/20 | 20/20 |
| edited (10) | 10/10 | 0/10 | 0/10 | 0/10 |

Reading the table: watermarked should be all DETECTED+CLEAN; human all
NO_SIGNAL+CLEAN (a DETECTED here is a false positive); obfuscated should stay
DETECTED (canonicalization defeats the obfuscation) while flipping to
OBFUSCATION_SUSPECTED; edited docs keep document-level or window-level signal
— their survival maps localize the rewrite, which no single column can show.

## Minimum useful sample (measured, this corpus & config only)

| words | detected |
|---|---|
| 25 | 0/20 |
| 50 | 0/20 |
| 75 | 0/20 |
| 100 | 20/20 |
| 150 | 20/20 |
| 200 | 20/20 |
| 300 | 20/20 |
| 400 | 20/20 |

Smallest sweep length with 20/20 detection: **100 words**.
The published MIN_SCORED_TOKENS=80 gate applies to *scored*
tokens (post context-warmup and repeated-context masking), which is lower than
the word count.

These rates hold for THIS corpus, language, key and configuration — nothing
universal is claimed. In particular the human set measures false positives on
fluent English while the generated sets are pseudo-English; a fluent-language
watermark config is future work (ARCHITECTURE decision 9).
