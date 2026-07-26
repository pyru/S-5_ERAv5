#!/usr/bin/env python3
"""
Fetch raw Wikipedia articles for the starved Indic slots (Maithili, Telugu, Hindi).

Deterministic by construction: article titles come from MediaWiki `list=allpages`
walked in fixed lexical order from a fixed continuation point, NOT from random
sampling, so a rebuild reproduces the same corpus.

Output: clean/raw/<lang>/<sha1-of-title>.json  {title, lang, url, html}
"""
import argparse
import hashlib
import json
import pathlib
import sys
import time

import requests
from concurrent.futures import ThreadPoolExecutor

UA = "ERAv5-S5-DataMixture/1.0 (course project; contact via repo)"
ROOT = pathlib.Path(__file__).resolve().parent


def _get(url: str, **kw) -> requests.Response | None:
    """GET with exponential backoff. Wikimedia rate-limits anonymous bulk reads
    hard, and honouring Retry-After is the difference between ~10% and ~100%
    success at this volume."""
    delay = 2.0
    for _ in range(8):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=60, **kw)
        except requests.RequestException:
            time.sleep(delay); delay = min(delay * 2, 60); continue
        if r.status_code == 200:
            return r
        if r.status_code in (429, 503, 502, 500):
            wait = delay
            ra = r.headers.get("Retry-After")
            if ra:
                try:
                    wait = max(wait, float(ra))
                except ValueError:
                    pass
            time.sleep(wait)
            delay = min(delay * 2, 60)
            continue
        return None
    return None


def api(lang: str, params: dict) -> dict:
    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {**params, "format": "json", "formatversion": "2"}
    r = _get(url, params=params)
    if r is None:
        raise RuntimeError(f"api query failed for {lang}")
    return r.json()


def list_titles(lang: str, limit: int) -> list[str]:
    """Walk allpages in namespace 0, lexical order. Deterministic."""
    titles: list[str] = []
    cont = None
    while len(titles) < limit:
        params = {
            "action": "query",
            "list": "allpages",
            "apnamespace": "0",
            "apfilterredir": "nonredirects",
            "aplimit": "500",
        }
        if cont:
            params["apcontinue"] = cont
        try:
            data = api(lang, params)
        except RuntimeError:
            # Partial listing is fine and reproducible up to the cut point;
            # aborting the whole fetch over one rate-limited page is not.
            print(f"[{lang}] listing stopped early at {len(titles)} titles",
                  flush=True)
            break

        batch = [p["title"] for p in data.get("query", {}).get("allpages", [])]
        if not batch:
            break
        titles.extend(batch)
        cont = data.get("continue", {}).get("apcontinue")
        if not cont:
            break
        time.sleep(0.1)
    return titles[:limit]


def fetch_batch(lang: str, titles: list[str]) -> dict[str, str]:
    """Action API `prop=revisions` raw wikitext, 50 titles per request.

    Why not the endpoints S#2 used:
      - REST v1 HTML rate-limits to ~3 docs/min at this volume.
      - `prop=extracts&explaintext` only honours exlimit>1 with `exintro`, so
        full-text extracts cost one request per article.
    Raw wikitext accepts 50 titles per call and returns the complete article.
    The markup is stripped by `wikitext_to_text` in clean_pipeline.py, and the
    same faithful-unit counter as S#2 is applied afterwards, so token counts
    remain comparable to the S#2 tokenizer report.
    """
    data = api(lang, {
        "action": "query",
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
        "titles": "|".join(titles),
    })
    out = {}
    for p in data.get("query", {}).get("pages", []):
        try:
            txt = p["revisions"][0]["slots"]["main"]["content"]
        except (KeyError, IndexError, TypeError):
            continue
        if txt and p.get("title"):
            out[p["title"]] = txt
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True)
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    outdir = ROOT / "raw" / args.lang
    outdir.mkdir(parents=True, exist_ok=True)

    titles = list_titles(args.lang, args.n)
    print(f"[{args.lang}] listed {len(titles)} titles", flush=True)

    pending = []
    for t in titles:
        key = hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]
        if not (outdir / f"{key}.json").exists():
            pending.append(t)
    ok = len(titles) - len(pending)
    print(f"[{args.lang}] {ok} already cached, {len(pending)} to fetch", flush=True)

    chunks = [pending[i:i + 50] for i in range(0, len(pending), 50)]

    fails = []

    def one_chunk(ch: list[str]) -> int:
        try:
            got = fetch_batch(args.lang, ch)
        except Exception as e:
            fails.append(str(e)[:80])
            return 0
        n = 0
        for title, text in got.items():
            key = hashlib.sha1(title.encode("utf-8")).hexdigest()[:16]
            (outdir / f"{key}.json").write_text(
                json.dumps(
                    {
                        "title": title,
                        "lang": args.lang,
                        "url": f"https://{args.lang}.wikipedia.org/wiki/{title}",
                        "text": text,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            n += 1
        return n

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for n, got in enumerate(ex.map(one_chunk, chunks), 1):
            ok += got
            if n % 5 == 0:
                print(f"[{args.lang}] chunk {n}/{len(chunks)}, {ok} ok", flush=True)

    print(f"[{args.lang}] DONE {ok} articles, {len(fails)} failed chunks "
          f"-> {outdir}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
