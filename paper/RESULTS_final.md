# mm-rediscover, final curves (Saturday plan, run 2026-11-27 night)

## Kill switch: NOT triggered

Rule from RANKING.md: if the RePair/Stitch library-size ratio CI at 50% recall includes 1, the headline becomes "compressors with and without holes tie".

| split | RePair needs / Stitch needs, at 50% recall | 95% bootstrap CI | includes 1? |
|---|---|---|---|
| random (6 runs) | 1.51 | [1.20, 1.86] | no |
| low (6 runs) | 1.54 | [1.25, 1.90] | no |
| random + low pooled (12 runs, stratified) | 1.53 | [1.31, 1.78] | no |

The pipeline did not break. The efficiency headline stands, but with a smaller number than RANKING.md used. Stitch does not need "about half the library". RePair needs about 1.5x Stitch's library, so Stitch gets there with about two thirds of it. At 60% recall on the low split the CI is [1.02, 1.62], close to 1. Change the report's wording to "about two thirds".

Every number below is in `results/results.json`, produced by `curves.py` (console dump in `results/logs/final/curves.txt`).

## What was run

- Stitch, primary config (first-order, per-theorem hypothesis names), 150 iterations, arity 3, K=30, first 2000 set.mm theorems. New runs: seeds 1, 2, 3, 4, 7 on random and low, plus top seed 0 (`grid7.txt`, logs `results/logs/split_*_iters_150_fo_hmode_unique.txt`). Seed 0 random/low already existed. 56-72 s per run, except two at about 350 s, which were the pre-existing seed 0 runs. Low seed 4 stopped at 145 abstractions because Stitch found nothing more that compressed.
- `baselines.py --allrules` on all 13 i150 runs (`results/logs/final/bl_*.txt`, outputs `results/baselines/*_i150_*_fo_hu.json`). `--allrules` is a new flag that keeps every RePair rule in creation order, so the full grammar can be scored. Without the flag the behavior is unchanged.
- Systems: `stitch`, `repair_g` (RePair rules in creation order), `repair_p` (RePair top-n by derivation savings), `nohole` (closed subtrees), `frag` (hole-capable fragment miner, no rewriting), and the full RePair grammar.
- Ablation: the existing i60 `results/baselines/` files (seeds 0-4, top one run), rescored by `curves.py`.
- Top split, extra seeds: not run. The top split is deterministic. `rediscover.py` sets `L = cands[:args.K]` with no RNG, and Stitch was shown deterministic in round 2, so seeds 1 and 2 would give identical runs. Top stays at 1 run with no variance.
- Seed 0 cross-check against the round-2 table: Stitch 10/18/21/26/26 and RePair 7/12/16/20/24 clean hits at n=30/60/90/120/150 on random, 7/16/20/23/26 and 3/9/14/19/24 on low. Identical. RePair rule counts (379, 368) also match.

Clean hit means the same thing as in round 2. The statement is alpha-equal up to hypothesis permutation, the item has at least 2 steps, and the lemma has no visible alpha-twin. The denominator is K=30.

## Table 1. Clean recall@n, mean over 6 runs (min-max), %

Random split (seeds 0, 1, 2, 3, 4, 7):

| n | stitch | repair_g | repair_p | nohole | frag |
|---|---|---|---|---|---|
| 10 | 13.3 (10-17) | 15.0 (10-23) | 7.2 (0-13) | 9.4 (3-13) | 3.3 (0-7) |
| 20 | 28.3 | 21.1 | 10.0 | 15.0 | 9.4 |
| 30 | 38.9 (33-47) | 26.7 (20-43) | 16.7 (3-27) | 17.8 (10-23) | 12.2 (3-23) |
| 40 | 47.2 | 32.2 | 23.3 | 21.1 | 14.4 |
| 60 | 63.9 (57-70) | 45.0 (37-53) | 32.2 (23-47) | 27.2 (17-40) | 17.2 (10-27) |
| 90 | 71.7 (67-77) | 57.8 (53-67) | 42.2 (30-50) | 32.8 (20-47) | 25.0 (17-43) |
| 120 | 82.2 (73-87) | 67.8 (60-77) | 55.0 (43-63) | 36.1 (20-53) | 31.1 (20-47) |
| 150 | 85.0 (80-90) | 76.1 (73-83) | 66.7 (60-73) | 36.1 (20-53) | 38.3 (30-50) |
| full grammar (361-393 rules) | | 87.2 (80-93) | | | |

