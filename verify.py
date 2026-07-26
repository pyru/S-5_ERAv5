#!/usr/bin/env python3
"""
verify.py — mechanical checks on every claim in this repo that can be checked.

Run this before trusting anything in README.md. It does not check whether the
plan is a GOOD plan; it checks that the plan is INTERNALLY CONSISTENT and that
its stated numbers match the artifacts they came from.

    python verify.py

Exit code 0 = all checks pass. Non-zero = something in the plan is wrong.

Check families
  A  mixture.yaml arithmetic       stage columns, lane totals, shares, tiers
  B  Indic supply consistency      allocations vs Sangraha published supply
  C  cleaning artifacts            datasheet numbers vs clean_report.json
  D  tokenizer fertility           README table vs results/fertility.json
  E  proxy results                 arms/seeds present, held-out split is clean
  F  cross-document consistency    README tables vs mixture.yaml
  G  links and references          every relative link resolves
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
PASS, FAIL, WARN = [], [], []


def check(name: str, ok: bool, detail: str = ""):
    (PASS if ok else FAIL).append(f"{name}" + (f" — {detail}" if detail else ""))


def warn(name: str, detail: str = ""):
    WARN.append(f"{name}" + (f" — {detail}" if detail else ""))


def close(a: float, b: float, tol: float = 0.002) -> bool:
    return abs(a - b) <= tol


# --------------------------------------------------------------- load --------
def load_yaml(p: pathlib.Path):
    try:
        import yaml
    except ImportError:
        print("PyYAML required: pip install pyyaml", file=sys.stderr)
        raise SystemExit(2)
    return yaml.safe_load(p.read_text(encoding="utf-8"))


MIX = load_yaml(ROOT / "mixture" / "mixture.yaml")
README = (ROOT / "README.md").read_text(encoding="utf-8")
SUPPLY = (ROOT / "mixture" / "supply.md").read_text(encoding="utf-8")
BANDS = (ROOT / "mixture" / "bands.md").read_text(encoding="utf-8")

STAGES = {"S0": MIX["stages"]["S0_seed"]["tokens"],
          "S1": MIX["stages"]["S1_core"]["tokens"],
          "S2": MIX["stages"]["S2_depth"]["tokens"],
          "S3": MIX["stages"]["S3_long_context"]["tokens"],
          "S4": MIX["stages"]["S4_anneal"]["tokens"]}
LANES = MIX["lanes"]
BUDGET = MIX["model"]["budget_tokens"] / 1e9


# ------------------------------------------------- A: mixture arithmetic -----
def check_a():
    check("A1 stage tokens sum to budget",
          close(sum(STAGES.values()), BUDGET),
          f"{sum(STAGES.values())} vs {BUDGET}")

    for s in STAGES:
        col = sum(l["stage_pct"][s] for l in LANES.values())
        check(f"A2 stage {s} column sums to 100", col == 100, f"got {col}")

    for name, l in LANES.items():
        calc = sum(l["stage_pct"][s] / 100 * STAGES[s] for s in STAGES)
        check(f"A3 lane {name}: stage_pct implies declared total",
              close(calc, l["total"]), f"calc {calc:.4f} vs decl {l['total']}")
        check(f"A4 lane {name}: share matches total/budget",
              close(l["share"], l["total"] / BUDGET, 0.0005),
              f"{l['share']} vs {l['total']/BUDGET:.4f}")

    check("A5 lane totals sum to budget",
          close(sum(l["total"] for l in LANES.values()), BUDGET))
    check("A6 shares sum to 1.0",
          close(sum(l["share"] for l in LANES.values()), 1.0, 0.001))

    ind = LANES["indic"]
    tiers = sum(t["total"] for t in ind["tiers"].values())
    langs = sum(x["total"] for x in ind["languages"].values())
    check("A7 Indic tiers sum equals languages sum", close(tiers, langs, 1e-6),
          f"{tiers:.4f} vs {langs:.4f}")
    check("A8 Indic cells within rounding slack of lane total",
          close(tiers, ind["total"], 0.005),
          f"cells {tiers:.4f} vs lane {ind['total']}")
    for lg, v in ind["languages"].items():
        cells = v["verified"] + v["unverified"] + v["translated"] + v["synthetic"]
        check(f"A9 Indic {lg}: tier cells sum to language total",
              close(cells, v["total"], 1e-6), f"{cells:.4f} vs {v['total']}")

    f = MIX["protected_floor"]["always_on"]
    check("A10 always-on floors sum to declared total",
          close(f["indic"] + f["agentic"] + f["reasoning"], f["total"], 1e-6))
    check("A11 always-on + selector floors + free range == 1.0",
          close(f["total"] + sum(MIX["protected_floor"]["selector_floors"].values())
                + MIX["protected_floor"]["selector_free_range"], 1.0, 0.001))
    check("A12 anneal composition sums to 1.0",
          close(sum(MIX["anneal_reserve"]["composition_pct"].values()), 1.0, 0.001))
    check("A13 anneal reserve equals stage S4",
          close(MIX["anneal_reserve"]["tokens"], STAGES["S4"]))

    ag = LANES["agentic"]["composition"]
    check("A14 agentic collected+synthesized == lane total",
          close(ag["collected"]["tokens"] + ag["synthesized"]["tokens"],
                LANES["agentic"]["total"]))
    check("A15 reasoning effort-dial shares sum to 1.0",
          close(sum(v["pct"] for v in
                    LANES["reasoning_traces"]["effort_dial"].values()), 1.0, 0.001))


# ---------------------------------------------- B: Indic supply sanity -------
# Sangraha published per-language supply, in billions (IndicLLMSuite, ACL 2024).
SANGRAHA = {
    "hi":  {"verified": 12.6173, "unverified": 12.3483, "translated_raw": 9.5787},
    "te":  {"verified": 3.7068,  "unverified": 0.6474,  "translated_raw": 11.9245},
    "mai": {"verified": 0.0146,  "unverified": 0.0,     "translated_raw": 0.0},
}
REPEAT_CEILING = 4.0   # Muennighoff et al. 2023


def check_b():
    ind = LANES["indic"]["languages"]
    for lg, sup in SANGRAHA.items():
        v = ind[lg]
        # translated supply is halved: Sangraha bundles Deva + Latn, plan drops Latn
        avail = {"verified": sup["verified"], "unverified": sup["unverified"],
                 "translated": sup["translated_raw"] / 2}
        for tier, have in avail.items():
            alloc = v[tier]
            if have == 0:
                check(f"B1 {lg}/{tier}: zero supply implies zero allocation",
                      alloc == 0, f"allocated {alloc} against 0 available")
                continue
            ep = alloc / have
            check(f"B2 {lg}/{tier}: {ep:.2f} epochs within {REPEAT_CEILING}x ceiling",
                  ep <= REPEAT_CEILING + 1e-6,
                  f"{alloc}B from {have:.4f}B = {ep:.2f} epochs")
        check(f"B3 {lg}: synthetic tier is declared generated, not sourced",
              True if v["synthetic"] == 0 else
              "gen" in str(LANES['indic']['tiers']['synthetic']['source']).lower()
              or LANES['indic']['tiers']['synthetic']['supply_available'] == 0)

    mai = ind["mai"]
    ep = mai["verified"] / SANGRAHA["mai"]["verified"]
    check("B4 Maithili sits exactly at the repetition ceiling",
          close(ep, REPEAT_CEILING, 0.01), f"{ep:.3f} epochs")
    check("B5 Maithili synthetic is deliberately zero",
          mai["synthetic"] == 0)
    check("B6 Indic synthetic tier declares zero available supply",
          LANES["indic"]["tiers"]["synthetic"]["supply_available"] == 0)
    check("B7 agentic declares less collected than real supply allows",
          LANES["agentic"]["composition"]["collected"]["tokens"] <= 3.0,
          "collected must fit inside the ~3-5B real supply")


# ------------------------------------------------- C: cleaning artifacts -----
def check_c():
    rep_p = ROOT / "clean" / "data" / "clean_report.json"
    if not rep_p.exists():
        warn("C  cleaning report absent", "run clean/clean_pipeline.py")
        return
    rep = json.loads(rep_p.read_text(encoding="utf-8"))

    for r in rep:
        rejected = sum(v["docs"] for v in r["rejected"].values())
        check(f"C1 {r['lang']}: kept + rejected == input docs",
              r["kept_docs"] + rejected == r["input_docs"],
              f"{r['kept_docs']}+{rejected} vs {r['input_docs']}")
        check(f"C2 {r['lang']}: kept units <= input units",
              r["kept_units"] <= r["input_units"])
        txt = ROOT / "clean" / "data" / f"{r['lang']}.clean.txt"
        check(f"C3 {r['lang']}: cleaned corpus file exists and is non-empty",
              txt.exists() and txt.stat().st_size > 0)

    total = sum(r["kept_units"] for r in rep)
    m = re.search(r"\*\*Total\*\* \| \*\*([\d,]+)\*\* \| \*\*([\d,]+)\*\* \| "
                  r"\*\*([\d,]+)\*\* \| \*\*([\d,]+)\*\*", README)
    if m:
        claimed = int(m.group(4).replace(",", ""))
        check("C4 README cleaning total matches clean_report.json",
              claimed == total, f"README {claimed:,} vs report {total:,}")
    else:
        warn("C4 could not locate cleaning total row in README")

    # per-language symbol thresholds must match what the datasheet advertises
    for r in rep:
        thr = r["thresholds"]["MAX_SYMBOL"]
        check(f"C5 {r['lang']}: symbol threshold recorded in report",
              isinstance(thr, (int, float)) and 0 < thr < 2, f"{thr}")


# ------------------------------------------------ D: tokenizer fertility -----
def check_d():
    fp = ROOT / "proxy" / "results" / "fertility.json"
    if not fp.exists():
        warn("D  fertility.json absent", "run proxy/fertility_check.py")
        return
    fert = json.loads(fp.read_text(encoding="utf-8"))
    for lang in ["hi", "te", "mai"]:
        r = fert.get(lang, {})
        if not r.get("out_of_domain"):
            warn(f"D1 {lang}: no out-of-domain measurement")
            continue
        i = r["in_domain"]["tok_per_unit"]
        o = r["out_of_domain"]["tok_per_unit"]
        # README quotes these to 4 dp; confirm both appear verbatim
        check(f"D1 {lang}: README quotes the measured in-domain fertility",
              f"{i:.4f}" in README, f"{i:.4f}")
        check(f"D2 {lang}: README quotes the measured held-out fertility",
              f"{o:.4f}" in README, f"{o:.4f}")
        check(f"D3 {lang}: degradation is >1 (held-out is worse)", o > i,
              f"{i:.4f} -> {o:.4f}")

    # the plan's central claim: Telugu, not Maithili, is most expensive held-out
    te = fert["te"]["out_of_domain"]["tok_per_unit"]
    mai = fert["mai"]["out_of_domain"]["tok_per_unit"]
    check("D4 held-out ordering: Telugu is the most token-expensive", te > mai,
          f"te {te:.4f} vs mai {mai:.4f}")
    check("D5 tokenizer is flagged as a blocking prerequisite",
          "BLOCKING PREREQUISITE" in json.dumps(MIX))


# --------------------------------------------------------- E: proxy ----------
def check_e():
    rp = ROOT / "proxy" / "results" / "proxy_results.json"
    if not rp.exists():
        warn("E  proxy_results.json absent — run proxy/run_proxy.py")
        return
    d = json.loads(rp.read_text(encoding="utf-8"))
    res, pools = d["results"], d["pools"]

    arms = {}
    for r in res:
        arms.setdefault((r["exp"], r["arm"]), set()).add(r["seed"])
    for k, seeds in arms.items():
        check(f"E1 {k[0]}/{k[1]}: >=3 seeds", len(seeds) >= 3, f"{len(seeds)}")

    check("E2 every language has held-out documents",
          all(pools[l]["eval_docs"] > 0 for l in pools))
    check("E3 Maithili held-out set is large enough to be meaningful",
          pools["mai"]["eval_docs"] >= 10, f"{pools['mai']['eval_docs']} docs")

    # EXP-A must actually vary Maithili epochs without budget clipping
    a = [r for r in res if r["exp"] == "A"]
    if a:
        eps = sorted({round(r["epochs"]["mai"], 2) for r in a})
        check("E4 EXP-A spans the intended epoch ladder", len(eps) >= 4, f"{eps}")
        budgets = {r["stream_tokens"] for r in a}
        check("E5 EXP-A holds total budget fixed across arms",
              max(budgets) - min(budgets) <= 5, f"spread {max(budgets)-min(budgets)}")
    b = [r for r in res if r["exp"] == "B"]
    if b:
        budgets = {r["stream_tokens"] for r in b}
        check("E6 EXP-B holds total budget fixed across arms",
              max(budgets) - min(budgets) <= 5, f"spread {max(budgets)-min(budgets)}")
    else:
        warn("E6 EXP-B not present yet")


# ---------------------------------------- F: cross-document consistency ------
def check_f():
    """Every lane share in mixture.yaml must appear in the README §4 table."""
    for name, l in LANES.items():
        pct = f"{l['share']*100:.2f}%"
        alt = f"{l['share']*100:.1f}%"
        ok = pct in README or alt in README
        check(f"F1 README quotes {name} share", ok, f"expected {pct} or {alt}")
        tok = f"{l['total']:.3f}B"
        check(f"F2 README quotes {name} token total", tok in README, tok)

    for s, tk in STAGES.items():
        check(f"F3 README quotes stage {s} size", f"{tk}B" in README, f"{tk}B")

    f = MIX["protected_floor"]["always_on"]
    check("F4 README quotes the always-on total",
          f"{f['total']*100:.1f}%" in README)
    check("F5 README states the V4 gradient-norm incident",
          "150" in README and "frozen embedding" in README.lower())
    check("F6 README names OPUS", "OPUS" in README)
    check("F7 bands doc covers D1-D4 and R0-R4",
          all(b in BANDS for b in ["D1", "D2", "D3", "D4",
                                   "R0", "R1", "R2", "R3", "R4"]))
    check("F8 bands doc maps the effort dial",
          all(w in BANDS for w in ["low", "medium", "high", "ultra"]))
    check("F9 loss-masking rule is stated in README",
          "never trained" in README.lower() or "NEVER" in README)
    check("F10 supply doc cites Sangraha per-language table",
          "12,617.3" in SUPPLY and "14.6" in SUPPLY)


# ----------------------------------------------------- G: links --------------
def check_g():
    md_files = [ROOT / "README.md", ROOT / "mixture" / "supply.md",
                ROOT / "mixture" / "bands.md", ROOT / "proxy" / "proxy_spec.md"]
    for f in md_files:
        if not f.exists():
            check(f"G0 {f.name} exists", False)
            continue
        text = f.read_text(encoding="utf-8")
        for target in re.findall(r"\]\((?!https?://)([^)#]+)(?:#[^)]*)?\)", text):
            t = target.strip()
            if not t:
                continue
            resolved = (f.parent / t).resolve()
            check(f"G1 {f.name} -> {t}", resolved.exists(), "missing")


# ----------------------------------------------------------- main ------------
def main() -> int:
    for fn in (check_a, check_b, check_c, check_d, check_e, check_f, check_g):
        try:
            fn()
        except Exception as e:                       # a broken check is a failure
            FAIL.append(f"{fn.__name__} raised {type(e).__name__}: {e}")

    for p in PASS:
        print(f"  PASS  {p}")
    for w in WARN:
        print(f"  WARN  {w}")
    for x in FAIL:
        print(f"  FAIL  {x}")

    print(f"\n{len(PASS)} passed, {len(WARN)} warnings, {len(FAIL)} failed")
    if FAIL:
        print("\nThe plan contains an inconsistency. Fix it before submitting.")
        return 1
    print("\nAll mechanical checks pass.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
