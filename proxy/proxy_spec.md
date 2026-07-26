# Proxy experiment protocol — pre-registered

Every number in the V5 mixture is a hypothesis. This document states, **before**
any full-scale run, which numbers are at risk, what experiment tests each one,
what metric decides it, and what result would make us **abandon** the plan's
current value. Pre-registration matters: a decision rule written after seeing the
numbers is not a decision rule.

---

## 0. Why 1B and 3B, and what that does *not* buy

Mixture rankings are known to be unstable across scale. A proxy at a single small
scale can rank arms in an order that inverts by 1.5B. So the protocol is:

1. **Screen** all arms at **1B params**.
2. **Confirm** the top-2 arms plus the baseline at **3B params**.
3. **Adopt** only if the 1B ranking is *preserved* at 3B (rank-stability gate).

If the 1B→3B ranking flips for a decision, that decision is declared
**scale-unresolved** and the plan keeps the conservative default rather than
trusting the cheaper run. This gate is the point of running two scales at all.

## 1. Fixed training setup (held constant across all arms)

| | Screen | Confirm |
|---|---|---|
| Params | 1.0B (non-emb) | 3.0B |
| Tokens / arm | 6B | 12B |
| Context | 4,096 (8,192 for L-arms) | 4,096 |
| Optimiser | AdamW, β=(0.9,0.95), wd 0.1, grad-clip 1.0 | same |
| LR | 3e-4, cosine → 10%, 1% warmup | 2.4e-4 |
| Batch | 2M tokens | 4M tokens |
| Seeds | 3 (1000/1001/1002) | 2 |
| Tokenizer | S#2 10k multilingual BPE, frozen | same |

6B tokens at 1B params is deliberately *below* Chinchilla. The proxy is for
**ranking mixtures**, not for producing a good model; equal-token comparison is
what makes arms comparable.

**Cost.** 1B × 6B tokens ≈ 6ND = 3.6e19 FLOPs ≈ **3.1 h on 8×H100** at 40% MFU.
Screen = 6 arms × 3 seeds × 3.1 h = **56 GPU-hours ×8 = ~450 GPU-h**.
Confirm = 3 arms × 2 seeds × 12.4 h = **74 h ×8 = ~600 GPU-h**.
Total ≈ **1,050 H100-hours ≈ $2.1k at $2/GPU-h.** That is the entire cost of not
guessing on a 30B-token run.

## 2. Metrics

| Lane | Primary metric | Instrument |
|---|---|---|
| Indic | **MILU accuracy**, macro-avg over hi + te | 5-shot, MCQ log-likelihood |
| Indic generation | IndicGenBench chrF (hi, te) | 1-shot |
| Maithili | held-out Maithili bits/token | no benchmark exists — §5 |
| English | MMLU 5-shot | log-likelihood |
| Math | GSM8K 8-shot maj@1 | exact match |
| Code | HumanEval pass@1 | unit tests |
| Agentic | BFCL-v3 overall | function-call match |
| Long-context | RULER @ 8k | recall |

**Primary decision metrics, declared up front to prevent metric shopping:**

| Decision family | Primary metric | Arms it decides |
|---|---|---|
| Indic share and tier split | **MILU macro-avg (hi, te)** | P1, P2, P3, P4 |
| Coding / agentic share | **SWE-bench Verified + BFCL-v3** | P6, P7 |
| Curriculum ordering | **GSM8K + HumanEval** | P5 |
| Maithili epochs | **held-out Maithili bits/token** | M1–M16 |

Everything else is a guardrail. Two primary metrics exist because the plan makes
two independent bets — Indic as the differentiator, coding/agentic as the target
capability — and a single metric would let one hide a regression in the other.

## 3. Arms

Baseline **P0** is the plan as written in `../README.md`.

| Arm | What it changes | Hypothesis under test |
|---|---|---|
| **P0** | Plan as specified: Indic 19.4%, tiers 45/20/27/8, agentic 9% | — (reference) |
| **P1** | Indic 10% (tiers unchanged) | Is 19.4% Indic buying enough MILU to justify the cost? |
| **P2** | Indic 30% (tiers unchanged) | Are we *under*-spending on Indic? |
| **P3** | Indic 19.4%, tiers **20/15/60/5** (translation-heavy) | Is expensive verified data worth it vs cheap MT? |
| **P4** | Indic 19.4%, synthetic tier → 0, backfilled with translated | Does the generated synthetic tier earn its cost? |
| **P5** | Uniform difficulty schedule (no stage band shift) | Does the staged difficulty curriculum in `bands.md` help? |
| **P6** | **Agentic 9% → 4%**, surplus to code | Is the agentic synthesis bill buying BFCL/SWE-bench? |
| **P7** | **Agentic 9%, synthesized → 0** (collected only, 1.2B) | Do *generated* trajectories beat just using real ones? |

P6 and P7 exist because the agentic lane is the plan's largest unbacked
commitment: **1.50B of its 2.70B tokens do not exist and must be generated**
(README §6a). P7 is the cheaper test — if collected-only matches P0, the entire
generation pipeline is unnecessary. P6 is the harsher one — if a 4% agentic lane
matches a 9% one, the share itself is wrong.

P3 is the most important arm in the protocol. Verified Indic data is scarce and
costly; translated data is abundant. If P3 ≥ P0 on MILU, the plan's 45% verified
share is **wrong** and the budget should move to translation. The plan asserts it
will not, on the grounds that MILU is explicitly built on India-specific cultural
and civic knowledge that translated English Wikipedia does not contain — but that
is a claim, and P3 is how it gets tested.

