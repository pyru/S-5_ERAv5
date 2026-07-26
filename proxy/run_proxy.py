#!/usr/bin/env python3
"""
S0-scale mixture proxy.

This is a deliberately sub-scale execution of the proxy protocol in
proxy/proxy_spec.md. It does NOT replace the 1B/3B runs; it tests the two
mixture mechanisms that are observable at small scale and that carry the two
riskiest numbers in the V5 plan:

  EXP-A  Maithili repetition ceiling.
         Total token budget fixed. Vary how many epochs of the (tiny) Maithili
         pool we buy, backfilling the remainder with hi/te/en. Measure held-out
         Maithili loss AND held-out non-Maithili loss.
         The plan claims 4 epochs is the defensible cap. This measures it.

  EXP-B  Indic share exchange rate.
         Total token budget fixed. Vary the Indic share. Measure held-out
         English loss vs held-out Indic loss to get the exchange rate the plan
         asserts when it spends 22% of budget on Indic.

Held-out sets are split off at the DOCUMENT level before any repetition, so
repeated training documents can never leak into eval.

Tokenizer: the S#2 10k-vocab multilingual BPE, reused unchanged so token counts
here are directly comparable to the S#2 fertility report.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import time

from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from tokenizers import Tokenizer

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
S2 = REPO.parent / "S#2_ERAv5"
LANGS = ["en", "hi", "te", "mai"]


# ----------------------------------------------------------------- data ------
def load_docs(lang: str) -> list[str]:
    """S#2 snapshot + anything this session's cleaning pipeline produced."""
    docs: list[str] = []
    s2 = S2 / "corpus" / f"{lang}.faithful.txt"
    if s2.exists():
        docs += [c for c in s2.read_text(encoding="utf-8").split("\n\n") if c.strip()]
    new = REPO / "clean" / "data" / f"{lang}.clean.txt"
    if new.exists():
        docs += [c for c in new.read_text(encoding="utf-8").split("\n\n") if c.strip()]
    return [d.strip() for d in docs if len(d.strip()) > 40]


def build_pools(tok: Tokenizer, holdout_frac: float, seed: int = 1234,
                mai_pool: int | None = None):
    """Document-level train/eval split, done ONCE and shared by every arm.

    mai_pool pins the Maithili TRAIN pool to a fixed token count so the epoch
    axis in EXP-A is real. Held-out documents are removed before pinning, so
    eval documents are never in the pool at any epoch count.
    """
    rng = random.Random(seed)
    pools = {}
    for lang in LANGS:
        docs = load_docs(lang)
        rng.shuffle(docs)
        n_eval = max(1, int(len(docs) * holdout_frac))
        ev, tr = docs[:n_eval], docs[n_eval:]
        enc = lambda ds: [np.array(tok.encode(d).ids, dtype=np.uint16) for d in ds]
        tr_ids, ev_ids = enc(tr), enc(ev)
        if lang == "mai" and mai_pool:
            kept, tot = [], 0
            for a in tr_ids:
                if tot >= mai_pool:
                    break
                kept.append(a); tot += len(a)
            tr_ids = kept
        pools[lang] = {
            "train": tr_ids,
            "eval": np.concatenate(ev_ids) if ev_ids else np.zeros(0, np.uint16),
            "train_tokens": int(sum(len(a) for a in tr_ids)),
            "train_docs": len(tr_ids),
            "eval_docs": len(ev),
        }
    return pools


def make_stream(pools, alloc: dict[str, int], seed: int) -> tuple[np.ndarray, dict]:
    """Concatenate documents per language until each language's quota is met,
    repeating the pool as needed. Returns the stream and realised epoch counts."""
    rng = random.Random(seed)
    parts, epochs = [], {}
    for lang, quota in alloc.items():
        pool = pools[lang]["train"]
        avail = pools[lang]["train_tokens"]
        if quota <= 0 or avail == 0:
            epochs[lang] = 0.0
            continue
        got, buf = 0, []
        while got < quota:
            order = list(range(len(pool)))
            rng.shuffle(order)
            for i in order:
                buf.append(pool[i])
                got += len(pool[i])
                if got >= quota:
                    break
        parts.append(np.concatenate(buf)[:quota])
        epochs[lang] = round(quota / avail, 3)
    stream = np.concatenate(parts) if parts else np.zeros(0, np.uint16)
    # shuffle at block granularity so languages interleave rather than sit in slabs
    blk = 512
    nb = len(stream) // blk
    idx = list(range(nb))
    rng.shuffle(idx)
    stream = np.concatenate([stream[i * blk:(i + 1) * blk] for i in idx]) if nb else stream
    return stream, epochs


