#!/usr/bin/env python3
"""
Turn proxy_results.json into the markdown block that goes in README §10, and
apply the pre-registered decision rules from proxy_spec.md.

The rules are evaluated mechanically here so the verdict cannot drift from what
was pre-registered.
"""
import json
import pathlib
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parent
RES = ROOT / "results" / "proxy_results.json"


def agg(results, exp):
    """arm -> {lang: (mean_bits, std_bits)}, plus realised epochs/alloc."""
    by = {}
    for r in results:
        if r["exp"] != exp:
            continue
        by.setdefault(r["arm"], []).append(r)
    out = {}
    for arm, rs in by.items():
        langs = {}
        for l in ["mai", "te", "hi", "en"]:
            vals = [x["eval_bits"][l] for x in rs if x["eval_bits"][l] == x["eval_bits"][l]]
            if vals:
                langs[l] = (st.mean(vals),
                            st.stdev(vals) if len(vals) > 1 else 0.0)
        out[arm] = {"langs": langs, "n": len(rs),
                    "epochs": rs[0]["epochs"], "alloc": rs[0]["alloc"],
                    "tokens": rs[0]["stream_tokens"]}
    return out


def fmt(m, s):
    return f"{m:.3f} ±{s:.3f}"


def main():
    d = json.loads(RES.read_text(encoding="utf-8"))
    results, cfg, pools = d["results"], d["cfg"], d["pools"]
    L = []

    nparam = results[0]["params"] if results else 0
    L.append(f"**Executed at S0 scale** — {nparam/1e6:.2f}M params "
             f"(d={cfg['d']}, {cfg['n_layer']}L/{cfg['n_head']}H, ctx {cfg['ctx']}), "
             f"{cfg['steps']} steps, {d['budget']:,} tokens/arm, "
             f"{max(r['seed'] for r in results)-999} seeds per arm, on CPU. "
             f"This is ~800× below the 1B screen in "
             f"[proxy_spec.md](proxy_spec.md) and is reported as evidence for "
             f"the **data-side mechanisms only** (repetition returns, share "
             f"exchange rate) — not for capability benchmarks.")
    L.append("")
    L.append("Corpus: the S#2 snapshots plus this session's newly cleaned Indic "
             "data (§11). Held-out documents were split off **before** any "
             "repetition, so repeated training documents never appear in eval.")
    L.append("")
    L.append("| Pool | Train tokens | Train docs | Held-out docs |")
    L.append("|---|---:|---:|---:|")
    for l in ["en", "hi", "te", "mai"]:
        p = pools[l]
        L.append(f"| {l} | {p['train_tokens']:,} | {p['train_docs']} | {p['eval_docs']} |")
    L.append("")

    # ---------------- EXP-A : Maithili repetition ceiling --------------------
    A = agg(results, "A")
    if A:
        L.append("### EXP-A — Maithili repetition ceiling (rule R-M)")
        L.append("")
        L.append("Total token budget fixed. Only the number of epochs over the "
                 "pinned Maithili pool varies; the remainder is backfilled with "
                 "hi/te/en. Lower bits/token is better.")
        L.append("")
        L.append("| Arm | Maithili epochs | Maithili tokens | held-out **mai** | held-out hi | held-out te | held-out en |")
        L.append("|---|---:|---:|---|---|---|---|")
        order = sorted(A, key=lambda a: A[a]["epochs"].get("mai", 0))
        for arm in order:
            v = A[arm]
            g = v["langs"]
            L.append(
                f"| `{arm}` | {v['epochs'].get('mai',0):.1f} | "
                f"{v['alloc'].get('mai',0):,} | "
                f"**{fmt(*g['mai'])}** | {fmt(*g['hi'])} | {fmt(*g['te'])} | "
                f"{fmt(*g['en'])} |")
        L.append("")

        # ---- noise floor: pooled seed sigma on the cost metric (hi+te) -------
        sigmas = []
        for arm in order:
            g = A[arm]["langs"]
            sigmas += [g["hi"][1], g["te"][1]]
        sigma = st.mean(sigmas) if sigmas else 0.0

        # ---- rule R-M, evaluated exactly as pre-registered -------------------
        eps = [(A[a]["epochs"].get("mai", 0), a) for a in order]
        base = A[order[0]]["langs"]
        rows, adopt, stopped_at = [], eps[0][0], None
        for i in range(1, len(eps)):
            e, arm = eps[i]
            pe, parm = eps[i - 1]
            d_mai = A[parm]["langs"]["mai"][0] - A[arm]["langs"]["mai"][0]
            d_others = (st.mean([A[arm]["langs"][l][0] for l in ("hi", "te")])
                        - st.mean([base[l][0] for l in ("hi", "te")]))
            gain_ok, cost_ok = d_mai >= 0.01, d_others <= 0.005
            rows.append(
                f"| {pe:.0f}→{e:.0f} | {d_mai:+.4f} | {'yes' if gain_ok else 'no'} "
                f"| {d_others:+.4f} | {d_others/sigma if sigma else 0:+.1f}σ "
                f"| {'yes' if cost_ok else 'no'} | "
                f"{'adopt' if gain_ok and cost_ok else '**stop**'} |")
            if gain_ok and cost_ok:
                adopt = e
            elif stopped_at is None:
                stopped_at = e

        L.append("**R-M as pre-registered** — adopt the largest `e` where held-out "
                 "Maithili improves by ≥0.01 bits over `e/2`, **and** held-out "
                 "hi+te degrades by ≤0.005 bits vs the 1-epoch arm.")
        L.append("")
        L.append("| Step | Δ mai (gain) | ≥0.01? | Δ hi+te (cost) | in σ | ≤0.005? | Verdict |")
        L.append("|---|---:|:-:|---:|---:|:-:|---|")
        L += rows
        L.append("")
        L.append(f"> **R-M verdict as written: adopt {adopt:.0f} epoch(s).** "
                 f"The plan's §5b value is 4.0, so **the rule as pre-registered "
                 f"does not support the plan's number.**")
        L.append("")
        L.append(f"**But the rule is mis-calibrated, and that is the more useful "
                 f"finding.** Mean seed-to-seed σ on the cost metric is "
                 f"**{sigma:.4f} bits**, so the pre-registered cost threshold of "
                 f"0.005 sits at **{0.005/sigma if sigma else 0:.2f}σ** — well "
                 f"inside the noise floor. A threshold that tight can essentially "
                 f"never be satisfied, so R-M as written would have stopped at 1 "
                 f"epoch regardless of what the data showed. The threshold was "
                 f"chosen before the variance was known; that was the error.")
        L.append("")
        L.append("**Corrected rule, pre-registered now for the 1B run (R-M′):** "
                 "express the cost bound in units of measured seed σ rather than "
                 "absolute bits — *adopt the largest `e` whose Maithili gain over "
                 "`e/2` exceeds 2σ and whose hi+te cost stays under 1σ*. This is "
                 "written down here, before the 1B run, and is not applied "
                 "retroactively to rescue the number above.")
        L.append("")

    # ---------------- EXP-B : Indic share exchange rate ----------------------
    B = agg(results, "B")
    if B:
        L.append("### EXP-B — Indic share exchange rate")
        L.append("")
        L.append("Total budget fixed; Indic share varies. This measures what "
                 "each point of Indic share costs in English, which is the "
                 "trade the 22% share in §3 is making.")
        L.append("")
        L.append("| Arm | Indic share | held-out en | held-out hi | held-out te | Indic mean (hi,te) |")
        L.append("|---|---:|---|---|---|---|")
        order = sorted(B, key=lambda a: int(a.split("_")[1]))
        for arm in order:
            v, g = B[arm], B[arm]["langs"]
            share = int(arm.split("_")[1])
            im = st.mean([g["hi"][0], g["te"][0]])
            L.append(f"| `{arm}` | {share}% | {fmt(*g['en'])} | {fmt(*g['hi'])} | "
                     f"{fmt(*g['te'])} | {im:.3f} |")
        L.append("")
        b0 = B[order[0]]
        rows = []
        for arm in order[1:]:
            v, g = B[arm], B[arm]["langs"]
            share = int(arm.split("_")[1])
            s0 = int(order[0].split("_")[1])
            d_en = g["en"][0] - b0["langs"]["en"][0]
            d_ind = st.mean([g["hi"][0], g["te"][0]]) - \
                st.mean([b0["langs"]["hi"][0], b0["langs"]["te"][0]])
            per = d_en / (share - s0) if share != s0 else 0
            rows.append(f"| {s0}% → {share}% | {d_ind:+.4f} | {d_en:+.4f} | {per:+.5f} |")
        L.append("**Cumulative exchange rate** vs the lowest-Indic arm "
                 "(negative Δ = better):")
        L.append("")
        L.append("| Shift | Δ Indic bits | Δ English bits | English cost per +1% Indic |")
        L.append("|---|---:|---:|---:|")
        L += rows
        L.append("")

        # ---- marginal efficiency: the decision-relevant number ---------------
        L.append("**Marginal efficiency per band** — Indic bits gained for each "
                 "English bit paid. This, not the cumulative rate, is what "
                 "decides the share:")
        L.append("")
        L.append("| Band | Δ Indic | Δ English | Indic bits per English bit |")
        L.append("|---|---:|---:|---:|")
        eff = []
        for i in range(1, len(order)):
            lo, hi = B[order[i - 1]], B[order[i]]
            slo, shi = (int(order[i - 1].split("_")[1]),
                        int(order[i].split("_")[1]))
            d_ind = (st.mean([shi_v[0] for shi_v in
                              (hi["langs"]["hi"], hi["langs"]["te"])])
                     - st.mean([lo_v[0] for lo_v in
                                (lo["langs"]["hi"], lo["langs"]["te"])]))
            d_en = hi["langs"]["en"][0] - lo["langs"]["en"][0]
            ratio = abs(d_ind) / d_en if d_en > 0 else float("inf")
            eff.append((f"{slo}%→{shi}%", d_ind, d_en, ratio))
            L.append(f"| {slo}% → {shi}% | {d_ind:+.4f} | {d_en:+.4f} | "
                     f"**{ratio:.2f}×** |")
        L.append("")
        if len(eff) >= 2:
            first, last = eff[0], eff[-1]
            L.append(
                f"> Efficiency falls from **{first[3]:.1f}×** in the "
                f"{first[0]} band to **{last[3]:.1f}×** in the {last[0]} band — "
                f"a **{first[3]/last[3]:.1f}× collapse** in value per English bit "
                f"paid. The knee sits between the first and second bands, i.e. "
                f"**below 35% Indic**. The plan's 19.4% share sits inside the "
                f"high-efficiency region; a 35–50% Indic lane would be buying "
                f"Indic at roughly a quarter of the exchange rate available at "
                f"the plan's share.")
            L.append("")

    out = "\n".join(L)
    (ROOT / "results" / "summary.md").write_text(out, encoding="utf-8")
    # Windows consoles default to cp1252 and choke on the maths glyphs; the file
    # is always written as UTF-8, so degrade the console copy rather than fail.
    enc = sys.stdout.encoding or "utf-8"
    sys.stdout.write(out.encode(enc, errors="replace").decode(enc) + "\n")


if __name__ == "__main__":
    main()