## 4. Decision rules — written before the runs

Let Δ be (arm − P0), in points, averaged over seeds.

| Rule | Condition | Action |
|---|---|---|
| **R-A** | P2 − P0 ≥ **+1.5 MILU** *and* MMLU drop ≤ **0.7** | Raise Indic to 35% |
| **R-B** | P0 − P1 < **+1.0 MILU** | Indic 22% is not earning its cost → cut to 10–15%, move budget to math/code |
| **R-C** | P3 − P0 ≥ **−0.3 MILU** (i.e. MT is no worse) | Abandon the 45% verified share; re-plan Indic tiers toward translation |
| **R-D** | P4 − P0 ≥ **−0.3 MILU** | Drop the synthetic tier entirely; it is not worth the generation cost |
| **R-E** | P5 − P0 ≥ **−0.3** on GSM8K *and* HumanEval | Drop the staged difficulty schedule; simplify to uniform |
| **R-G** | P0 − P6 < **+2.0 BFCL-v3** | Agentic 9% is not earning its cost → cut to 4%, surplus to code |
| **R-H** | P7 − P0 ≥ **−1.5 BFCL-v3** | Generated trajectories add nothing → drop the synthesis pipeline entirely |
| **R-F** | Any arm's ranking vs P0 **inverts** between 1B and 3B | Declare scale-unresolved; keep P0 |

**Significance.** All Δ are judged by paired bootstrap over the eval set
(10,000 resamples), seeds pooled, **p < 0.05**. A Δ that clears the threshold but
not the p-test is recorded as *not established*, not as a win.

**Guardrail floors — violated by any arm ⇒ arm rejected regardless of MILU:**
MMLU ≥ P0 − 1.0 · HumanEval ≥ P0 − 2.0 · GSM8K ≥ P0 − 2.0 · BFCL ≥ P0 − 3.0.

## 5. Maithili — the sub-experiment with no benchmark

Maithili has no MILU coverage (`../mixture/supply.md` §1), so it cannot be judged
on the primary metric. It gets its own arm set, judged on **held-out Maithili
bits/token** with held-out documents split off *before* any repetition.

| Arm | Maithili epochs |
|---|---|
| M1 | 1 |
| M2 | 2 |
| M4 | 4 ← plan's value |
| M8 | 8 |
| M16 | 16 |

**Decision rule R-M.** Adopt the largest epoch count `e` such that
held-out Maithili bits/token improves by ≥ 0.01 over `e/2`, **and** held-out
Hindi+Telugu bits/token degrades by ≤ 0.005 versus M1. This makes the epoch cap
an *observed* crossover rather than a citation to a general scaling law.

> **This is the arm that was actually executed at sub-scale.** See §7 and
> [results/](results/).

## 6. What is *not* proxied

Stated so the plan does not overclaim:

- **Long-context beyond 8k.** RULER @ 8k is measurable at 1B; 128k is not, at
  this budget.
- **Anneal composition.** Testing the anneal properly needs the stable phase to
  finish first; it is a second-round experiment.
- **OPUS's ~40% retention and 6× effective-token multiplier.** Inherited from V4
  and reused at V5's scale and mixture without re-derivation.

### The agentic arms need a surrogate at 1B

A 1B model scores near floor on BFCL-v3, so P6/P7 **cannot be ranked on their
primary metric at the screen scale**. Rather than drop them or pretend
otherwise, they are screened on two surrogates that a 1B model *can* move, and
confirmed on BFCL only at 3B:

| Scale | Metric for P6/P7 | Why it works there |
|---|---|---|
| **1B screen** | **Tool-call format validity** — fraction of generated calls that parse as JSON and name a tool in the provided schema | A 1B model reliably learns call *syntax* long before it learns tool *choice*; this separates "has seen trajectories" from "has not" |
| **1B screen** | Held-out loss on a reserved agentic trajectory set, computed **only over supervised spans** (§ README 6b masking) | Directly measures whether the lane is being learned, independent of task success |
| **3B confirm** | **BFCL-v3 overall + SWE-bench Verified (lite)** | Only here is task success above floor |

**Consequence for the decision rules.** R-G and R-H are evaluated **at 3B only**.
At 1B the surrogates are used solely as a *gate*: if an arm does not separate on
format validity or supervised-span loss at 1B, it is not promoted to the 3B
confirm run. This keeps the cheap stage cheap without letting it decide something
it cannot measure.

## 7. Executed sub-scale run (S0)

The 1B/3B protocol above needs GPUs this project does not have. What *was* run is
an honest scale-down, `run_proxy.py`, at ~1.3M params on the real S#2 + newly
cleaned corpus, testing the two mechanisms that are observable at small scale:

- **EXP-A** = the Maithili repetition arms M1/M2/M4/M8/M16 (§5), decision rule R-M.
- **EXP-B** = the Indic-share arms P1/P0/P2 plus a 50% extreme (§3), measuring the
  English↔Indic exchange rate.

**What S0 can and cannot support.** It measures *data-side* mechanisms —
repetition returns and share exchange rates — which manifest at any scale because
they are properties of the token distribution. It cannot measure *capability*
outcomes (MILU, GSM8K, BFCL), which need a model large enough to have the
capability at all. S0 results are therefore reported as evidence for R-M and for
the *shape* of the Indic-share curve, and explicitly **not** as evidence for the
capability-lane shares.

Results: [results/](results/) and the summary table in the top-level README.
