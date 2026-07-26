# Supply inventory — what actually exists

Every share in the V5 mixture is sized against a published token count. This file
is the evidence layer: if a reviewer pushes on a number in `README.md`, the
answer is here.

**Rule used throughout:** a lane may only claim a share it can fill from real
supply at ≤ 4 epochs of repetition. Muennighoff et al., *Scaling Data-Constrained
Language Models* (NeurIPS 2023) find repeated data is ~as good as fresh data up
to ~4 epochs, decays sharply after, and adds ~nothing by ~16. Any lane that
cannot meet its share within that budget is declared **repeat-bound** or
**synthesis-bound** in the plan rather than quietly padded.

---

## 1. Indic supply — the binding constraint

Source: **Sangraha** / IndicLLMSuite (AI4Bharat, ACL 2024), the largest cleaned
Indic pretraining corpus: **251B tokens over 22 languages**, split
**verified 64B / unverified 24B / synthetic 162B**.

What the three Sangraha tiers actually are:

| Sangraha tier | Provenance |
|---|---|
| Verified | Scraped from human-verified sites, OCR from Indic PDFs, transcribed video/podcast/course audio |
| Unverified | Existing multilingual web corpora, filtered by n-gram perplexity models trained *on* Sangraha Verified |
| Synthetic | English WikiMedia machine-translated into 14 Indic languages (~90B), plus romanised/transliterated Latin-script versions (~72B) |

### The four-tier mapping this plan uses

The assignment asks for four tiers. Sangraha ships three, and its "synthetic" is
really two different things. The honest mapping:

| Plan tier | Sangraha source | Available | Note |
|---|---|---|---|
| **Verified** | Verified | 64B | Highest quality, human-provenance |
| **Unverified** | Unverified | 24B | Perplexity-filtered web |
| **Translated** | Synthetic (MT portion) | ~90B | En→Indic MT of WikiMedia. Carries translationese. |
| **Synthetic** | — | **~0B** | Model-generated Indic content does not exist in the public inventory |

> **This is the single most important supply fact in the plan.** The tier the
> assignment calls *synthetic* — model-generated Indic text, the Cosmopedia
> analogue — has **no public supply at all**. Sangraha's "synthetic" label means
> *machine-translated and transliterated*, not *model-generated*. Any plan that
> assigns a synthetic-tier share is committing to **generating** those tokens
> and must budget the generation cost. This plan does; see
> [README §9](../README.md#9-where-the-numbers-cannot-be-met-from-real-data).
>
> The romanised ~72B is deliberately **excluded** from this plan's Indic lane.
> It is Latin-script transliteration, which trains a different surface form than
> the Devanagari/Telugu-script benchmarks (MILU, IndicGenBench) score on. It is
> real data, but it does not buy the benchmark this lane exists to win.

### Per-language supply for V5's three Indic languages

V5 inherits the language set from the S#2 tokenizer (Hindi, Telugu, Maithili,
plus English). Sangraha's per-language table, in **millions of tokens**:

| Language | Verified | Unverified | Translated+Romanised | **Total** |
|---|---:|---:|---:|---:|
| Hindi (hin) | 12,617.3 | 12,348.3 | 9,578.7 | **34,544.3** |
| Telugu (tel) | 3,706.8 | 647.4 | 11,924.5 | **16,278.7** |
| **Maithili (mai)** | **14.6** | **0** | **0** | **14.6** |

> **Precision note on the third column.** Sangraha's per-language synthetic
> splits are keyed by language–script pair (`hin_Deva`, `hin_Latn`, …), so these
> figures bundle native-script translation *and* Latin romanisation. Since this
> plan excludes romanised text (it trains a surface form MILU does not score),
> the usable native-script translated supply is roughly **half** of the numbers
> shown — call it ~4.8B for Hindi and ~6.0B for Telugu. Both still exceed this
> plan's translated allocations (0.70B hi, 0.84B te) by ~7×, so the conclusion
> is unchanged; but the honest available figure is the halved one.

Three findings that drive the mixture:

1. **Maithili has 14.6M tokens in existence.** No unverified tier, no translated
   tier. Maithili was excluded from Sangraha's MT expansion for being too
   low-resource. This is not "Maithili is scarce" — this is the entire world
   supply of cleaned Maithili in the largest Indic corpus ever built. At the
   4-epoch ceiling that is **58.4M trainable tokens**, i.e. **0.19% of a 30B
   budget**. Any plan giving Maithili 1–2% is claiming 20–40 epochs and is
   exactly the wishful accounting this session exists to prevent.
2. **Telugu is verified-poor and translation-rich.** Telugu has 3.7B verified but
   only 0.65B unverified, and 11.9B translated — 73% of all Telugu supply is MT
   output. A Telugu lane sized naively from *total* supply is mostly buying
   translationese.
3. **Hindi is genuinely abundant** across all three real tiers (34.5B) and is the
   only Indic language here that can absorb a large share without strain.

### Benchmark coverage — and where it runs out

| Benchmark | Coverage | Hindi | Telugu | Maithili |
|---|---|:-:|:-:|:-:|
| **MILU** (AI4Bharat, NAACL 2025) — ~80k MCQs, 11 Indic langs, 8 domains, 41 subjects, from Indian competitive exams | 11 langs | ✅ | ✅ | ❌ |
| **IndicGenBench** (Google, ACL 2024) — generation, manually annotated | 29 langs | ✅ | ✅ | ⚠️ partial |

**Maithili has no MILU coverage.** Tokens spent on Maithili therefore cannot be
justified by benchmark movement — they buy script coverage, tokenizer fairness,
and the cohort's stated multilingual remit. The plan says this openly rather than
pretending a Maithili share pays off on a leaderboard.

