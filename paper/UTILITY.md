# Utility: do the learned libraries shorten held-out proofs?

Run 2026-11-28. Every number here comes from `results/utility_runs/*.json` (one file per training run), aggregated by
`experiments/aggregate_utility.py` into `results/utility.json` and `results/utility_tables.txt`. Run log:
`results/utility_runs.log`.

## Short answer

On 1000 held-out set.mm theorems, Stitch's 60-item library shortens proofs more than tree RePair's 60 rules in
12 of 12 runs, and more than set.mm's own 30 hidden lemmas in 12 of 12 runs. The effect over the whole held-out
set is small: total proof length drops 2.7% (Stitch), 1.4% (RePair), 0.6% (closed subtrees), 1.9% (set.mm's
lemmas). The median theorem is untouched by every library, because about 90% of held-out theorems contain none
of the patterns.

On the held-out theorems that actually use a hidden lemma, set.mm's lemmas are the best library (14.5% total
reduction) and Stitch comes close (13.5%), ahead of RePair (9.8%). Stitch's lead over set.mm on the full set
comes from about 50 held-out theorems per run that use no hidden lemma at all, which Stitch still shortens.

## Split, and why

Training = the first 2000 `$p` theorems (exactly the corpus of the recall runs). Held-out = the next 1000 `$p`
theorems in database order (`$p` theorems 2001-3000, `cbvalivw` through `nelelne`; all 1000 decode).

Reasons for a temporal split rather than a slice of the prefix:
- The libraries evaluated are exactly the ones whose recall is reported (same Stitch run, same hidden set, same
  corpus). A held-out slice of the prefix would need new Stitch and RePair runs on a smaller corpus, so the
  utility number would be about different libraries.
- No leakage is possible: none of the 1000 theorems was in any training corpus.
- It is how a library gets used: learn from what exists, apply to what comes next. set.mm's order is roughly
  the order of development, so theorems 2001-3000 move from predicate calculus into the start of set theory.
  That is a harder test than an in-distribution slice, since some vocabulary is new.

The cost of this choice: the held-out theorems are a different distribution from training, so the absolute
reductions are lower than an in-distribution slice would give. The comparison between libraries is on equal
footing.

## Method

For each of the 12 primary-config runs (fo + unique H, random and low splits, seeds 0-4 and 7) and the one top
run:

1. Each held-out proof is taken as its essential proof tree, with the run's K=30 hidden lemmas inlined (so a
   library has to supply them) and hypothesis leaves renamed per theorem, as in training.
2. Libraries, n=60:
   - `stitch`: the run's 60 Stitch abstractions, in creation order (`results/stitch/<tag>.stitch.json`).
   - `repair_g`: the first 60 rules of home-grown tree RePair, creation order. Code copied from
     `baselines.py`; the script asserts that the 60 recomputed rules expand to the same patterns as the stored
     `results/baselines/<tag>.json` library.
   - `nohole`: the 60 top closed subtrees from `rediscover.py` (asserted identical to the stored list), applied
     largest first so a small subtree does not break a large one.
   - `setmm` (reference): the run's 30 hidden set.mm lemmas, each as an abstraction whose body is the lemma's
     essential proof with `$e` hypotheses as holes. Lemmas used inside other hidden lemmas are references.
   - `original` (reference): the held-out proof as set.mm writes it, with the hidden lemmas not inlined.
   - `stitch30`, `repair_g30`: the first 30 items of each learned library, to compare with set.mm at equal size.
3. Rewriting is `stitch_core.rewrite(programs, abstractions)` for every library, including RePair, closed
   subtrees and set.mm's lemmas. Bodies are put into Stitch's canonical hole order, and references between
   abstractions carry their argument permutation; the script asserts that every RePair rule and every set.mm
   lemma, applied and fully inlined, is exactly the intended pattern.
4. Items that did not infer and verify as a Metamath lemma in the training run are not allowed in a final
   proof: their uses are beta-inlined back out. This never changed anything: `stitch` and `stitch_all` (no
   filter) are identical in every run.
5. Every rewritten proof is fully beta-expanded and compared with the input. Round-trip failures: 0 across all
   systems and runs.
6. Length = number of nodes in the essential proof tree (lemma applications and hypothesis leaves; syntax steps
   excluded). Per-theorem reduction = 1 - rewritten/inlined. Reported per run: total reduction
   (1 - sum rewritten / sum inlined), mean and median of per-theorem reduction, share of theorems shortened.