Low split (seeds 0, 1, 2, 3, 4, 7):

| n | stitch | repair_g | repair_p | nohole | frag |
|---|---|---|---|---|---|
| 10 | 8.9 (3-13) | 3.9 (3-7) | 5.0 (0-17) | 9.4 (0-20) | 1.1 (0-3) |
| 20 | 17.8 | 6.7 | 7.2 | 13.9 | 1.1 |
| 30 | 27.2 (23-40) | 12.8 (7-20) | 10.0 (0-17) | 16.7 (10-27) | 1.1 (0-3) |
| 40 | 38.3 | 17.8 | 12.8 | 18.9 | 2.2 |
| 60 | 52.8 (43-67) | 32.2 (23-37) | 21.7 (13-40) | 27.8 (23-33) | 3.3 (0-7) |
| 90 | 63.3 (50-80) | 50.6 (47-57) | 27.8 (20-40) | 35.0 (30-40) | 6.7 (3-10) |
| 120 | 73.3 (57-90) | 65.0 (60-70) | 45.6 (33-53) | 39.4 (30-43) | 15.6 (7-20) |
| 150 | 79.4 (63-93) | 77.2 (70-87) | 56.7 (43-70) | 39.4 (30-43) | 23.9 (7-30) |
| full grammar (368-402 rules) | | 83.9 (70-97) | | | |

All 15 grid points (n = 10, 20, ..., 150) are in `results.json` under `splits.<split>.curves`.

`nohole` runs out of candidates (subtrees with count >= 2) at 116-150 items, so it is flat at the end. Full-grammar RePair hits per run: random 28 25 27 27 24 26, low 26 26 21 25 24 29.

Top split (1 run): Stitch 80.0 / 90.0 / 90.0 at n=30/60/150. repair_g 50.0 / 76.7 / 76.7. Full grammar (826 rules) 76.7.

## Table 2. Precision@n, mean %

| n | random stitch | random repair_g | low stitch | low repair_g |
|---|---|---|---|---|
| 10 | 40.0 | 45.0 | 26.7 | 11.7 |
| 30 | 38.9 | 27.2 | 27.2 | 12.8 |
| 60 | 31.9 | 22.8 | 26.7 | 16.1 |
| 90 | 23.9 | 19.6 | 21.3 | 16.9 |
| 150 | 17.1 | 15.6 | 16.1 | 15.6 |
| full grammar | | 7.3 | | 6.7 |

"Reach is cheap": full-grammar RePair gets 87% / 84% recall at 7.3% / 6.7% precision (random / low). Top split full grammar: 76.7% at 2.9%.

## Table 3. Library size needed to reach a recall level

Smallest n whose first n items contain ceil(t x 30) clean hits. For each run, RePair (creation order) uses its full grammar, so it is never censored. Stitch has at most 150 items.

| split | recall | Stitch, per run | RePair, per run | ratio of means RePair/Stitch | 95% CI |
|---|---|---|---|---|---|
| random | 40% | 35 36 30 27 33 23 (mean 30.7) | 56 47 55 50 63 28 (mean 49.8) | 1.62 | [1.42, 1.82] |
| random | 50% | 44 53 38 41 41 34 (mean 41.8) | 82 53 83 56 68 38 (mean 63.3) | 1.51 | [1.20, 1.86] |
| random | 60% | 57 72 55 51 52 46 (mean 55.5) | 101 78 117 96 85 64 (mean 90.2) | 1.62 | [1.34, 1.91] |
| low | 40% | 47 41 51 45 38 30 (mean 42.0) | 73 78 61 70 80 61 (mean 70.5) | 1.68 | [1.43, 1.95] |
| low | 50% | 52 47 88 65 52 37 (mean 56.8) | 92 90 91 84 90 79 (mean 87.7) | 1.54 | [1.25, 1.90] |
| low | 60% | 76 76 135 85 85 46 (mean 83.8) | 111 103 108 118 108 98 (mean 107.7) | 1.28 | [1.02, 1.62] |
| pooled | 40% | | | 1.66 | [1.49, 1.83] |
| pooled | 50% | | | 1.53 | [1.31, 1.78] |
| pooled | 60% | | | 1.42 | [1.20, 1.66] |
| top (1 run) | 40 / 50 / 60% | 15 / 20 / 23 | 24 / 28 / 45 | 1.60 / 1.40 / 1.96 | n/a |