> **A fertility claim that was here has been withdrawn.** An earlier version of
> this file argued from S#2's in-domain fertility numbers that Maithili was the
> most token-expensive of the four languages (0.7428 vs Hindi 0.5868) and that
> its lane was therefore underpriced. Re-measuring on held-out text
> ([README §15.1](../README.md#151-the-result-that-changed-the-plan-tokenizer-fertility-collapses-out-of-domain))
> showed the ordering inverts: **Telugu is the most expensive (2.8002 tok/unit),
> not Maithili (2.3611)**, and all three are 3.2–4.1× worse than the in-domain
> figures implied. The argument was wrong and is removed rather than quietly
> edited.

---

## 2. General web

| Dataset | Tokens | Note |
|---|---:|---|
| Nemotron-CC | 6.3T | 4.4T globally-deduped real + 1.9T synthetic; 1.1T HQ subset |
| DCLM-baseline | 4.0T | |
| FineWeb-Edu | 1.3T | Aggressive edu classifier filter |

Need: 6.83B. Supply exceeds need by **>580×**. Not repeat-bound. Zero repetition.
Nemotron-CC is preferred as the base because its global fuzzy dedup leaves ~4×
more *unique* real tokens than DCLM/FineWeb-Edu, which are ~80% fuzzy duplicates
— at a 30B budget we are sampling so sparsely that uniqueness per sampled token
is what matters.

## 3. Code

| Dataset | Tokens |
|---|---:|
| The Stack v2 (StarCoder2 train set) | ~600–900B |

Need: 6.30B. Headroom **>95×**. Not repeat-bound. This is the cheapest large
share in the plan, which is convenient given the target is a Codex-style model:
the lane the model is named after is also the one with the least supply risk.

## 4. Math & science

| Dataset | Tokens |
|---|---:|
| FineMath-3+ | 34B |
| FineMath-3+ ∪ InfiMM-WebMath-3+ | 54B |
| Proof-Pile-2 (total) | 55B |
| ├ OpenWebMath | 14.7B |
| └ AlgebraicStack | 11B (incl. ~1.5B formal Lean/Isabelle) |
| OpenThoughts3-1.2M | 1.2M traces (850k math / 250k code / 100k science), QwQ-32B-annotated |

Need: 4.38B. Usable unique supply ~90B after cross-dataset overlap. Headroom
**~20×**. Not repeat-bound.

## 5. Agentic — built, not collected

| Source | Size |
|---|---:|
| Agent Data Protocol (unified) | >1.3M instances across AgentInstruct, CodeActInstruct, SWE-Gym, Mind2Web |
| Lambda Hermes agent reasoning traces | 450M tokens |
| Nebius SWE-rebench trajectories | 67,074 trajectories, 1,823 Python repos |
| SWE-Gym Raw | 64,689 instances, 358 repos |
| Hermes Function Calling v1 / Glaive FC v2 | 1,893 / 5,000 samples |

Realistic unique total: **~3–5B tokens**. Need: **2.70B**.

**This lane is built, not collected — and the plan says so in the allocation
itself.** Taking 2.70B from ~3–5B of real supply would be ~0.7 epochs of
*literally every open agent trajectory that exists*, with nothing left in
reserve for the anneal. That is precisely the "large share to a lane with almost
no real data behind it" failure mode. So the lane is split explicitly:

| | Tokens | Share of lane | Epochs of real supply |
|---|---:|---:|---:|
| **Collected** | 1.20B | 44% | ~0.3 |
| **Synthesized** | 1.50B | 56% | n/a — generated |

The synthesized half is produced by seeding a sandboxed harness from real
repositories and real tool schemas, and **keeping only trajectories whose final
state passes a verifier** (tests green, or the task checker returns success).
Unverified generated trajectories are worse than none: they teach confident
wrong tool use, and nothing downstream would catch it.

Arms **P6** (agentic 9%→4%) and **P7** (synthesized→0) are pre-registered to
kill this commitment early if the generation is not buying BFCL-v3.

### Also note the sequence-length cost

Agentic trajectories are long, and only ~35% of their tokens receive gradient
under the loss-masking rule (README §6b). The lane's 2.70B tokens therefore
deliver roughly **0.95B gradient-bearing tokens** — a fact that should be in
view whenever this 9% share is compared against code's 21%.

## 6. Long-context — re-cut, not new supply

Long-context is **not a separate data source**. It is the same lanes re-cut at
longer sequence length: downsample docs <4K tokens, upsample docs >8K.

Evidence it is cheap: *Data Engineering for Scaling Language Models to 128K
Context* (2024) reaches 128K with continual pretraining on **1–5B tokens** of
length-upsampled, domain-balanced data. ProLong uses 20B at 64K then 20B at 512K,
but starts from an 8B instruct model — far above V5's scale.

The same paper's warning is load-bearing for this plan: **naively upsampling long
documents from books alone gives suboptimal performance; a balanced domain
mixture matters.** So V5's long-context lane draws proportionally from code,
Indic, math and reference — not just books.

Need: 1.44B, inside the 1–5B evidence band. Not repeat-bound, because it consumes
no unique supply of its own.

---

## 7. Two currencies: samples and tokens

Sample counts and token counts measure different things, and a lane sized from
the wrong one misjudges its real training weight — sometimes by two orders of
magnitude. The agentic lane is where this bites hardest:

| Source | Samples | ~Tokens | Tokens/sample | What the mismatch means |
|---|---:|---:|---:|---|
| Hermes FC v1 + Glaive FC v2 | 6,893 | ~0.01B | ~1.4k | Looks like a dataset, is a rounding error |
| SWE-Gym Raw | 64,689 | (in ADP) | — | Few samples, heavy each |
| Nebius SWE-rebench | 67,074 | ~1.0B | ~15k | 10× the tokens of ADP per sample |
| Agent Data Protocol | >1,300,000 | ~2.0B | ~1.5k | 20× the samples of Nebius, only 2× the tokens |
| Lambda Hermes traces | — | 0.45B | — | Published in tokens only |

Ranked by **samples**, ADP dominates the lane 20:1 over Nebius. Ranked by
**tokens**, they are within 2× of each other. A mixture built on the sample
ranking would badly over-weight short function-calling data and under-weight the
long multi-step trajectories that SWE-bench and τ-bench actually test.

Token count is what determines training time and therefore what belongs in the
mixture. Sample count is what determines *diversity* — how many distinct tasks
the model sees. Both are reported here; the mixture is sized on tokens.

## 8. Lane-by-lane verdict

Sized against the mixture in [../README.md §4](../README.md#4-the-mixture).

| Lane | Need | Real supply | Headroom | Verdict |
|---|---:|---:|---:|---|
| General web | 6.83B | >4T | >580× | Abundant — never the constraint |
| Code | 6.30B | ~600–900B | >95× | Abundant, zero repetition |
| Math & science | 4.38B | ~90B | ~20× | Comfortable |
| Reference | 0.99B | ~10B+ | ~10× | Adequate; least-audited number |
| Indic — Hindi | 3.26B | 34.5B | 10.6× | Comfortable |
| Indic — Telugu | 2.50B | 16.3B | 6.5× | Adequate, but verified-poor |
| ├ Telugu unverified | 0.31B | **0.65B** | **2.1×** | **Tightest real tier in the plan** |
| Indic — Maithili | 0.058B | **0.0146B** | **0.25×** | **Repeat-bound — 4.0 epochs, at the ceiling** |
| Indic — synthetic tier | 0.47B | **~0B** | **0×** | **Synthesis-bound — must be generated** |
| Agentic — collected | 1.20B | ~3–5B | ~3× | Comfortable at 0.3 epochs |
| **Agentic — synthesized** | **1.50B** | **~0B** | **0×** | **Must be built, verifier-filtered** |
| Reasoning traces | 1.25B | ~10B+ | ~8× | Adequate; mostly reserved for later stages |
| Long-context | 1.44B | re-cut | n/a | Consumes no unique supply |

**Three allocations cannot be filled from real supply**: Maithili (repeat),
the Indic synthetic tier (generate), and 56% of the agentic lane (generate). All
three are stated in the mixture table itself, not only here.

The agentic case is the one the session warns about most directly — a lane with
almost no natural data receiving a substantial share. The defence is not that
the supply exists; it is that **the lane is explicitly budgeted as built rather
than collected**, with a generation cost and a verifier gate attached, and with
proxy arms P6/P7 pre-registered to kill it if the synthesis is not buying BFCL.

---

## Sources

- [Sangraha / IndicLLMSuite (arXiv 2403.06350)](https://arxiv.org/abs/2403.06350) · [HF dataset card](https://huggingface.co/datasets/ai4bharat/sangraha)
- [MILU: A Multi-task Indic Language Understanding Benchmark (NAACL 2025)](https://aclanthology.org/2025.naacl-long.507/)
- [IndicGenBench (arXiv 2404.16816)](https://arxiv.org/html/2404.16816v1)
- [Nemotron-CC (arXiv 2412.02595)](https://arxiv.org/abs/2412.02595)
- [DCLM-baseline](https://www.emergentmind.com/topics/dclm-baseline-dataset) · [FineWeb-Edu](https://www.emergentmind.com/topics/fineweb-edu-dataset)
- [FineMath](https://huggingface.co/datasets/HuggingFaceTB/finemath) · [Proof-Pile-2](https://huggingface.co/datasets/EleutherAI/proof-pile-2) · [Llemma (arXiv 2310.10631)](https://arxiv.org/pdf/2310.10631)
- [OpenThoughts3](https://www.openthoughts.ai/blog/ot3) · [Data Recipes for Reasoning Models (arXiv 2506.04178)](https://arxiv.org/html/2506.04178v1)
- [Agent Data Protocol (arXiv 2510.24702)](https://arxiv.org/html/2510.24702v1) · [SWE-Gym (arXiv 2412.21139)](https://arxiv.org/pdf/2412.21139) · [Lambda 450M tool-calling tokens](https://lambda.ai/blog/creating-highly-efficient-agents-450m-tool-calling-tokens-distilled-for-post-training-from-top-open-source-models)
- [Data Engineering for Scaling LMs to 128K Context (arXiv 2402.10171)](https://huggingface.co/papers/2402.10171) · [ProLong (arXiv 2410.02660)](https://arxiv.org/pdf/2410.02660)
- [Scaling Data-Constrained Language Models (arXiv 2305.16264)](https://arxiv.org/abs/2305.16264)
