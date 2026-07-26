# Difficulty bands and reasoning-length bands

Two orthogonal axes. **Difficulty** is a property of the *problem*.
**Reasoning length** is a property of the *target response*. They are labelled
separately, then coupled by an explicit rule (§3), because the most common
failure in reasoning data is long traces attached to easy problems — which
teaches padding, not thinking.

---

## 1. Difficulty bands (D1–D4)

Difficulty is **not** hand-labelled. It is assigned by measured pass-rate under a
fixed reference model, so the bands are reproducible and a reviewer can re-derive
any item's label.

**Labelling procedure.** Reference model = Qwen2.5-7B-Instruct, frozen for the
whole of V5, temperature 0.8, 8 samples, verified against ground truth
(exact-match for math, unit tests for code, MCQ key for Indic knowledge).

| Band | Reference pass@1 | Character | Share of the reasoning-bearing budget |
|---|---|---|---:|
| **D1** Foundational | ≥ 0.90 | Single fact or single operation | 20% |
| **D2** Intermediate | 0.50 – 0.90 | 2–4 chained steps | 35% |
| **D3** Advanced | 0.10 – 0.50 | Needs a non-obvious step | 33% |
| **D4** Frontier | < 0.10, but *verified solvable* | Long-horizon, multi-constraint | 12% |

Items with pass-rate 0 that are **not** verified solvable are discarded, not
banded — an unsolvable item contributes an unlearnable target and is
indistinguishable from a mislabelled one.

The shape is deliberately D2/D3-heavy. D1 is retained (20%) because dropping easy
items entirely degrades calibration and makes the model over-think trivia; D4 is
capped at 12% because at 1.5B params the model cannot fit frontier reasoning and
over-weighting it mostly teaches confident failure.

### Concrete example at each level

**D1 — Foundational** *(math; pass@1 = 1.00)*
> A shop sells pens at ₹12 each. What is the cost of 7 pens?
> → 84

**D2 — Intermediate** *(math, GSM8K-style; pass@1 = 0.75)*
> A train leaves Hyderabad at 06:40 and reaches Vijayawada at 10:15. It halts
> twice for 12 minutes each. If the distance is 350 km, what is the train's
> average *moving* speed in km/h?
> → Total elapsed 3 h 35 min = 215 min; halts 24 min; moving time 191 min =
> 3.1833 h; 350 / 3.1833 ≈ **109.9 km/h**

**D3 — Advanced** *(code; pass@1 = 0.25)*
> Given a list of `N` intervals `[start, end)` and `Q` queries each asking for
> the maximum number of intervals overlapping at any point inside `[l, r)`,
> answer all queries in `O((N + Q) log N)`. A sweep that recomputes per query is
> too slow.
> → Requires the non-obvious step: difference array + merge-sort-tree / offline
> sweep with a segment tree over max-prefix-sum, not a per-query sweep.

**D4 — Frontier** *(agentic/SWE; pass@1 = 0.04, verified solvable — a real
patched issue with passing tests)*
> Repository test `test_tz_localize_roundtrip` fails only under `TZ=Asia/Kolkata`
> after a dependency bump. Locate the regression across the 3 files involved,
> produce a patch that keeps the other 214 timezone tests green, and explain why
> the previous behaviour was silently wrong.
> → Long-horizon: reproduce, bisect, read dependency changelog, patch, re-run
> full suite. Solvable (the upstream fix exists) but under 10% one-shot.

**Indic difficulty is banded on the same scale**, using MILU's own provenance as
a prior and then the same pass-rate measurement:

> **D2 (Telugu, MILU-style, pass@1 = 0.68)**
> భారతదేశ రాజ్యాంగంలో "ఆదేశిక సూత్రాలు" ఏ భాగంలో ఉన్నాయి?
> *(In which Part of the Indian Constitution are the "Directive Principles"?)*
> → Part IV (భాగం IV)

---

## 2. Reasoning-length bands (R0–R4) and the effort dial

Bands are on **target response reasoning tokens**, measured with the S#2
tokenizer so the counts match the budget arithmetic elsewhere in this plan.

The deployed model exposes a reasoning-effort control — **low / medium / high /
ultra**. That control does not create reasoning at inference time; it selects
among behaviours the model was trained to produce. The bands therefore map
one-to-one onto the dial, and the reserve must be a *distribution over trace
lengths* rather than a pile of long traces.

| Band | Effort setting | Reasoning tokens | Use | Share of reasoning reserve |
|---|---|---|---|---:|
| **R0** | *(none)* | 0 | Direct answer, no trace | 30% |
| **R1** | **low** | 1 – 128 | Short justification | 25% |
| **R2** | **medium** | 129 – 512 | Worked solution | 25% |
| **R3** | **high** | 513 – 2048 | Extended derivation, self-check | 15% |
| **R4** | **ultra** | 2049 – 8192 | Long-horizon w/ backtracking | 5% |

R0 is the single largest band on purpose. A 1.5B model that emits a trace for
every input is unusable, and answering directly when the answer is known is a
*trained* behaviour, not a default.