The bootstrap draws 10,000 resamples of runs with replacement and takes the ratio of mean sizes. The pooled version resamples within each split. Six runs per split is a small base for a bootstrap, so read the CIs as rough.

RePair ranked by savings (`repair_p`) is worse: ratio 2.40 [2.09, 2.86] at 50% on random, and censored at 50% and 60% on low, because 2 of 6 runs don't reach it within its 150 items. `nohole` and `frag` never reach 50% on most runs, so they are censored. The per-run values are in `results.json`.

Sign test, Stitch vs repair_g, clean hits at equal n, 12 runs pooled (random + low):

| n | 10 | 20 | 30-70 | 80 | 90 | 100 | 110 | 120 | 130 | 140 | 150 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W/L | 7/2 | 10/1 | 12/0 each | 10/0 | 11/0 | 10/1 | 10/1 | 9/2 | 10/2 | 9/3 | 8/3 |
| two-sided p | 0.18 | 0.012 | 0.0005 | 0.002 | 0.001 | 0.012 | 0.012 | 0.065 | 0.039 | 0.15 | 0.23 |

Stitch is ahead in every run from n=30 to n=70. By n=140-150 the lead is no longer significant, which matches the earlier seed-0 check.

## Table 4. Clean hits by hidden-lemma size, pooled over 6 runs (hits / lemmas)

Lemma size is the number of essential steps in the lemma's own proof. Counts are lemma-runs. Hidden sets overlap a little across seeds (0-6 shared lemmas per pair).

Random split, bands 2 / 3-5 / 6+ = 105 / 59 / 16:

| system | n=30 | n=60 | n=90 | n=150 | full |
|---|---|---|---|---|---|
| stitch | 38 / 26 / 6 | 64 / 45 / 6 | 74 / 49 / 6 | 95 / 52 / 6 | |
| repair_g | 37 / 9 / 2 | 60 / 19 / 2 | 74 / 27 / 3 | 92 / 41 / 4 | 99 / 52 / 6 |
| repair_p | 16 / 10 / 4 | 32 / 21 / 5 | 38 / 33 / 5 | 62 / 52 / 6 | |
| nohole | 6 / 15 / 11 | 11 / 27 / 11 | 15 / 33 / 11 | 21 / 33 / 11 | |
| frag | 20 / 2 / 0 | 27 / 4 / 0 | 36 / 9 / 0 | 55 / 14 / 0 | |

Low split, bands 2 / 3-5 / 6+ = 99 / 53 / 28:

| system | n=30 | n=60 | n=90 | n=150 | full |
|---|---|---|---|---|---|
| stitch | 14 / 24 / 11 | 45 / 39 / 11 | 61 / 42 / 11 | 88 / 44 / 11 | |
| repair_g | 16 / 6 / 1 | 40 / 13 / 5 | 53 / 28 / 10 | 86 / 39 / 14 | 90 / 45 / 16 |
| repair_p | 2 / 6 / 10 | 9 / 15 / 15 | 15 / 20 / 15 | 42 / 44 / 16 | |
| nohole | 1 / 10 / 19 | 6 / 25 / 19 | 18 / 26 / 19 | 26 / 26 / 19 | |
| frag | 2 / 0 / 0 | 5 / 1 / 0 | 8 / 4 / 0 | 34 / 9 / 0 | |

What this shows:
- 2-step lemmas: Stitch and creation-order RePair are tied at every n (random 38 vs 37 at n=30, 95 vs 92 at n=150).
- 3-5 step lemmas: this is where Stitch's efficiency comes from. At n=60 Stitch has 45/59 vs 19/59 (random) and 39/53 vs 13/53 (low). By the full grammar RePair catches up (52/59, 45/53).
- 6+ step lemmas: Stitch stops growing after n=30. It has 6/16 and 11/28 and never gets more by n=150. Closed subtrees get 11/16 and 19/28. Full-grammar RePair gets 6/16 and 16/28. Stitch does not recover long lemmas, at any library size we ran.
- Top split bands (19 / 9 / 2): Stitch at n=60 has 17 / 8 / 2, repair_g 15 / 6 / 2.

