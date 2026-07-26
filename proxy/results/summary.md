**Executed at S0 scale** — 1.31M params (d=96, 3L/3H, ctx 128), 220 steps, 800,000 tokens/arm, 3 seeds per arm, on CPU. This is ~800× below the 1B screen in [proxy_spec.md](proxy_spec.md) and is reported as evidence for the **data-side mechanisms only** (repetition returns, share exchange rate) — not for capability benchmarks.

Corpus: the S#2 snapshots plus this session's newly cleaned Indic data (§11). Held-out documents were split off **before** any repetition, so repeated training documents never appear in eval.

| Pool | Train tokens | Train docs | Held-out docs |
|---|---:|---:|---:|
| en | 91,706 | 234 | 31 |
| hi | 168,168 | 235 | 31 |
| te | 347,203 | 338 | 45 |
| mai | 32,708 | 33 | 39 |

### EXP-A — Maithili repetition ceiling (rule R-M)

Total token budget fixed. Only the number of epochs over the pinned Maithili pool varies; the remainder is backfilled with hi/te/en. Lower bits/token is better.

| Arm | Maithili epochs | Maithili tokens | held-out **mai** | held-out hi | held-out te | held-out en |
|---|---:|---:|---|---|---|---|
| `mai_ep1` | 1.0 | 32,708 | **10.554 ±0.020** | 10.682 ±0.036 | 10.321 ±0.047 | 13.889 ±0.072 |
| `mai_ep2` | 2.0 | 65,416 | **10.298 ±0.074** | 10.617 ±0.059 | 10.431 ±0.113 | 13.923 ±0.096 |
| `mai_ep4` | 4.0 | 130,832 | **9.947 ±0.049** | 10.550 ±0.051 | 10.588 ±0.076 | 14.063 ±0.039 |
| `mai_ep8` | 8.0 | 261,664 | **9.407 ±0.008** | 10.536 ±0.041 | 10.889 ±0.037 | 14.450 ±0.143 |
| `mai_ep16` | 16.0 | 523,328 | **8.842 ±0.018** | 10.645 ±0.039 | 12.028 ±0.028 | 15.855 ±0.257 |

**R-M as pre-registered** — adopt the largest `e` where held-out Maithili improves by ≥0.01 bits over `e/2`, **and** held-out hi+te degrades by ≤0.005 bits vs the 1-epoch arm.

| Step | Δ mai (gain) | ≥0.01? | Δ hi+te (cost) | in σ | ≤0.005? | Verdict |
|---|---:|:-:|---:|---:|:-:|---|
| 1→2 | +0.2567 | yes | +0.0227 | +0.4σ | no | **stop** |
| 2→4 | +0.3508 | yes | +0.0679 | +1.3σ | no | **stop** |
| 4→8 | +0.5396 | yes | +0.2112 | +4.0σ | no | **stop** |
| 8→16 | +0.5650 | yes | +0.8349 | +15.8σ | no | **stop** |

> **R-M verdict as written: adopt 1 epoch(s).** The plan's §5b value is 4.0, so **the rule as pre-registered does not support the plan's number.**

**But the rule is mis-calibrated, and that is the more useful finding.** Mean seed-to-seed σ on the cost metric is **0.0528 bits**, so the pre-registered cost threshold of 0.005 sits at **0.09σ** — well inside the noise floor. A threshold that tight can essentially never be satisfied, so R-M as written would have stopped at 1 epoch regardless of what the data showed. The threshold was chosen before the variance was known; that was the error.

**Corrected rule, pre-registered now for the 1B run (R-M′):** express the cost bound in units of measured seed σ rather than absolute bits — *adopt the largest `e` whose Maithili gain over `e/2` exceeds 2σ and whose hi+te cost stays under 1σ*. This is written down here, before the 1B run, and is not applied retroactively to rescue the number above.

### EXP-B — Indic share exchange rate

Total budget fixed; Indic share varies. This measures what each point of Indic share costs in English, which is the trade the 22% share in §3 is making.

| Arm | Indic share | held-out en | held-out hi | held-out te | Indic mean (hi,te) |
|---|---:|---|---|---|---|
| `indic_10` | 10% | 11.990 ±0.072 | 13.728 ±0.110 | 13.544 ±0.368 | 13.636 |
| `indic_22` | 22% | 12.129 ±0.054 | 12.552 ±0.197 | 12.238 ±0.133 | 12.395 |
| `indic_35` | 35% | 12.414 ±0.018 | 11.808 ±0.064 | 11.351 ±0.046 | 11.579 |
| `indic_50` | 50% | 12.802 ±0.017 | 11.319 ±0.021 | 10.821 ±0.061 | 11.070 |

**Cumulative exchange rate** vs the lowest-Indic arm (negative Δ = better):

| Shift | Δ Indic bits | Δ English bits | English cost per +1% Indic |
|---|---:|---:|---:|
| 10% → 22% | -1.2411 | +0.1387 | +0.01156 |
| 10% → 35% | -2.0571 | +0.4240 | +0.01696 |
| 10% → 50% | -2.5658 | +0.8115 | +0.02029 |

**Marginal efficiency per band** — Indic bits gained for each English bit paid. This, not the cumulative rate, is what decides the share:

| Band | Δ Indic | Δ English | Indic bits per English bit |
|---|---:|---:|---:|
| 10% → 22% | -1.2411 | +0.1387 | **8.95×** |
| 22% → 35% | -0.8161 | +0.2852 | **2.86×** |
| 35% → 50% | -0.5087 | +0.3875 | **1.31×** |

> Efficiency falls from **8.9×** in the 10%→22% band to **1.3×** in the 35%→50% band — a **6.8× collapse** in value per English bit paid. The knee sits between the first and second bands, i.e. **below 35% Indic**. The plan's 19.4% share sits inside the high-efficiency region; a 35–50% Indic lane would be buying Indic at roughly a quarter of the exchange rate available at the plan's share.