**Where this data is actually spent.** Only ~4.15% of the pretraining budget goes
to reasoning traces, and that share buys *structure* — familiarity with the shape
of a worked solution. The reasoning capability itself is taught later: SFT on
worked traces, then **RL with verifiable rewards**, where a checker scores the
final answer and no token-level target is needed (Sessions 17–18). The bulk of
the reasoning corpus assembled now is **reserved raw material for that stage**.

**Domain spread is mandatory.** Traces must span mathematics, coding and general
problem solving. A reserve drawn only from mathematics would tie the effort dial
to one domain, and the model would fail to lengthen its reasoning on a coding
problem no matter what the caller requested.

### Concrete example at each level

**R0 — 0 tokens**
> Q: What is the capital of Telangana? → `Hyderabad`

**R1 — ~40 tokens**
> Q: Is 91 prime?
> → *91 = 7 × 13, so it has a divisor other than 1 and itself.* → `No`

**R2 — ~300 tokens**
> The D2 train problem above: convert times, subtract halts, divide, state units,
> sanity-check the magnitude against a plausible express-train speed.

**R3 — ~1,400 tokens**
> The D3 interval problem: restate constraints, reject the naive O(NQ) sweep with
> a complexity argument, derive the difference-array formulation, construct the
> segment tree over max-prefix-sums, handle the half-open boundary, hand-trace a
> 4-interval example, then state the final complexity.

**R4 — ~5,000 tokens**
> The D4 timezone regression: reproduce → hypothesise (DST table change) →
> **falsify that hypothesis** on evidence → re-hypothesise (offset rounding at
> `tz_localize`) → read the diff → patch → run the 214-test suite → find 2 new
> failures → refine → re-run → summarise. The band exists to teach *backtracking*
> — a trace that never abandons a hypothesis should not be in R4.

---

## 3. The coupling rule

Length must be **earned** by difficulty. Bands are not sampled independently.

| | R0 | R1 | R2 | R3 | R4 |
|---|:-:|:-:|:-:|:-:|:-:|
| **D1** | ✅ | ✅ | ⚠️ cap 5% | ❌ | ❌ |
| **D2** | ⚠️ cap 20% | ✅ | ✅ | ⚠️ cap 10% | ❌ |
| **D3** | ❌ | ⚠️ cap 10% | ✅ | ✅ | ⚠️ cap 15% |
| **D4** | ❌ | ❌ | ⚠️ cap 15% | ✅ | ✅ |

- ❌ **excluded**: a 3,000-token derivation of `12 × 7` is anti-data. So is a
  bare answer to a frontier problem — it teaches guessing.
- ⚠️ **capped**: allowed at the stated maximum of that difficulty band's tokens,
  because some genuine short proofs of hard problems exist and should not be
  filtered out.

**Enforcement.** The coupling matrix is checked at shard-build time, not at
training time. Any shard violating a cap fails the build. This makes the rule
auditable and keeps the constraint out of the hot loop.

---

## 4. A third axis: where the loss is applied

Difficulty and length describe the *content*. A third property describes the
*training shape*: which tokens receive gradient. This is not a band — it is a
per-lane format rule — but it belongs here because it changes what a token in a
band is worth.

For agentic trajectories the rule is absolute:

| Trajectory segment | Loss? |
|---|---|
| User request | ❌ context |
| Model plan / thinking | ✅ trained |
| Tool call name + JSON args | ✅ trained |
| **Tool observation / result** | ❌ **context — never trained** |
| Final answer | ✅ trained |

Training on tool observations teaches the model to **invent tool results instead
of calling the tool**. The consequence for band accounting is that a D4/R4
agentic trajectory of 8,000 tokens may contribute only ~2,800 gradient-bearing
tokens; the rest is context the model reads but is not scored on. Band shares
below are quoted over **gradient-bearing tokens**, not raw tokens.

## 5. How the bands shift across the curriculum

Bands are not fixed across the run. Early stages run flatter and easier; the
anneal runs harder and longer.

| Stage | D1 | D2 | D3 | D4 | | R0 | R1 | R2 | R3 | R4 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **S0–S1** (15.0B) | 35% | 40% | 20% | 5% | | 45% | 30% | 18% | 6% | 1% |
| **S2–S3** (10.5B) | 25% | 38% | 28% | 9% | | 36% | 28% | 22% | 11% | 3% |
| **S4 anneal** (4.5B) | 20% | 35% | 33% | 12% | | 30% | 25% | 25% | 15% | 5% |

Rationale: difficulty and trace length are only useful once the model has enough
representation quality to follow them. Front-loading D4/R4 into a model that
cannot yet do D2 spends the scarcest data in the plan on a model that cannot
learn from it. The anneal is where capacity is highest and the LR is lowest,
which is where the highest-value, lowest-volume data belongs.

**This ordering is itself a hypothesis** and is tested by proxy arm `P5` in
[proxy_spec.md](../proxy/proxy_spec.md) — a uniform-difficulty control against
this staged schedule at equal total D3+D4 tokens.