7. CIs are over seeds: 95% t interval over the 6 (or 12) per-run values, plus a percentile bootstrap over seeds
   in `utility.json`. Paired differences are taken per run.

A check that the rewriter is fair: `setmm` gives exactly the `original` length on every held-out theorem in all
12 runs (0 mismatches out of 12,000). Rewriting with set.mm's lemmas recovers set.mm's own proofs.

## Results, all 1000 held-out theorems

Mean over seeds, [95% t CI over seeds]. Percent.

| library | random total | random mean/thm | low total | low mean/thm | pooled total (12 runs) | pooled mean/thm | shortened |
|---|---|---|---|---|---|---|---|
| stitch (60) | 3.13 [2.20, 4.05] | 2.06 [1.53, 2.58] | 2.20 [1.53, 2.87] | 1.30 [1.09, 1.51] | 2.66 [2.10, 3.22] | 1.68 [1.34, 2.02] | 10.0% |
| repair_g (60) | 1.88 [0.96, 2.80] | 1.19 [0.62, 1.76] | 0.97 [0.69, 1.24] | 0.48 [0.34, 0.61] | 1.42 [0.93, 1.92] | 0.83 [0.50, 1.17] | 5.1% |
| nohole (60) | 0.59 [0.21, 0.97] | 0.31 [0.16, 0.45] | 0.57 [0.09, 1.06] | 0.19 [0.04, 0.34] | 0.58 [0.33, 0.83] | 0.25 [0.16, 0.34] | 1.0% |
| stitch30 | 2.70 [1.76, 3.65] | 1.79 [1.27, 2.31] | 1.87 [1.18, 2.57] | 1.11 [0.91, 1.32] | 2.29 [1.74, 2.84] | 1.45 [1.13, 1.77] | 8.7% |
| repair_g30 | 1.59 [0.64, 2.54] | 1.02 [0.45, 1.60] | 0.59 [0.22, 0.95] | 0.28 [0.15, 0.41] | 1.09 [0.55, 1.62] | 0.65 [0.31, 1.00] | 4.1% |
| setmm (30, reference) | 2.38 [1.37, 3.39] | 1.43 [0.81, 2.05] | 1.41 [0.65, 2.17] | 0.60 [0.34, 0.85] | 1.89 [1.29, 2.50] | 1.01 [0.62, 1.40] | 5.7% |

Median per-theorem reduction is 0.00 for every library and run.

Paired differences, percentage points, pooled 12 runs:

| comparison | total | mean/thm | runs won |
|---|---|---|---|
| stitch - repair_g | +1.24 [0.92, 1.56] | +0.85 [0.71, 0.98] | 12/12 |
| stitch - setmm | +0.77 [0.67, 0.87] | +0.67 [0.59, 0.74] | 12/12 |
| stitch30 - setmm (equal size) | +0.40 [0.23, 0.56] | +0.44 [0.34, 0.54] | 12/12 |
| stitch30 - repair_g30 | +1.20 [0.84, 1.57] | +0.80 [0.66, 0.94] | 12/12 |
| repair_g - setmm | -0.47 [-0.80, -0.14] | -0.18 [-0.33, -0.03] | 2/12 |

Per split the signs are the same; each split alone also gives Stitch 6/6 over RePair and over set.mm.

## Results, held-out theorems that use at least one hidden lemma

22-138 theorems per run (this depends on which lemmas were hidden). This is where set.mm's lemmas can help at
all, so it is the fairer test of "does the library replace the lemmas we took away".