# ---------------------------------------------------------------- model ------
class Block(nn.Module):
    def __init__(self, d, h):
        super().__init__()
        self.ln1, self.ln2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.attn = nn.MultiheadAttention(d, h, batch_first=True)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))

    def forward(self, x, mask):
        h = self.ln1(x)
        a, _ = self.attn(h, h, h, attn_mask=mask, need_weights=False)
        x = x + a
        return x + self.mlp(self.ln2(x))


class TinyLM(nn.Module):
    def __init__(self, vocab, d=96, n_layer=3, n_head=3, ctx=128):
        super().__init__()
        self.ctx = ctx
        self.tok = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(ctx, d)
        self.blocks = nn.ModuleList([Block(d, n_head) for _ in range(n_layer)])
        self.ln_f = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab, bias=False)
        self.head.weight = self.tok.weight            # tied
        self.register_buffer(
            "mask", torch.triu(torch.full((ctx, ctx), float("-inf")), diagonal=1))

    def forward(self, idx):
        T = idx.shape[1]
        x = self.tok(idx) + self.pos(torch.arange(T, device=idx.device))
        m = self.mask[:T, :T]
        for b in self.blocks:
            x = b(x, m)
        return self.head(self.ln_f(x))


def batches(stream: np.ndarray, ctx: int, bs: int, steps: int, seed: int):
    rng = np.random.default_rng(seed)
    hi = len(stream) - ctx - 1
    for _ in range(steps):
        ix = rng.integers(0, hi, size=bs)
        x = np.stack([stream[i:i + ctx] for i in ix]).astype(np.int64)
        y = np.stack([stream[i + 1:i + 1 + ctx] for i in ix]).astype(np.int64)
        yield torch.from_numpy(x), torch.from_numpy(y)


@torch.no_grad()
def eval_lang(model, ids: np.ndarray, ctx: int, bs: int, max_win: int = 96) -> float:
    """Mean held-out cross-entropy in nats/token over non-overlapping windows."""
    model.eval()
    n = (len(ids) - 1) // ctx
    if n == 0:
        return float("nan")
    n = min(n, max_win)
    xs = np.stack([ids[i * ctx:(i + 1) * ctx] for i in range(n)]).astype(np.int64)
    ys = np.stack([ids[i * ctx + 1:(i + 1) * ctx + 1] for i in range(n)]).astype(np.int64)
    tot, cnt = 0.0, 0
    for i in range(0, n, bs):
        x = torch.from_numpy(xs[i:i + bs]); y = torch.from_numpy(ys[i:i + bs])
        logits = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1),
                               reduction="sum")
        tot += loss.item(); cnt += y.numel()
    model.train()
    return tot / cnt


def train_arm(pools, alloc, cfg, seed):
    torch.manual_seed(seed); np.random.seed(seed)
    stream, epochs = make_stream(pools, alloc, seed)
    if len(stream) < cfg["ctx"] * 4:
        return None
    model = TinyLM(cfg["vocab"], cfg["d"], cfg["n_layer"], cfg["n_head"], cfg["ctx"])
    nparam = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=0.01,
                            betas=(0.9, 0.95))
    steps = cfg["steps"]
    sched = torch.optim.lr_scheduler.OneCycleLR(
        opt, max_lr=cfg["lr"], total_steps=steps, pct_start=0.1)
    t0 = time.time()
    for x, y in batches(stream, cfg["ctx"], cfg["bs"], steps, seed):
        logits = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
    res = {
        "alloc": alloc, "epochs": epochs, "seed": seed,
        "stream_tokens": int(len(stream)), "params": nparam,
        "wall_s": round(time.time() - t0, 1),
        "eval_nats": {l: eval_lang(model, pools[l]["eval"], cfg["ctx"], cfg["bs"])
                      for l in LANGS},
    }
    res["eval_bits"] = {l: (v / math.log(2) if v == v else v)
                        for l, v in res["eval_nats"].items()}
    return res