## Table 5. 2x2 ablation with RePair under both namings (i60, seeds 0-4; top 1 run)

Clean recall %. The last column is Stitch minus repair_g clean hits at n=60, per seed.

| Stitch mode | hyp names | split | Stitch R@30 | Stitch R@60 | repair_g R@60 | repair_p R@60 | nohole R@60 | Stitch fail % | Stitch - RePair @60, per seed |
|---|---|---|---|---|---|---|---|---|---|
| default | shared | random | 15.3 | 31.3 | 43.3 | 29.3 | 25.3 | 55 | -4 -6 -3 -3 -2 |
| default | unique | random | 32.7 | 52.0 | 43.3 | 29.3 | 27.3 | 34 | +4 -1 +4 +1 +5 |
| first-order | shared | random | 26.0 | 35.3 | 43.3 | 29.3 | 25.3 | 6 | -2 -5 -2 -2 -1 |
| first-order | unique | random | 37.3 | 62.7 | 43.3 | 29.3 | 27.3 | 10 | +6 +2 +7 +6 +8 |
| default | shared | low | 7.3 | 15.3 | 31.3 | 18.0 | 20.0 | 58 | -6 -5 -7 -7 +1 |
| default | unique | low | 18.0 | 40.7 | 31.3 | 18.0 | 28.0 | 36 | +5 +4 -1 +1 +5 |
| first-order | shared | low | 12.7 | 18.7 | 31.3 | 18.0 | 20.0 | 7 | -5 -4 -6 -7 +3 |
| first-order | unique | low | 24.7 | 50.0 | 31.3 | 18.0 | 28.0 | 10 | +7 +8 +2 +2 +9 |
| default | shared | top | 63.3 | 83.3 | 76.7 | 66.7 | 40.0 | 38 | +2 |
| default | unique | top | 80.0 | 90.0 | 76.7 | 66.7 | 26.7 | 20 | +4 |
| first-order | shared | top | 66.7 | 90.0 | 76.7 | 66.7 | 40.0 | 3 | +4 |
| first-order | unique | top | 80.0 | 90.0 | 76.7 | 66.7 | 26.7 | 7 | +4 |

RePair's per-seed hit counts are identical under shared and unique names: random 12 15 12 15 11, low 9 9 11 11 7. That was checked, not assumed. RePair treats every hypothesis leaf as a parameter, so naming cannot change it. Stitch beats RePair on random/low only with per-theorem names. In first-order mode it then wins 10/10 runs. In default mode it wins 8/10 and loses 2. Under shared names it loses 18 of 20 runs.

## Other Saturday items

- Wernhard & Zombori (2505.12305), checked against the arXiv HTML: "34% of the formulas in MiniTrp are also in set.mm". The denominator is the machine lemmas (MiniTrp), so this is precision over machine lemmas, not recall over human lemmas. No human lemmas were hidden, and the paper reports no recall figure. NOTES.md already said this. The fix to `lit/library-learning-skills.md` (line 11 vs the table row) is outside this folder, so I did not touch it. The prose there should say "about a third of machine lemmas are in set.mm".

## Limits that apply to these numbers

- One corpus (first 2000 theorems), 6 hidden-set draws per split, and our own checker only.
- RePair is home-grown (maxrank 3). Stitch is capped at 150 items, so "never recovers 6+ lemmas" means within 150.
- The fo + unique config was chosen in round 1 after seeing data. Table 5 is the evidence for it, and seeds 3, 4 and 7 were fresh at the time.
- Pooled lemma-size counts are lemma-runs, and the 6+ band is small (16 and 28).

## Files

- `curves.py`: all tables above, writes `results/results.json`.
- `baselines.py`: new `--allrules` flag.
- `grid7.txt`, `paper/runbl.sh`: the run grid and the baseline runner.
- `results/logs/final/`: curves output and baseline logs.