| library | random total | random mean/thm | low total | low mean/thm | pooled total | pooled mean/thm | pooled median |
|---|---|---|---|---|---|---|---|
| stitch (60) | 14.32 [9.90, 18.74] | 18.36 [14.42, 22.29] | 12.71 [5.74, 19.67] | 15.45 [9.46, 21.43] | 13.51 [10.10, 16.92] | 16.90 [13.82, 19.98] | 14.00 |
| repair_g (60) | 11.41 [4.82, 18.00] | 14.95 [8.44, 21.46] | 8.17 [5.82, 10.52] | 10.29 [7.64, 12.94] | 9.79 [6.74, 12.84] | 12.62 [9.36, 15.88] | 8.19 |
| nohole (60) | 5.21 [-0.92, 11.35] | 6.14 [-0.80, 13.07] | 5.40 [0.19, 10.61] | 5.78 [0.86, 10.70] | 5.31 [2.02, 8.59] | 5.96 [2.48, 9.43] | 0.00 |
| stitch30 | 12.32 [6.47, 18.18] | 15.35 [10.77, 19.92] | 9.74 [2.23, 17.24] | 11.47 [4.57, 18.36] | 11.03 [7.05, 15.01] | 13.41 [9.79, 17.02] | 9.39 |
| setmm (30, reference) | 14.82 [9.56, 20.08] | 19.46 [14.18, 24.73] | 14.08 [6.95, 21.21] | 17.71 [11.50, 23.92] | 14.45 [10.82, 18.08] | 18.58 [15.21, 21.96] | 15.36 |

Paired, pooled 12 runs:

| comparison | total | mean/thm | runs won |
|---|---|---|---|
| stitch - repair_g | +3.72 [1.09, 6.35] | +4.28 [1.65, 6.92] | 10/12 (total), 11/12 (mean) |
| stitch - setmm | -0.94 [-1.62, -0.26] | -1.68 [-2.83, -0.52] | 2/12 |
| stitch30 - setmm (equal size) | -3.42 [-4.94, -1.90] | -5.17 [-7.00, -3.34] | 0/12 |
| repair_g - setmm | -4.66 [-7.41, -1.90] | -5.96 [-8.92, -3.01] | 0/12 |

Per split, Stitch - RePair on this subset has t intervals that cross 0 (random total [-0.24, 6.06], low total
[-0.93, 10.00]); the seed bootstrap intervals do not. With 6 runs per split, call it suggestive per split and
significant only pooled.

## What to say in the report

- Stitch's library is the most useful learned library on unseen theorems: about 1.2 points more total
  compression than RePair at n=60 and at n=30, 12/12 runs. This matches the recall result (library-size
  efficiency) with a measure that does not depend on matching human statements.
- set.mm's own lemmas remain the best replacement for themselves. On theorems that use them, Stitch gets 13.5%
  against set.mm's 14.5% with twice the slots; at equal size (30) it is 11.0% vs 14.5%.
- Stitch beats set.mm on the full held-out set only because it also compresses about 50 held-out theorems per
  run that use none of the hidden lemmas (`equcom`, `cbvexvw`, `sbequ`... recur across seeds). Those are
  patterns set.mm leaves inline. Not a claim that Stitch's lemmas are better than set.mm's.
- The absolute effect is small. Most held-out theorems are untouched; median reduction is 0.

## Limits

- Top split is excluded from the tables. `stitch_core.rewrite` panicked on that run (an internal cost
  assertion, triggered by an abstraction with repeated holes). The fallback rewrites one abstraction at a time
  and skipped `fn_0` (Stitch) and `L_bitri` (set.mm), so `setmm` no longer equals `original` there (130
  mismatches; 14.9% vs 46.5% total). Its numbers are in `utility_tables.txt` but are not sound for comparison.
- Length is tree size of the essential proof. Metamath's compressed proofs share repeated subproofs, which this
  ignores. Syntax steps are excluded.
- Rewritten proofs are checked by exact round-trip, not by re-running the Metamath checker on them. Every
  library item used had been verified as a Metamath lemma in training, and a use is an instance of a valid
  proof fragment, so the rewritten proofs should be valid, but that was not run.
- Stitch's rewriter applies abstractions in order with a per-abstraction optimal rewrite. Closed subtrees use
  largest-first order; another order could change their (already small) numbers.
- set.mm's reference has 30 items vs 60 for the learned libraries. The `stitch30` rows are the equal-size check.
- The pooled CIs treat 12 runs from two split populations as one sample. Per-split numbers are given too.
- One corpus, one held-out window (theorems 2001-3000).

## How to run

```
cd mm-rediscover
PY=../.venv/bin/python
ls results/stitch/{random,low}_K30_i60_a3_s?_fo_hu.json results/stitch/top_K30_i60_a3_s0_fo_hu.json | xargs -P 2 -n 1 $PY experiments/utility.py
$PY experiments/aggregate_utility.py      # -> results/utility.json, results/utility_tables.txt
```

About 45 s per run. Creates `cache_db_3000.pkl` on first load.
