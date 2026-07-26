#!/usr/bin/env python3
"""
Cleaning cascade for the starved Indic slots.

Every filter below reports how many documents and faithful units it removed, so
the yield table in datasheet.md is generated, not asserted. Filters are ordered
cheapest-first; a document is charged to the FIRST filter that rejects it.

Faithful unit = the S#2 unit policy, reused verbatim so token counts from this
session are directly comparable to the S#2 tokenizer report:
    [\\p{L}\\p{M}\\p{N}]+  |  [^\\s\\p{L}\\p{M}\\p{N}]

Filters
  F1  parse           HTML -> faithful markdown; drop unparseable
  F2  length          >= MIN_UNITS faithful units
  F3  script_ratio    >= MIN_SCRIPT of letter chars in the language's own script
  F4  symbol_ratio    symbol/word ratio <= MAX_SYMBOL   (Gopher)
  F5  line_dup        duplicate-line fraction <= MAX_LINE_DUP  (Gopher)
  F6  ngram_dup       top 5-gram repetition <= MAX_NGRAM_DUP   (Gopher)
  F7  exact_dedup     sha256 over normalised text
  F8  near_dedup      MinHash / Jaccard >= NEAR_DUP_T on char 5-gram shingles
  F9  pii_scrub       emails + phone-like runs redacted (not a reject)
"""
import hashlib
import json
import pathlib
import re
import sys
import unicodedata
from collections import Counter, OrderedDict

import regex
from bs4 import BeautifulSoup
from markdownify import markdownify

ROOT = pathlib.Path(__file__).resolve().parent

# --- thresholds (documented so a reviewer can push on each one) ---------------
MIN_UNITS = 150          # below this a Wikipedia stub carries ~no learnable content
MIN_SCRIPT = 0.50        # >=50% of letters in own script; catches EN-dumped stubs
MAX_SYMBOL = 0.35        # Gopher used 0.1 for EN; Indic wikis are citation-dense
# Per-language override, set at the VALLEY of each language's observed
# symbol-ratio distribution (histogram recorded in the report, rendered in
# datasheet.md). Telugu is bimodal: a prose mode around 0.2-0.4 and a second
# mode at 0.5-0.7 that is almost entirely auto-generated list/table articles
# ("18th Lok Sabha members list"). Two effects push Telugu right of Hindi:
# a genuinely larger list-article population, and an agglutinative script that
# yields fewer WORD_RE tokens for the same content, inflating a symbols/words
# ratio. Cutting Telugu at 0.35 would discard prose chronologies sitting in the
# 0.4-0.5 trough; 0.50 keeps them and still removes the list mode.
MAX_SYMBOL_BY_LANG = {"te": 0.50}
MAX_LINE_DUP = 0.30
MAX_NGRAM_DUP = 0.25
NEAR_DUP_T = 0.80        # Jaccard on char 5-grams
MINHASH_PERM = 64

UNIT_RE = regex.compile(r"[\p{L}\p{M}\p{N}]+|[^\s\p{L}\p{M}\p{N}]")
LETTER_RE = regex.compile(r"[\p{L}\p{M}]")
WORD_RE = regex.compile(r"[\p{L}\p{M}\p{N}]+")

SCRIPT_RANGES = {
    "mai": [(0x0900, 0x097F)],                      # Devanagari
    "hi": [(0x0900, 0x097F)],                       # Devanagari
    "te": [(0x0C00, 0x0C7F)],                       # Telugu
    "en": [(0x0041, 0x005A), (0x0061, 0x007A)],     # Latin
}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?\d{10}(?!\d)")

# Wikipedia chrome that carries no language signal.
BOILER_PREFIXES = (
    "Jump to navigation", "Jump to search", "From Wikipedia",
    "This article needs", "Retrieved from",
)


def faithful_units(text: str) -> int:
    return len(UNIT_RE.findall(text))


