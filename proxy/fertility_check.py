#!/usr/bin/env python3
"""
Measure the S#2 tokenizer's fertility in-domain vs out-of-domain.

S#2 trained a 10k multilingual BPE on the four "India" Wikipedia articles and
reported fertility (tokens per faithful unit) on those same articles. This
re-measures it on the 691 held-out articles cleaned in S#5 — text the tokenizer
has never seen — using the identical unit policy.

Writes results/fertility.json.
"""
import json
import pathlib

import regex
from tokenizers import Tokenizer

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
S2 = REPO.parent / "S#2_ERAv5"

UNIT_RE = regex.compile(r"[\p{L}\p{M}\p{N}]+|[^\s\p{L}\p{M}\p{N}]")


def measure(tok: Tokenizer, path: pathlib.Path) -> dict | None:
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    units = len(UNIT_RE.findall(text))
    toks = len(tok.encode(text).ids)
    return {"units": units, "tokens": toks, "tok_per_unit": toks / max(1, units)}


def main() -> int:
    tok = Tokenizer.from_file(str(S2 / "tokenizer.json"))
    out = {}
    for lang in ["hi", "te", "mai", "en"]:
        ind = measure(tok, S2 / "corpus" / f"{lang}.faithful.txt")
        ood = measure(tok, REPO / "clean" / "data" / f"{lang}.clean.txt")
        if not ind:
            continue
        row = {"in_domain": ind, "out_of_domain": ood}
        if ood:
            row["degradation"] = ood["tok_per_unit"] / ind["tok_per_unit"]
        out[lang] = row

    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "fertility.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")

    hdr = f"{'lang':<6}{'in-domain':>11}{'out-of-domain':>15}{'degradation':>13}"
    print(hdr); print("-" * len(hdr))
    for lang, r in out.items():
        i = r["in_domain"]["tok_per_unit"]
        if "out_of_domain" in r and r["out_of_domain"]:
            o = r["out_of_domain"]["tok_per_unit"]
            print(f"{lang:<6}{i:>11.4f}{o:>15.4f}{r['degradation']:>12.2f}x")
        else:
            print(f"{lang:<6}{i:>11.4f}{'n/a':>15}{'n/a':>13}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