# ----------------------------------------------------------------- arms ------
def exp_a_arms(pools, budget: int):
    """Maithili epochs 1,2,4,8,16 at fixed total budget; backfill hi/te/en.

    The Maithili pool is pinned to a fixed subsample (see --mai-pool) so that
    16 epochs still fits inside the budget. Without pinning, high-epoch arms get
    silently clipped by the budget and collapse onto the 4-epoch arm, which
    would fabricate a flat curve and 'confirm' the plan for the wrong reason.
    """
    mai_pool = pools["mai"]["train_tokens"]
    arms = []
    for ep in [1, 2, 4, 8, 16]:
        mai = int(mai_pool * ep)
        if mai > budget * 0.75:
            raise SystemExit(
                f"EXP-A would clip: {ep} epochs of a {mai_pool:,}-token Maithili "
                f"pool = {mai:,} tokens > 75% of the {budget:,} budget. "
                f"Lower --mai-pool or raise --budget.")
        rest = budget - mai
        arms.append(("mai_ep%d" % ep, {
            "mai": mai,
            "hi": int(rest * 0.45), "te": int(rest * 0.30), "en": int(rest * 0.25),
        }))
    return arms


def _job(payload):
    """Worker entry point: one (arm, seed) run in its own process."""
    (exp, name, alloc, seed), pools, cfg = payload
    torch.set_num_threads(cfg.get("threads", 2))
    r = train_arm(pools, alloc, cfg, seed=seed)
    if r is not None:
        r["exp"], r["arm"] = exp, name
    return r


def exp_b_arms(pools, budget: int):
    """Indic share 10/22/35/50% at fixed total budget."""
    arms = []
    for share in [0.10, 0.22, 0.35, 0.50]:
        ind = int(budget * share)
        arms.append(("indic_%02d" % int(share * 100), {
            "en": budget - ind,
            "hi": int(ind * 0.56), "te": int(ind * 0.43), "mai": int(ind * 0.01),
        }))
    return arms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["A", "B", "both"], default="both")
    ap.add_argument("--budget", type=int, default=600_000)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--mai-pool", type=int, default=30_000)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    torch.set_num_threads(args.threads)

    tok = Tokenizer.from_file(str(S2 / "tokenizer.json"))
    cfg = {"vocab": tok.get_vocab_size(), "d": 96, "n_layer": 3, "n_head": 3,
           "ctx": 128, "bs": 32, "lr": 3e-3, "steps": args.steps,
           "threads": args.threads}

    pools = build_pools(tok, holdout_frac=0.12, mai_pool=args.mai_pool)
    print("POOLS (train tokens / docs, held-out docs):")
    for l in LANGS:
        print(f"  {l:<4} {pools[l]['train_tokens']:>9,} tok  "
              f"{pools[l]['train_docs']:>5} docs  eval {pools[l]['eval_docs']:>4} docs")

    plan = []
    if args.exp in ("A", "both"):
        plan += [("A", n, a) for n, a in exp_a_arms(pools, args.budget)]
    if args.exp in ("B", "both"):
        plan += [("B", n, a) for n, a in exp_b_arms(pools, args.budget)]

    jobs = [(exp, name, alloc, 1000 + s)
            for exp, name, alloc in plan for s in range(args.seeds)]
    print(f"\n{len(jobs)} runs ({len(plan)} arms x {args.seeds} seeds), "
          f"{args.workers} workers x {args.threads} threads\n", flush=True)

    def report(r):
        eb = r["eval_bits"]
        print(f"[{r['exp']}] {r['arm']:<10} seed{r['seed']-1000}  "
              f"mai {eb['mai']:.3f}  te {eb['te']:.3f}  hi {eb['hi']:.3f}  "
              f"en {eb['en']:.3f}   ({r['wall_s']}s)", flush=True)

    results = []
    if args.workers <= 1:
        # Sequential path. Windows `spawn` re-imports torch per worker and the
        # pool contends for the same cores, so on this box one process with all
        # threads beats N processes with a slice each.
        for j in jobs:
            r = _job((j, pools, cfg))
            if r is not None:
                results.append(r); report(r)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(_job, (j, pools, cfg)): j for j in jobs}
            for f in as_completed(futs):
                r = f.result()
                if r is not None:
                    results.append(r); report(r)
    results.sort(key=lambda r: (r["exp"], r["arm"], r["seed"]))

    out = pathlib.Path(args.out) if args.out else ROOT / "results" / "proxy_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(
        {"cfg": cfg, "budget": args.budget,
         "pools": {l: {k: v for k, v in pools[l].items()
                       if k not in ("train", "eval")} for l in LANGS},
         "results": results}, indent=2), encoding="utf-8")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