def html_to_text(html: str) -> str | None:
    """Same conversion contract as S#2: keep visible article content, drop chrome."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return None
    for sel in ["style", "script", "sup.reference", "table.navbox",
                "div.navbox", "span.mw-editsection", "link", "meta"]:
        for el in soup.select(sel):
            el.decompose()
    body = soup.body or soup
    try:
        md = markdownify(str(body), heading_style="ATX", strip=["a"])
    except Exception:
        return None
    lines = []
    for ln in md.splitlines():
        s = ln.strip()
        if not s:
            continue
        if any(s.startswith(p) for p in BOILER_PREFIXES):
            continue
        lines.append(s)
    return "\n".join(lines)


def _strip_nested(text: str, open_s: str, close_s: str, limit: int = 4) -> str:
    """Remove balanced nested spans, e.g. {{templates}} and {|tables|}.

    Depth tracking removes every nesting level in a single pass; the outer loop
    only exists to catch spans revealed by the previous pass. It must terminate
    on *length not shrinking*, not on 'an opener was seen' — unbalanced markup
    (common in hand-edited wikitext) leaves an opener forever, and keying the
    break on that spins the full limit on every such document.
    """
    o, c = len(open_s), len(close_s)
    for _ in range(limit):
        depth, out, i, start = 0, [], 0, 0
        while i < len(text):
            if text.startswith(open_s, i):
                if depth == 0:
                    out.append(text[start:i])
                depth += 1
                i += o
            elif depth and text.startswith(close_s, i):
                depth -= 1
                i += c
                if depth == 0:
                    start = i
            else:
                i += 1
        out.append(text[start:])
        new = "".join(out)
        if len(new) == len(text):
            return new
        text = new
    return text


def wikitext_to_text(raw: str) -> str | None:
    """Raw MediaWiki wikitext -> plain article prose.

    Ordered so that container markup goes first (refs, templates, tables, files),
    then inline markup, then link targets are replaced by their display text.
    """
    t = raw
    t = re.sub(r"<ref[^>/]*/>", "", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<(math|score|syntaxhighlight|source|gallery|timeline)[^>]*>.*?</\1>",
               "", t, flags=re.S)
    t = _strip_nested(t, "{{", "}}")        # templates / infoboxes
    t = _strip_nested(t, "{|", "|}")        # tables
    # [[File:...]] / [[Image:...]] and their localised aliases carry no prose
    t = re.sub(r"\[\[(?:[Ff]ile|[Image]mage|चित्र|ब(?:िम्ब|िंब)|దస్త్రం|బొమ్మ)\s*:[^\]]*\]\]",
               "", t)
    t = re.sub(r"\[\[(?:[Cc]ategory|श्रेणी|वर्ग|వర్గం)\s*:[^\]]*\]\]", "", t)
    t = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", t)   # piped link -> label
    t = re.sub(r"\[\[([^\]]*)\]\]", r"\1", t)            # plain link -> target
    t = re.sub(r"\[https?://\S+\s+([^\]]*)\]", r"\1", t)  # ext link -> label
    t = re.sub(r"\[https?://\S+\]", "", t)
    t = re.sub(r"<[^>]+>", "", t)                        # stray html
    t = t.replace("'''", "").replace("''", "")

    lines = []
    for ln in t.splitlines():
        s = ln.strip()
        if not s or s in {"|", "}", "{"}:
            continue
        if s.startswith(("|", "!", "#REDIRECT", "__")):
            continue
        if any(s.startswith(p) for p in BOILER_PREFIXES):
            continue
        m = re.match(r"^(=+)\s*(.*?)\s*=+$", s)
        if m:
            s = "#" * min(len(m.group(1)), 6) + " " + m.group(2)
        else:
            s = re.sub(r"^[*:;#]+\s*", "", s)            # list markers
        if s:
            lines.append(s)
    out = "\n".join(lines).strip()
    return out or None


def script_ratio(text: str, lang: str) -> float:
    ranges = SCRIPT_RANGES.get(lang)
    if not ranges:
        return 1.0
    letters = LETTER_RE.findall(text)
    if not letters:
        return 0.0
    hits = sum(
        1 for ch in letters
        if any(lo <= ord(ch) <= hi for lo, hi in ranges)
    )
    return hits / len(letters)


def symbol_ratio(text: str) -> float:
    words = WORD_RE.findall(text)
    if not words:
        return 1.0
    symbols = sum(1 for ch in text if unicodedata.category(ch).startswith(("P", "S")))
    return symbols / len(words)


def line_dup_fraction(text: str) -> float:
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) < 2:
        return 0.0
    c = Counter(lines)
    dup = sum(v for v in c.values() if v > 1)
    return dup / len(lines)


def ngram_dup_fraction(text: str, n: int = 5) -> float:
    words = WORD_RE.findall(text)
    if len(words) < n * 2:
        return 0.0
    grams = [" ".join(words[i:i + n]) for i in range(len(words) - n + 1)]
    c = Counter(grams)
    if not c:
        return 0.0
    top = c.most_common(1)[0][1]
    return top / len(grams)


def shingles(text: str, k: int = 5) -> set[int]:
    t = regex.sub(r"\s+", " ", text)
    if len(t) <= k:
        return {hash(t)}
    return {hash(t[i:i + k]) for i in range(0, len(t) - k, 2)}


def minhash(sh: set[int], perms: int = MINHASH_PERM) -> tuple[int, ...]:
    if not sh:
        return tuple([0] * perms)
    out = []
    for p in range(perms):
        seed = (p * 0x9E3779B1) & 0xFFFFFFFF
        out.append(min(((h ^ seed) & 0xFFFFFFFF) for h in sh))
    return tuple(out)


def mh_sim(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    return sum(1 for x, y in zip(a, b) if x == y) / len(a)


def pii_scrub(text: str) -> tuple[str, int]:
    n = len(EMAIL_RE.findall(text)) + len(PHONE_RE.findall(text))
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = PHONE_RE.sub("[PHONE]", text)
    return text, n


STAGES = ["input", "F1_parse", "F2_length", "F3_script", "F4_symbol",
          "F5_line_dup", "F6_ngram_dup", "F7_exact_dedup", "F8_near_dedup", "kept"]


def clean_lang(lang: str) -> dict:
    raw_dir = ROOT / "raw" / lang
    docs = sorted(raw_dir.glob("*.json")) if raw_dir.exists() else []

    max_symbol = MAX_SYMBOL_BY_LANG.get(lang, MAX_SYMBOL)
    sym_hist = Counter()          # audit trail for the threshold choice
    rejected = OrderedDict((s, {"docs": 0, "units": 0}) for s in STAGES[1:-1])
    kept: list[dict] = []
    seen_exact: set[str] = set()
    kept_sigs: list[tuple[int, ...]] = []
    in_units = 0
    pii_hits = 0

    def reject(stage: str, units: int):
        rejected[stage]["docs"] += 1
        rejected[stage]["units"] += units

    for p in docs:
        rec = json.loads(p.read_text(encoding="utf-8"))
        # Two raw shapes are supported: REST v1 HTML (as S#2 used) and Action API
        # plaintext extracts. Both go through the same filters below.
        if "text" in rec:
            text = wikitext_to_text(rec["text"])
        else:
            text = html_to_text(rec.get("html", ""))
        if not text:
            reject("F1_parse", 0)
            continue
        u = faithful_units(text)
        in_units += u

        if u < MIN_UNITS:
            reject("F2_length", u); continue
        if script_ratio(text, lang) < MIN_SCRIPT:
            reject("F3_script", u); continue
        sr = symbol_ratio(text)
        sym_hist[min(int(sr / 0.1), 12)] += 1
        if sr > max_symbol:
            reject("F4_symbol", u); continue
        if line_dup_fraction(text) > MAX_LINE_DUP:
            reject("F5_line_dup", u); continue
        if ngram_dup_fraction(text) > MAX_NGRAM_DUP:
            reject("F6_ngram_dup", u); continue

        norm = regex.sub(r"\s+", " ", text).strip()
        h = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        if h in seen_exact:
            reject("F7_exact_dedup", u); continue
        seen_exact.add(h)

        sig = minhash(shingles(norm))
        if any(mh_sim(sig, s) >= NEAR_DUP_T for s in kept_sigs):
            reject("F8_near_dedup", u); continue
        kept_sigs.append(sig)

        text, n_pii = pii_scrub(text)
        pii_hits += n_pii
        kept.append({"title": rec["title"], "url": rec["url"], "text": text,
                     "units": faithful_units(text)})

    out_dir = ROOT / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{lang}.clean.jsonl").write_text(
        "\n".join(json.dumps(d, ensure_ascii=False) for d in kept), encoding="utf-8")
    (out_dir / f"{lang}.clean.txt").write_text(
        "\n\n".join(d["text"] for d in kept), encoding="utf-8")

    return {
        "lang": lang,
        "input_docs": len(docs),
        "input_units": in_units,
        "rejected": rejected,
        "kept_docs": len(kept),
        "kept_units": sum(d["units"] for d in kept),
        "pii_redactions": pii_hits,
        "symbol_ratio_hist": {str(k): v for k, v in sorted(sym_hist.items())},
        "thresholds": {
            "MIN_UNITS": MIN_UNITS, "MIN_SCRIPT": MIN_SCRIPT,
            "MAX_SYMBOL": max_symbol, "MAX_LINE_DUP": MAX_LINE_DUP,
            "MAX_NGRAM_DUP": MAX_NGRAM_DUP, "NEAR_DUP_T": NEAR_DUP_T,
        },
    }


def main() -> int:
    langs = sys.argv[1:] or ["mai", "te", "hi"]
    report = [clean_lang(l) for l in langs]
    (ROOT / "data" / "clean_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for r in report:
        print(f"\n=== {r['lang']} ===")
        print(f"  input   {r['input_docs']:>6} docs  {r['input_units']:>9,} units")
        for stage, v in r["rejected"].items():
            if v["docs"]:
                print(f"  -{stage:<16} {v['docs']:>5} docs  {v['units']:>9,} units")
        print(f"  KEPT    {r['kept_docs']:>6} docs  {r['kept_units']:>9,} units  "
              f"({100*r['kept_units']/max(1,r['input_units']):.1f}% unit yield)")
        print(f"  PII redactions: {r['pii_redactions']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
