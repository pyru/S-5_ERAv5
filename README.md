# V5 Mixture & Curriculum Plan

**Session 5 — ERA v5 · 1.5B params · 30B tokens**

A data-mixture and curriculum specification written as a testable hypothesis.
Every share is composed backward from a benchmark, sized against published
supply, and labelled with whether it can be filled from real data or only by
**repeating** or **generating**.

**Target model:** a Codex-style coding and agentic assistant, with controllable
reasoning depth, that is natively fluent in Indic languages. The mixture below is
an answer to that sentence, not a balanced allocation across everything.

> **Contents**
> [Target → mixture](#1-composing-backward-from-the-target) ·
> [Two supply facts](#2-two-supply-facts-that-constrain-everything) ·
> [Budget & stages](#3-budget-and-the-five-stage-curriculum) ·
> [Mixture](#4-the-mixture) ·
> [Indic four tiers](#5-the-indic-lane-four-tiers) ·
> [Agentic](#6-the-agentic-lane-mostly-built-not-collected) ·
> [Reasoning & effort dial](#7-the-reasoning-lane-and-the-effort-dial) ·
> [Long-context](#8-the-long-context-lane) ·
> [Honest accounting](#9-where-the-numbers-cannot-be-met-from-real-data) ·
> [OPUS floor](#10-opus-and-the-protected-always-on-floor) ·
> [Anneal reserve](#11-the-anneal-reserve) ·
> [Bands](#12-difficulty-and-reasoning-length-bands) ·
> [Transitions](#13-keeping-the-run-stable-when-the-mixture-moves) ·
> [Validation](#14-validation-the-plan-as-a-hypothesis) ·
> [Results](#15-executed-proxy-results) ·
> [Cleaning](#16-cleaning-contribution) ·
> [Weakest numbers](#17-the-weakest-numbers-in-this-plan)

---

## 1. Composing backward from the target

Each lane exists to win a specific benchmark, and each benchmark implies a
concrete training-data **shape** — including where the loss is applied.

| Capability | Benchmark | Training shape | Loss applied to | Lane |
|---|---|---|---|---|
| Repo-scale code editing | SWE-bench Verified | issue + repo → patch | the generated patch | Code, Agentic |
| Function calling | BFCL-v3 | prompt + tool schema → call | the call name + JSON args | Agentic |
| Multi-step tool use | τ-bench | full trajectory | plan + calls + final answer **only** | Agentic |
| Code synthesis | HumanEval, MBPP | prompt → function | the function body | Code |
| Grade-school math | GSM8K | problem → worked solution | the solution + answer | Math, Reasoning |
| Competition math | MATH | problem → derivation | the derivation + answer | Math, Reasoning |
| Indic understanding | **MILU** (hi, te) | MCQ, India-specific domains | the answer token | Indic |
| Indic generation | **IndicGenBench** (hi, te) | prompt → native-script text | the generated text | Indic |
| Long-context recall | RULER, HELMET | ≥8k sequence → answer | the answer | Long-context |
| Constraint following | IFEval | instruction → constrained output | the output | Instruction |

The two rows that drive the whole design are **SWE-bench + BFCL/τ-bench**
(the stated target) and **MILU** (the stated differentiator). Everything else is
sized to support them or to stop them from destroying general competence.

---

## 2. Two supply facts that constrain everything

Both verified against Sangraha's published per-language table — see
[mixture/supply.md](mixture/supply.md).

**Fact 1 — Maithili has 14.6M tokens in existence.** Sangraha is the largest
cleaned Indic corpus ever built (251B tokens, 22 languages). Its Maithili holding
is **14.6M tokens, with a zero in the unverified column and a zero in the
synthetic column** — Maithili was excluded from the MT expansion for being too
low-resource. At the 4-epoch repetition ceiling that is **58.4M trainable
tokens**. Any plan handing Maithili "1–2%" is quietly claiming 20–40 epochs.

**Fact 2 — the tier called *synthetic* does not exist as supply.** Sangraha's
"synthetic" 162B is machine-translation (~90B) plus romanisation (~72B).
**Model-generated Indic content has no public supply at all.** A synthetic-tier
share is not an allocation decision, it is a commitment to *manufacture* tokens,
and it must carry a generation budget. Same is true of the agentic lane (§6).

---

## 3. Budget and the five-stage curriculum

30B tokens at 1.5B params ≈ 20 tokens/param.

| Stage | Tokens | Share | Purpose |
|---|---:|---:|---|
| **S0 Seed** | 6.0B | 20% | Language, world knowledge, basic structure |
| **S1 Core** | 9.0B | 30% | Code and math enter in force |
| **S2 Depth** | 7.5B | 25% | Code/math/reasoning-heavy; agentic ramps |
| **S3 Long-context** | 3.0B | 10% | Sequence length extension, domain-balanced |
| **S4 Anneal** *(reserve)* | **4.5B** | **15%** | Low LR, protected Tier-A data only |

This mirrors what V4 actually did — general web fell ~70% → 18%, code rose
~13% → 35%, science/math rose ~7% → 39%. V5 follows the same shape with an
agentic lane V4 did not have.

**Tokenizer — one blocking prerequisite.** The plan was written against the S#2
10k multilingual BPE as a frozen input. Measuring it on held-out text this
session (§15.1) showed fertility degrades **3.2–4.1×** off its training articles.
Shares below are token-denominated and unaffected, but each token carries ~1/3
the content S#2's numbers implied. **The tokenizer must be retrained on a broad
Indic corpus, and re-measured on held-out data, before full-scale training.**

---

## 4. The mixture

Percentages within each stage; the right-hand columns are the whole-run result.

| Lane | S0 | S1 | S2 | S3 | S4 | **Total** | **Share** |
|---|---:|---:|---:|---:|---:|---:|---:|
| General web | 52 | 28 | 12 | 5 | 3 | 6.825B | **22.75%** |
| **Code** | 9 | 22 | **30** | 18 | 22 | 6.300B | **21.00%** |
| **Indic** | 20 | 20 | 18 | 10 | **26** | 5.820B | **19.40%** |
| Math & science | 7 | 15 | 22 | 8 | 16 | 4.380B | **14.60%** |
| **Agentic** | 3 | 7 | 10 | 8 | **20** | 2.700B | **9.00%** |
| Long-context | 0 | 0 | 0 | **45** | 2 | 1.440B | **4.80%** |
| Reasoning traces | 1 | 3 | 5 | 3 | 10 | 1.245B | **4.15%** |
| Reference | 7 | 4 | 2 | 2 | 0 | 0.990B | 3.30% |
| Instruction | 1 | 1 | 1 | 1 | 1 | 0.300B | 1.00% |
| | 100 | 100 | 100 | 100 | 100 | **30.000B** | **100%** |

**Read the S0 → S4 row for general web (52 → 3) and for code (9 → 22, peaking at
30 in S2).** That progression *is* the curriculum. A single flat mixture number
would hide it.

### Why these numbers

- **Code 21%** — the target is a Codex-style assistant, so code is the largest
  lane after general web, and in S2 it is the largest lane outright (30%).
  Supply is ~600–900B (The Stack v2) against a 6.3B need: **>95× headroom**,
  zero repetition. This is the cheapest large share in the plan.
- **General web 22.75%** — falls from 52% to 3%. It stays the biggest whole-run
  lane only because S0 is where language itself is learned. Supply >4T; it is
  never the constraint, so it absorbs every rounding decision.
- **Indic 19.4%** — the differentiator, and the only lane with a protected
  always-on floor above V4's 8% (§10). Sized at 19.4% rather than 25% because
  25% cannot be met from verified sources and would push the translated tier
  past the point where it starts teaching translationese instead of Telugu.
- **Agentic 9%** — up from what supply alone would allow, because this lane is
  **built, not collected** (§6). 9% is the level at which the synthesis bill is
  still payable.
- **Math & science 14.6%** — feeds GSM8K/MATH and, jointly with code, the
  reasoning traces that Sessions 17–18 will train on. Supply ~90B, ~20× headroom.
- **Reasoning traces 4.15%** — deliberately small in *pretraining*, because
  reasoning is taught later (§7). This share buys trace *structure*, not the
  reasoning capability itself.
- **Long-context 4.8%** — concentrated in S3, where it is 45% of the stage. Not
  new supply; a re-cut of the other lanes (§8).

---

## 5. The Indic lane: four tiers

The 5.82B Indic lane split across four tiers **and** three languages.

### 5a. Tier split

| Tier | Tokens | % of Indic | Available | Epochs | Verdict |
|---|---:|---:|---:|---:|---|
| **Verified** | 2.6184B | **45.0%** | 16.34B | 0.16 | Real supply, no repetition |
| **Unverified** | 1.190B | **20.4%** | 13.00B | 0.09 | Real — but 95% of it is Hindi |
| **Translated** | 1.540B | **26.5%** | 10.75B* | 0.14 | Real; capped on *quality*, not availability |
| **Synthetic** | 0.470B | **8.1%** | **0B** | — | **Must be generated** (§9) |
| **Total** | **5.818B** | 100% | | | |

\* Sangraha's per-language synthetic splits bundle native-script translation with
Latin romanisation (`hin_Deva` + `hin_Latn`). This plan excludes romanised text —
it trains a surface form MILU does not score — so the honest figure is ~half the
headline 21.5B. Still 7× the allocation, so the conclusion holds.

**Why verified gets the plurality (45%) despite being scarcest.** MILU is built
from Indian competitive-exam questions and deliberately weights India-specific
domains — local governance, arts, history. Machine-translated English Wikipedia
does not contain that knowledge; it contains English encyclopaedic knowledge
wearing Devanagari. Translated data buys *fluency*; verified data buys *the thing
MILU scores*. That is a claim, and [arm P3](proxy/proxy_spec.md#3-arms) is
designed to falsify it.

### 5b. Language × tier matrix

Billions of tokens. Parenthesised = available supply.

| | Verified | Unverified | Translated | Synthetic | **Total** | Max epochs |
|---|---:|---:|---:|---:|---:|---:|
| **Hindi** | 1.41 (12.62) | 0.88 (12.35) | 0.70 (~4.79) | 0.27 (gen) | **3.260** | 0.15 |
| **Telugu** | 1.15 (3.71) | 0.31 (**0.65**) | 0.84 (~5.96) | 0.20 (gen) | **2.500** | **0.48** |
| **Maithili** | 0.0584 (**0.0146**) | 0 (none exists) | 0 (none exists) | 0 | **0.058** | **4.00** |
| **Total** | 2.6184 | 1.190 | 1.540 | 0.470 | **5.818** | |

Cells are 3 s.f. and sum to 5.818 against a 5.820 lane — 2M tokens of rounding
slack, stated rather than hidden behind an extra digit.

Three things a reviewer should push on, stated before they have to:

- **Telugu's unverified tier is the tightest real tier in the plan** — 0.31B from
  0.65B available, 0.48 epochs. Telugu has more *translated* than
  *verified+unverified* combined, which is why its translated allocation (0.84B)
  exceeds Hindi's (0.70B) despite Telugu being the smaller lane. That is what
  exists.
- **Maithili is at a ceiling, not a target.** 58.4M tokens = 4.00 epochs of the
  entire world supply. §15.2 measures where degradation actually begins.
- **Maithili has no MILU coverage.** These tokens cannot be justified by
  benchmark movement. They buy script coverage and tokenizer fairness, and the
  plan says so rather than implying a leaderboard will reward it.

---

## 6. The agentic lane: mostly built, not collected

**2.700B tokens (9%)** — the lane the target model is named after, and the one
V4 had almost none of.

### 6a. Real supply vs synthesis

| Source | Samples | ~Tokens | Note |
|---|---:|---:|---|
| Agent Data Protocol (AgentInstruct, CodeActInstruct, SWE-Gym, Mind2Web) | >1.3M instances | ~2.0B | Unified format |
| Nebius SWE-rebench trajectories | 67,074 | ~1.0B | 1,823 Python repos |
| Lambda Hermes agent reasoning traces | — | 0.45B | Distilled from frontier models |
| SWE-Gym Raw | 64,689 | (in ADP) | 358 repos |
| Hermes FC v1 / Glaive FC v2 | 6,893 | ~0.01B | Short, many samples, few tokens |
| **Realistic unique total** | | **~3–5B** | |

| | Tokens | Share of lane |
|---|---:|---:|
| **Collected (real)** | 1.20B | 44% |
| **Synthesized** | 1.50B | 56% |

At 1.20B collected we are at **~0.3 epochs** of real supply — comfortable. The
other 1.50B must be generated: seed from real repositories and real tool schemas,
run an instruct model in a sandboxed harness, and **keep only trajectories whose
final state passes a verifier** (tests green, or the task's checker returns
success). Unverified generated trajectories are worse than no trajectories,
because they teach confident wrong tool use.

**Why samples and tokens both matter here.** Hermes/Glaive function-calling gives
6,893 *samples* but ~10M *tokens* — a rounding error in the budget despite
looking substantial in a sample count. ADP gives 1.3M samples and ~2.0B tokens
because each trajectory carries many steps and observations. A lane sized from
sample counts would misjudge its real training weight by two orders of magnitude.

### 6b. Loss masking — and what it does to the budget

Agentic data enters as **masked trajectories**, not plain next-token text:

| Trajectory segment | Loss? |
|---|---|
| User request | ❌ context |
| Model plan / thinking | ✅ trained |
| Tool call name + JSON args | ✅ trained |
| **Tool observation / result** | ❌ **context — never trained** |
| Final answer | ✅ trained |

Applying loss to tool observations would teach the model to **invent tool results
instead of calling the tool**. This is the single most important formatting rule
in the lane.

**The budget consequence, which is easy to miss.** In a realistic SWE-style
trajectory, observations (file contents, test output, search results) dominate
the token count. At an estimated **~35% supervised fraction**, the lane's 2.700B
tokens deliver only about **0.95B tokens that actually receive gradient**; the
other ~1.75B are context that consumes budget and compute while teaching nothing
directly.

That is a real cost and it is budgeted here rather than discovered later. It also
means a reviewer comparing "9% agentic" against "21% code" should know the
gradient-bearing comparison is closer to **3.2% vs 21%**. The 35% figure is an
estimate and is the first thing to measure on the assembled corpus.

---

## 7. The reasoning lane and the effort dial

**1.245B tokens (4.15%)** — and deliberately small, because **reasoning is not
taught in pretraining.**

Long reasoning traces mixed into pretraining do not produce a reasoning model.
The sequence is: pretraining establishes the base → SFT on worked traces teaches
the *structure* of multi-step solving → **RL with verifiable rewards** teaches
the model to actually get answers right, with a checker scoring the final answer
rather than a token-level target. That happens in **Sessions 17–18**.

So what this 4.15% buys is **trace structure and format familiarity**, so that
later SFT starts from a model that has seen the shape before. The bulk of the
reasoning corpus assembled now is **reserved raw material for a later stage**,
not spent here.

**The effort dial.** The deployed model exposes low / medium / high / ultra. That
control does not create reasoning at inference time — it selects among behaviours
the model was trained to produce. So the reserve must be a **distribution over
trace lengths**, not a pile of long traces:

| Effort setting | Band | Reasoning tokens | Share of the reasoning reserve |
|---|---|---|---:|
| *(none)* | R0 | 0 | 30% |
| **low** | R1 | 1–128 | 25% |
| **medium** | R2 | 129–512 | 25% |
| **high** | R3 | 513–2048 | 15% |
| **ultra** | R4 | 2049–8192 | 5% |

R0 is the largest band on purpose: a model that emits a trace for every input is
unusable, and answering directly when the answer is known is a *trained*
behaviour. Traces must span **mathematics, coding and general problem solving** —
a reserve drawn only from math would tie the effort dial to one domain.

Full band spec with a worked example at every level:
[mixture/bands.md](mixture/bands.md).

---

## 8. The long-context lane

**1.440B tokens (4.8%)**, of which 1.35B sits inside S3 where it is **45% of the
stage**. Introduced late, deliberately: the model should learn to preserve
information across long contexts *after* it can already read and reason, not
while learning everything at once.

Long-context is **not a source**. It is the other lanes re-cut — downsample
documents <4k tokens, upsample >8k. Its tokens are accounted in this row and
excluded from the source lanes' rows, so nothing is double-counted.

Evidence 1–5B tokens suffices for 128k extension: *Data Engineering for Scaling
LMs to 128K Context*. That paper's warning is load-bearing here — **naively
upsampling long documents from books alone underperforms; a balanced domain
mixture matters** — so S3's long-context draws proportionally from code, Indic,
math and reference rather than from books.

---

## 9. Where the numbers cannot be met from real data

| Lane / tier | Share | Fillable from real supply? | What actually happens |
|---|---:|---|---|
| **Indic — Maithili** | 0.058B | **No** | **Repeated 4.0×** over 14.6M unique tokens |
| **Indic — synthetic tier** | 0.470B | **No** | **Generated** (~390k generations) |
| **Agentic — 56% of lane** | 1.500B | **No** | **Generated**, verifier-filtered (§6a) |
| Indic — Telugu unverified | 0.31B | Yes, barely | 0.48 epochs of a 0.65B tier |
| Agentic — collected portion | 1.20B | Yes | ~0.3 epochs |
| Code / web / math / reference | 18.5B | Yes, comfortably | ≤0.2 epochs |

**Generation bill.** Indic synthetic 0.47B ≈ 390k generations; agentic synthetic
1.50B ≈ 300k trajectories at ~5k tokens each, before verifier rejection (assume
40% survive → ~750k attempts). Priced as API output tokens at ~$1–5/M this is
roughly **$2k–10k**; run open-weights on a 7–14B model it is GPU-days instead.
Either way it is a real line item and it belongs in the plan, not in a footnote.
[Arm P4](proxy/proxy_spec.md#3-arms) tests whether the Indic synthetic tier earns
its cost; if it matches an arm that zeroes it, the tier is cut.

**Maithili synthetic is deliberately *not* generated.** It is the obvious escape
from the 4-epoch ceiling, and it is refused: generating Maithili from a model
with almost no Maithili in it produces confident wrong Maithili, and with no MILU
coverage there is no instrument that would catch it. An uncheckable tier is worse
than a small one.

---

## 10. OPUS and the protected always-on floor

V5 uses **OPUS** for online data selection, as V4 did in production: score each
candidate batch by estimated usefulness against a proxy direction, keep the best
fraction. V4 retained **~40%** of candidate data for roughly a **6× effective
token multiplier** at a few percent compute overhead.

The failure mode is structural, not a bug: **the selector defines usefulness
through its proxy.** An English-heavy proxy undervalues native Indic text and
unfamiliar agentic trajectories — exactly the two capabilities this model exists
to have. Left alone it converges on general web, because that is where loss falls
fastest.

V4's answer was an always-on Indic lane at 8% of every batch. **V5 extends
protection to Indic, agentic and reasoning**, and raises the Indic floor because
Indic is the differentiator rather than a side goal.

### Always-on lanes — outside the selector entirely

| Lane | Floor (% of every batch) | Rationale |
|---|---:|---|
| **Indic** | **12%** | V4 used 8% for Indic alone; V5's Indic is the differentiator |
| ├ Telugu (absolute) | 5% | Otherwise the Indic lane silently becomes a Hindi lane |
| └ Maithili (absolute) | 0.15% | Otherwise it disappears entirely |
| **Agentic** | **6%** | Selector cannot score trajectories it has no proxy for |
| **Reasoning** | **2.5%** | Long traces look like high-loss noise to a proxy |
| **Total always-on** | **20.5%** | |

### Selector floors — OPUS operates, but is clipped

| Lane | Floor | Target |
|---|---:|---:|
| Code | 15% | 21.0% |
| Math & science | 9% | 14.6% |
| General web | 8% | 22.75% |

OPUS moves freely in the remaining **47.5%** (100 − 20.5 always-on − 32 selector floors).

**Enforcement is per-batch, not per-run.** A selector that starves a lane for 20B
tokens and repays it at the end has still destroyed that lane — the model passed
through the region where those tokens mattered. The floor is a hard clip on
selector weights before each batch is drawn.

---

## 11. The anneal reserve

**4.5B tokens = 15% of budget** = stage S4, held back from the main run and
**untouchable by OPUS**.

| Component | % of anneal | Tokens | Share in S0 → share in S4 |
|---|---:|---:|---|
| **Indic (verified tier only)** | 26% | 1.170B | 20% → **26%** |
| **Code (unit-test-verified only)** | 22% | 0.990B | 9% → **22%** |
| **Agentic (verifier-passed only)** | 20% | 0.900B | 3% → **20%** |
| Math & science (D3/D4 only) | 16% | 0.720B | 7% → 16% |
| Reasoning traces | 10% | 0.450B | 1% → **10%** |
| General web | 3% | 0.135B | 52% → **3%** |
| Long-context | 2% | 0.090B | 0% → 2% |
| Instruction | 1% | 0.045B | 1% → 1% |

The anneal is **capability-dense by construction**: agentic goes 3% → 20%,
reasoning 1% → 10%, while general web collapses 52% → 3%. The scarcest and
highest-value data is spent where capacity is highest and the LR is lowest.

**Only verified material enters.** Indic verified tier only; code only where unit
tests pass; agentic only where the trajectory's final state passed its checker.
The end of training is the worst possible place for data you cannot vouch for.

**This reserve only exists if it survives the main run.** If OPUS consumes the
best Indic and agentic data in S1, there is nothing special left to anneal on.
That is why §10's floors and this reserve are the same decision viewed twice: the
reserve is physically partitioned out of the corpus at shard-build time, before
the selector ever sees it.

---

## 12. Difficulty and reasoning-length bands

Full spec with a worked example at every level:
**[mixture/bands.md](mixture/bands.md)**.

Difficulty is assigned by **measured reference-model pass@1**
(Qwen2.5-7B-Instruct, frozen, 8 samples, verified against ground truth) — not by
hand, so the labels are reproducible and any item's band can be re-derived.

| Band | Reference pass@1 | Example (abridged) |
|---|---|---|
| **D1** | ≥ 0.90 | "₹12 per pen, cost of 7 pens?" → 84 |
| **D2** | 0.50–0.90 | Train timetable with halts → average *moving* speed |
| **D3** | 0.10–0.50 | Max interval overlap, Q queries, `O((N+Q) log N)` required |
| **D4** | < 0.10, verified solvable | Real timezone regression across 3 files, 214 tests must stay green |

Reasoning-length bands R0–R4 map onto the deployed effort dial as in §7.

**Length must be earned by difficulty.** The axes are not sampled independently:
a coupling matrix excludes 3,000-token derivations of `12 × 7` (teaches padding)
and bare answers to frontier problems (teaches guessing). Enforced at shard-build
time — violating shards fail the build.

Bands shift across stages: S0–S1 run flatter and easier (D1/D2 75%, R0 45%); the
anneal runs harder and longer (D3/D4 45%, R3/R4 20%). Front-loading D4 into a
model that cannot yet do D2 spends the scarcest data on a model that cannot learn
from it. [Arm P5](proxy/proxy_spec.md#3-arms) tests this against a uniform control.

---

## 13. Keeping the run stable when the mixture moves

Every stage boundary is a distribution shift, and a distribution shift is a
gradient shift. **V4 hit this directly: a sudden increase in the Hindi share,
interacting with frozen embeddings, drove the gradient norm up ~150× over a short
stretch.** An event that size can end a run.

This plan has **four** stage boundaries (S0→S1→S2→S3→S4), and the largest single
jumps are exactly the dangerous kind — general web 52→28 at S0→S1, and long-context
0→45 at S2→S3.

**Rules, all of them non-negotiable:**

1. **No mixture is ever stepped.** Every boundary is blended across a **1.5B-token
   warmup band** (5% of budget), linearly interpolating every lane weight from the
   old stage to the new. Four boundaries × 1.5B = **6.0B tokens under blend** —
   20% of the run is in transition, and that is the intended cost.
2. **Embeddings are never frozen across a transition band.** If a stage requires
   frozen embeddings, the mixture holds constant through that window. The V4
   incident was the *interaction*, not either factor alone.
3. **Gradient-norm alarm.** Auto-pause if grad-norm exceeds **3× the trailing
   100-step median**. Pause, do not just log — by the time a 150× spike is visible
   in a dashboard, the damage is done.
4. **Per-lane loss is monitored through every band**, not just aggregate loss. A
   lane can collapse while total loss looks healthy.
5. **The architecture and mixture are frozen before the main run.** Mixture
   changes are planned, infrequent, monitored transitions — not config edits.

Long-context deserves a specific note: S2→S3 changes *sequence length* as well as
domain mix, so it is the highest-risk boundary in the plan and its band is
extended to **2.5B tokens** with position-embedding scaling ramped over the same
window.

---

## 14. Validation: the plan as a hypothesis

Full pre-registered protocol: **[proxy/proxy_spec.md](proxy/proxy_spec.md)**.

**Screen at 1B → confirm at 3B → adopt only if the ranking survives.** Mixture
rankings invert across scale, so a single-scale proxy is not evidence. If a
decision's 1B ranking flips at 3B it is **scale-unresolved** and the conservative
default stands.

- **Setup:** 1B × 6B tokens/arm (screen), 3B × 12B (confirm), 3 seeds, equal
  tokens across arms.
- **Primary metric:** MILU macro-average (hi, te) for Indic decisions; **SWE-bench
  Verified + BFCL-v3** for the coding/agentic decisions. Declared up front to
  prevent post-hoc metric shopping.
- **Cost:** ~1,050 H100-hours ≈ **$2.1k** — the price of not guessing on a 30B run.

| Arm | Change | Rule | Consequence if it fires |
|---|---|---|---|
| P0 | Plan as written | — | reference |
| P1 | Indic 10% | R-B: P0−P1 < +1.0 MILU | Indic isn't earning it → cut, move to code |
| P2 | Indic 30% | R-A: P2−P0 ≥ +1.5 MILU, MMLU ≥ −0.7 | Raise Indic |
| P3 | Indic tiers 20/15/60/5 (MT-heavy) | R-C: P3−P0 ≥ −0.3 MILU | **Abandon the 45% verified share** |
| P4 | Indic synthetic tier → 0 | R-D: P4−P0 ≥ −0.3 MILU | Cut the tier, save the generation cost |
| P5 | Uniform difficulty schedule | R-E: P5−P0 ≥ −0.3 GSM8K & HumanEval | Drop the staged curriculum |
| **P6** | **Agentic 9% → 4%** | **R-G: P0−P6 < +2.0 BFCL** | **The synthesis bill isn't buying anything → cut** |
| **P7** | **Agentic synthetic → 0 (collected only)** | **R-H: P7−P0 ≥ −1.5 BFCL** | Stop generating trajectories |
| M1–M16 | Maithili 1/2/4/8/16 epochs | R-M (§15.2) | Sets the epoch cap empirically |

All Δ judged by paired bootstrap (10k resamples, seeds pooled, p<0.05). Guardrails:
any arm dropping MMLU >1.0, HumanEval/GSM8K >2.0 is rejected regardless.

**The agentic arms need a surrogate at 1B.** A 1B model is at floor on BFCL, so
P6/P7 cannot be ranked on their primary metric at screen scale. They are screened
on **tool-call format validity** and **held-out loss over supervised spans only**
— both of which a 1B model can move — and R-G/R-H are evaluated **at 3B only**.
The 1B surrogates act purely as a promotion gate. Detail in
[proxy_spec.md §6](proxy/proxy_spec.md#6-what-is-not-proxied).

**Not proxied, and named so the plan does not overclaim:** long-context beyond
8k; the anneal composition (needs the main run first); and OPUS's own retention
rate, a V4-inherited number this plan reuses without re-deriving.

---

## 15. Executed proxy results

### 15.1 The result that changed the plan: tokenizer fertility collapses out-of-domain

`proxy/fertility_check.py` · [results/fertility.json](proxy/results/fertility.json)

S#2 trained the 10k multilingual BPE on four Wikipedia "India" articles and
reported fertility **on those same articles**. Re-measured on the 691 held-out
articles cleaned this session — text the tokenizer has never seen, identical unit
policy:

| Language | S#2 in-domain | Held-out (S#5) | Degradation |
|---|---:|---:|---:|
| Hindi | 0.5868 | 1.9378 | **3.30×** |
| Telugu | 0.6809 | **2.8002** | **4.11×** |
| Maithili | 0.7428 | 2.3611 | **3.18×** |

1. **S#2's headline tokenizer numbers were in-domain and overstate quality by
   3–4×.** The reported "spread 0.1560 / score 6410" describes the training
   article, not the language.
2. **The ranking inverts.** In-domain, Maithili was the most expensive language
   and an earlier draft of this plan used that to argue the Maithili lane was
   underpriced. On held-out text **Telugu is the most expensive** (2.8002) and
   Maithili is cheaper. That argument was wrong and has been removed.

Consequence: shares are token-denominated so they do not move, but the Indic lane
delivers roughly a third of the *content* it appears to. The fix is not to change
the share — it is to **retrain the tokenizer before V5 starts**. Vocabulary is a
mixture decision this plan had been treating as settled.

### 15.2 Mixture arms (EXP-A, EXP-B)

**Executed at S0 scale** — 1.31M params (d=96, 3L/3H, ctx 128), 220 steps, 800,000 tokens/arm, 3 seeds per arm, on CPU. This is ~800× below the 1B screen in [proxy_spec.md](proxy/proxy_spec.md) and is reported as evidence for the **data-side mechanisms only** (repetition returns, share exchange rate) — not for capability benchmarks.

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

---

### 15.3 What EXP-A does and does not settle

**It does not validate the plan's 4.0-epoch Maithili cap, and the reason is a
flaw in my own experiment design rather than a fact about Maithili.**

Two things went wrong, and both are worth stating plainly:

1. **The pre-registered cost threshold was inside the noise floor.** R-M bounded
   the hi+te cost at 0.005 bits; measured seed sigma is 0.0528. A 0.09-sigma
   threshold can essentially never be satisfied, so R-M would have returned
   "1 epoch" no matter what the data showed. That is a rule-calibration error,
   committed before the variance was known. R-M' (sigma-relative) is pre-registered
   above for the 1B run, and is deliberately *not* applied retroactively here.

2. **EXP-A conflates epochs with budget share.** At a fixed 800k-token budget, a
   32.7k Maithili pool at 16 epochs consumes **65% of the run**. In the actual
   plan Maithili is **0.19%** of 30B. So the measured cost to Telugu and English
   is overwhelmingly an artifact of the inflated share, not of repetition. Under
   the corrected R-M' the answer would be 2 epochs — but that number is just as
   contaminated by the same confound.

**What EXP-A does show, and it is not nothing:** held-out Maithili loss improves
monotonically and without saturation all the way to 16 epochs (10.554 -> 10.298 ->
9.947 -> 9.407 -> 8.842). The Muennighoff degradation regime **did not appear**.
The most likely reason is that a 1.31M-parameter model is nowhere near able to
memorise a 32.7k-token pool, so the mechanism the 4-epoch ceiling describes
cannot express itself at this scale.

**Consequence for the plan:** the 4.0-epoch Maithili cap stays, but it now rests
on the literature prior alone and is explicitly **untested**. The corrected
experiment for the 1B run holds Maithili's *budget share* fixed and varies only
the *unique pool size*, which separates the two variables this run confounded.

### 15.4 What EXP-B settles

EXP-B is the clean result of the two, because varying the Indic share is exactly
the decision being made and there is no confound.

**The marginal exchange rate collapses 6.8x across the range.** Buying Indic is
worth ~9 Indic bits per English bit at the 10->22% band, ~2.9x at 22->35%, and
~1.3x at 35->50%. The knee is below 35%.

This is direct evidence for the plan's **19.4% Indic share** and direct evidence
against the 25%+ figure the session brief floats as a strawman: at 35-50% the
model is paying roughly four times as much English per point of Indic as it pays
at the plan's share. It also supports the pre-registered expectation for
[arm P2](proxy/proxy_spec.md#3-arms) (Indic 30%) — P2 should show gains, but
gains bought at a materially worse rate, and R-A's +1.5 MILU bar is the right
place to make it prove itself.

**Caveat that applies to both experiments:** S0 measures held-out *loss*, not
benchmark accuracy. Lower Indic bits/token is a necessary condition for MILU
movement, not a sufficient one. Nothing here licenses a claim about MILU,
SWE-bench or BFCL.

---

## 16. Cleaning contribution

Aimed at the slots the mixture shows to be starved — **Maithili and Telugu**
(§5b). Pipeline: [clean/](clean/), per-filter datasheet:
**[clean/datasheet.md](clean/datasheet.md)**.

Source is Wikipedia raw wikitext via the MediaWiki Action API, `list=allpages`
walked in fixed lexical order from a fixed start — deterministic, so a rebuild
reproduces the same corpus. Faithful-unit policy is identical to S#2.

| Language | Docs in | Units in | Docs kept | **Units kept** | Yield |
|---|---:|---:|---:|---:|---:|
| **Maithili** | 2,000 | 231,322 | 315 | **118,360** | 51.2% |
| **Telugu** | 500 | 207,689 | 293 | **126,515** | 60.9% |
| Hindi | 900 | 147,653 | 83 | **76,388** | 51.7% |
| **Total** | **3,400** | **586,664** | **691** | **321,263** | **54.8%** |

Nine-filter cascade, cheapest first, each document charged to the *first* filter
that rejects it: parse → length → script-ratio → symbol-ratio → line-dup →
n-gram-dup → exact-dedup → MinHash near-dedup → PII scrub. The dominant rejection
is `F2_length` — **1,636 of 2,000 Maithili documents are stubs below 150 units**,
which is itself a measurement of how thin the Maithili wiki is, and independent
corroboration of Fact 1.

**One threshold was moved, and it was moved by data.** The Gopher-style
symbol-to-word filter at 0.35 was discarding 41% of Telugu documents. The
distribution turned out to be **bimodal for Telugu only**: a prose mode at 0.2–0.4
and a second mode at 0.5–0.7 that is almost entirely auto-generated list articles.
Two effects push Telugu right of Hindi — a larger list-article population, and an
agglutinative script that yields fewer word tokens for the same content, inflating
a symbols/words ratio. Retuning to the observed valley at **0.50** recovered
**27,560 units** of real prose (yield 47.6% → 60.9%) while still removing the list
mode.

**Known limitation.** The `allpages` lexical walk biases toward numerically- and
short-titled articles. The corpus is reproducible but **not representative**. A
stride over a larger listing fixes this and is the first change on a rebuild.

The cohort's cumulative target is a team-level figure not available to this repo,
so this reports the contribution delivered — **321,263 faithful units, 691
documents, 88% of them Maithili or Telugu** — rather than a percentage of it.

---

## 17. The weakest numbers in this plan

Volunteered, because a reviewer will find them anyway.

1. **The agentic 35% supervised-token fraction (§6b) is an estimate, not a
   measurement.** It scales the lane's real gradient contribution from 9% to
   ~3.2%, so if it is wrong the whole agentic sizing is wrong. Measuring it on
   the assembled corpus is the single highest-value follow-up in this document.
2. **1.50B of synthesized agentic trajectories is the largest unbacked commitment
   here.** It assumes a verifier-filtered generation pipeline that does not exist
   yet and a 40% survival rate that is a guess. Arms P6/P7 exist to kill it early.
3. **The 45% verified Indic share is an argument, not a measurement** until P3 runs.
4. **OPUS's ~40% retention and 6× effective-token multiplier are inherited from
   V4 and reused without re-derivation** at V5's scale and mixture.
5. **The executed proxy is far below the specified scale.** §15 supports
   *data-side* mechanisms (repetition returns, share exchange rates). It says
   nothing about SWE-bench, BFCL or MILU and is not presented as if it does.
6. **The 4.0-epoch Maithili cap is now explicitly untested.** EXP-A was designed
   badly — it conflated epochs with budget share (16 epochs of Maithili ate 65%
   of the S0 run against 0.19% in the plan), and its pre-registered cost
   threshold sat at 0.09σ. Both failures are written up in §15.3 rather than
   quietly re-tuned. The cap stands on the literature prior alone until the
   corrected 1B experiment runs.
7. **Reference-lane supply (~10B) is the least-audited number** — it aggregates
   Wikipedia, books and arXiv abstracts without per-source verification.

---

## Repository layout

```
README.md                    this plan
verify.py                    124 mechanical consistency checks -- run this first
mixture/
  mixture.yaml               machine-readable mixture + curriculum spec
  supply.md                  supply inventory + evidence (samples AND tokens)
  bands.md                   difficulty + reasoning-length bands, worked examples
proxy/
  proxy_spec.md              pre-registered 1B/3B protocol + decision rules
  run_proxy.py               executed sub-scale runner
  fertility_check.py         tokenizer fertility, in-domain vs held-out
  summarize.py               applies the pre-registered rules to results
  results/                   real numbers
clean/
  fetch_indic.py             deterministic Wikipedia fetch (starved languages)
  clean_pipeline.py          9-filter cleaning cascade
  make_datasheet.py          generates datasheet.md from the run report
  datasheet.md               per-filter yield table + threshold evidence
  data/                      cleaned corpus output
```

## How to test and confirm this plan

```bash
pip install pyyaml && python verify.py
```

`verify.py` mechanically checks every claim in this repo that *can* be checked.
It does not judge whether the plan is a good plan — it checks that the plan is
internally consistent and that its stated numbers match the artifacts they came
from. **Exit code 0 means every check passed.**

| Family | What it proves |
|---|---|
| **A** Mixture arithmetic | Every stage column sums to 100; every lane's stage percentages actually produce its declared total; shares sum to 1.0; Indic tier cells reconcile to language cells; floors and anneal composition sum correctly |
| **B** Indic supply | Every allocation is re-divided by Sangraha's **published** per-language supply and checked against the 4-epoch ceiling. Catches wishful accounting directly: allocate Maithili 1% and B2 fails |
| **C** Cleaning artifacts | kept + rejected == input for every language; the README's cleaning total equals `clean_report.json`; every cleaned corpus file exists and is non-empty |
| **D** Tokenizer fertility | The README's fertility table is quoted from `fertility.json` to 4 dp; held-out is worse than in-domain; the Telugu > Maithili ordering claim holds |
| **E** Proxy results | ≥3 seeds per arm; every language has held-out documents; EXP-A actually spans the epoch ladder; **total budget is fixed across arms** (a clipped arm would silently fake a flat curve) |
| **F** Cross-document | Every lane share and token total in `mixture.yaml` appears verbatim in the README; stage sizes match; the V4 incident, OPUS, the loss-masking rule and the full D/R band sets are all present |
| **G** Links | Every relative link in every markdown file resolves to a file that exists |

Current status: **140 checks pass, 0 fail.**

It has already earned its keep — it caught two live inconsistencies (an Indic
tier total rounded to 3 d.p. that no longer reconciled with its language cells,
and a selector free-range that did not complement the floors), and it caught that
`mixture.yaml` was not actually machine-readable because YAML 1.1 rejects
`30.0e9` as a float and silently parsed it as a string.

**What `verify.py` deliberately does not do.** It cannot tell you the mixture is
*right* — only proxy runs can, which is what §14 and §15 are for. A plan can pass
all 124 checks and still be a bad plan; that is the difference between
consistency and validity, and it is why the proxy protocol exists.

## Reproduce

```bash
pip install tokenizers torch numpy requests regex beautifulsoup4 lxml markdownify pyyaml

cd clean
python fetch_indic.py --lang mai --n 3000 --workers 2
python fetch_indic.py --lang te  --n 1500 --workers 2
python clean_pipeline.py mai te hi && python make_datasheet.py

cd ../proxy
python fertility_check.py
python run_proxy.py --exp both --seeds 3 --budget 800000 --steps 220
python summarize.py

# 3. confirm the whole plan is internally consistent
cd .. && python verify.py
```

## Prior sessions this builds on

- **S#2** — the 10k multilingual BPE (en/hi/te/mai) this plan was written
  against, and whose in-domain fertility numbers §15.1 refutes.
- **S#3–S#4** — the cleaned, deduplicated, provenance-stamped shards this
  mixture allocates over; §16 extends that cleaning into the starved lanes.
