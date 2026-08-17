"""Run the V1 scoreboard over eval/corpus and write eval/SCOREBOARD.md.

Every number is labeled with its corpus set and configuration; no universal
claims. Also sweeps document length to MEASURE the minimum useful sample
rather than trusting the published constant.
"""

import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from aidetect.provenance.document import RawDocument  # noqa: E402
from aidetect.provenance.inspect import inspect_document  # noqa: E402
from aidetect.provenance.lab import render_watermarked_text  # noqa: E402
from aidetect.provenance.report import ALPHA, MIN_SCORED_TOKENS  # noqa: E402
from aidetect.provenance.watermark import default_lab_config  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORPUS = ROOT / "eval" / "corpus"


def inspect_file(path: pathlib.Path):
    doc = RawDocument.from_bytes(path.read_bytes(), source=path.name)
    return inspect_document(doc, config=default_lab_config())


def tally(directory: pathlib.Path):
    provenance, integrity = Counter(), Counter()
    files = sorted(directory.glob("*.txt"))
    for f in files:
        r = inspect_file(f)
        provenance[r.provenance] += 1
        integrity[r.integrity] += 1
    return len(files), provenance, integrity


def min_sample_sweep():
    cfg = default_lab_config()
    rows = []
    for n_words in (25, 50, 75, 100, 150, 200, 300, 400):
        detected = 0
        trials = 20
        for seed in range(trials):
            text = render_watermarked_text(cfg, n_words=n_words, seed=1000 + seed)
            doc = RawDocument.from_bytes(text.encode(), source="<sweep>")
            if inspect_document(doc, config=cfg).provenance == "DETECTED":
                detected += 1
        rows.append((n_words, detected, trials))
    return rows


def fmt(counter, total, key):
    return f"{counter.get(key, 0)}/{total}"


def main() -> None:
    sets = {}
    for name in ("watermarked", "human", "obfuscated", "edited"):
        sets[name] = tally(CORPUS / name)

    sweep = min_sample_sweep()
    sweep_rows = "\n".join(
        f"| {n} | {d}/{t} |" for n, d, t in sweep)
    measured_min = next((n for n, d, t in sweep if d == t), None)

    wm_n, wm_p, wm_i = sets["watermarked"]
    hu_n, hu_p, hu_i = sets["human"]
    ob_n, ob_p, ob_i = sets["obfuscated"]
    ed_n, ed_p, ed_i = sets["edited"]

    out = f"""# V1 Scoreboard

Configuration: `gumbel-exact/context=4/word-crc32`, published lab key,
alpha={ALPHA}, MIN_SCORED_TOKENS={MIN_SCORED_TOKENS}. Corpus: see
`eval/corpus/MANIFEST.md` (English / pseudo-English, 600-word docs).
Regenerate: `python3 scripts/build_corpus.py && python3 scripts/run_scoreboard.py`.

| Set (n) | DETECTED | NO_SIGNAL | INDETERMINATE | OBFUSCATION_SUSPECTED |
|---|---|---|---|---|
| watermarked ({wm_n}) | {fmt(wm_p, wm_n, "DETECTED")} | {fmt(wm_p, wm_n, "NO_SIGNAL")} | {fmt(wm_p, wm_n, "INDETERMINATE")} | {fmt(wm_i, wm_n, "OBFUSCATION_SUSPECTED")} |
| human ({hu_n}) | {fmt(hu_p, hu_n, "DETECTED")} | {fmt(hu_p, hu_n, "NO_SIGNAL")} | {fmt(hu_p, hu_n, "INDETERMINATE")} | {fmt(hu_i, hu_n, "OBFUSCATION_SUSPECTED")} |
| obfuscated ({ob_n}) | {fmt(ob_p, ob_n, "DETECTED")} | {fmt(ob_p, ob_n, "NO_SIGNAL")} | {fmt(ob_p, ob_n, "INDETERMINATE")} | {fmt(ob_i, ob_n, "OBFUSCATION_SUSPECTED")} |
| edited ({ed_n}) | {fmt(ed_p, ed_n, "DETECTED")} | {fmt(ed_p, ed_n, "NO_SIGNAL")} | {fmt(ed_p, ed_n, "INDETERMINATE")} | {fmt(ed_i, ed_n, "OBFUSCATION_SUSPECTED")} |

Reading the table: watermarked should be all DETECTED+CLEAN; human all
NO_SIGNAL+CLEAN (a DETECTED here is a false positive); obfuscated should stay
DETECTED (canonicalization defeats the obfuscation) while flipping to
OBFUSCATION_SUSPECTED; edited docs keep document-level or window-level signal
— their survival maps localize the rewrite, which no single column can show.

## Minimum useful sample (measured, this corpus & config only)

| words | detected |
|---|---|
{sweep_rows}

Smallest sweep length with 20/20 detection: **{measured_min} words**.
The published MIN_SCORED_TOKENS={MIN_SCORED_TOKENS} gate applies to *scored*
tokens (post context-warmup and repeated-context masking), which is lower than
the word count.

These rates hold for THIS corpus, language, key and configuration — nothing
universal is claimed. In particular the human set measures false positives on
fluent English while the generated sets are pseudo-English; a fluent-language
watermark config is future work (ARCHITECTURE decision 9).
"""
    (ROOT / "eval" / "SCOREBOARD.md").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
