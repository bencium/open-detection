"""Distill Unicode UTS#39 confusables.txt into the vendored Latin-lookalike table.

We vendor only the security-relevant slice: single non-ASCII characters whose
confusable skeleton is plain ASCII letters/digits (the classic homoglyph attack
of a Cyrillic 'а' posing as Latin 'a'). Full-file source of truth:
https://www.unicode.org/Public/security/latest/confusables.txt

Usage: python3 scripts/distill_confusables.py confusables.txt \
           src/aidetect/provenance/data/confusables_latin.tsv
"""

import sys


def distill(source_path: str, dest_path: str) -> int:
    rows = []
    with open(source_path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split(";")]
            if len(parts) < 3 or parts[2] != "MA":
                continue
            source_cps = parts[0].split()
            target_cps = parts[1].split()
            if len(source_cps) != 1:
                continue
            source = chr(int(source_cps[0], 16))
            target = "".join(chr(int(cp, 16)) for cp in target_cps)
            if source.isascii():
                continue
            if target and all(c.isascii() and c.isalnum() for c in target):
                rows.append((f"{ord(source):04X}", target))
    rows.sort()
    with open(dest_path, "w", encoding="utf-8") as f:
        f.write("# Distilled from UTS#39 confusables.txt (MA entries, single\n")
        f.write("# non-ASCII source, all-ASCII-alnum skeleton). Regenerate with\n")
        f.write("# scripts/distill_confusables.py — do not edit by hand.\n")
        for cp_hex, target in rows:
            f.write(f"{cp_hex}\t{target}\n")
    return len(rows)


if __name__ == "__main__":
    count = distill(sys.argv[1], sys.argv[2])
    print(f"wrote {count} mappings to {sys.argv[2]}")
