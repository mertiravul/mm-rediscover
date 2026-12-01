# Figures and tables

All of these come from `paper/make_figs.py`, which reads only `results/results.json` and `results/utility.json`. It computes no new numbers, only pools and formats them. To regenerate:

```
cd mm-rediscover
../.venv/bin/python paper/make_figs.py
```

Each figure is in `paper/figs/` as both PDF and PNG (220 dpi). Colors are Okabe-Ito: Stitch is blue, tree RePair orange, closed subtrees green, the fragment miner pink, set.mm gray. Every line also has its own marker and dash pattern, so the figures still read in grayscale. Data: 6 runs per split (seeds 0, 1, 2, 3, 4, 7), K=30 hidden lemmas, Stitch in first-order mode with per-theorem hypothesis names, 150 iterations, unless a caption says otherwise.

## Figures

| File | What it shows | Takeaway |
|---|---|---|
| `fig1_recall_at_n` | Recall@n for n=10..150 on both splits, for Stitch, tree RePair (creation order), closed subtrees and the fragment miner. Lines are means, bands are seed min-max, and RePair's full grammar (361-402 rules) is drawn as a point at the right. | Stitch's mean is above RePair's at every n from 20 to 150 on both splits (and at n=10 on low), but the gap closes by n=150 (85.0 vs 76.1 random, 79.4 vs 77.2 low), and RePair's full grammar reaches 87.2 / 83.9. |
| `slide_recall_at_n` | The same plot with large text, no fragment miner, and a 50% guide line. For slides. | Read across the 50% line: Stitch gets there at about 42 items on random and 57 on low, RePair at about 63 and 88. |
| `fig1b_size_to_reach_recall` | Library size each run needs to reach 40/50/60% recall, one dot per run. Gray lines pair Stitch and RePair on the same hidden set, and the labels give the RePair/Stitch ratio with its bootstrap CI. | RePair needs about 1.5x Stitch's library (1.51 [1.20, 1.86] random, 1.54 [1.25, 1.90] low at 50%), so Stitch gets there with about two thirds of the library. At 60% on low the CI drops to [1.02, 1.62]. |
| `fig2_recall_by_lemma_size` | Recall@n split into 2-step, 3-5-step and 6+-step hidden lemmas. Rows are splits; pooled lemma-run counts are in the panel titles. | Stitch's edge comes from 3-5-step lemmas (76% vs 32% at n=60 on random), it ties RePair on 2-step lemmas, and on 6+-step lemmas it stays flat after n=20 while closed subtrees do best (69% / 68%). |
| `fig3_precision_at_n` | Precision@n with seed min-max bands on both splits, plus the precision of RePair's full grammar. | From n=20 on, Stitch has the highest mean precision on both splits. By n=150 Stitch and RePair converge at 16-17% (random) and 16% (low), and RePair's full grammar sits at 7.3% / 6.7%. |
| `fig3b_recall_vs_precision` | The same data as recall vs precision. Each point is one library size; labels mark n=30, 60 and 150. | Above about 20% recall, Stitch's curve is above RePair's on both splits, so at matched recall fewer of its slots are wasted. On random, RePair's n=10 library is more precise. RePair's full grammar buys its high recall at under 8% precision. |
| `fig4_utility_heldout` | Total proof-length reduction on 1000 held-out set.mm theorems (2001-3000), pooled over 12 runs, with 95% t intervals. Left: all theorems. Right: theorems that use a hidden lemma. | Over all 1000 theorems Stitch shortens proofs more than RePair and more than set.mm's own 30 lemmas (2.66% vs 1.42% vs 1.89%). On theorems that use a hidden lemma, set.mm's lemmas are ahead (14.45% vs Stitch 13.51%). All of these effects are small. |

Notes for the captions:
- fig1/fig3: closed subtrees run out of candidates at 116-150 items. After that their recall is flat, and precision divides by the items that exist.
- fig2 shows pooled percentages with no bands, since a per-run band would rest on 2-5 lemmas in the 6+ group. The 6+ group has only 16 (random) and 28 (low) lemma-runs.
- fig4 excludes the top split (`stitch_core.rewrite` panicked there; see `UTILITY.md`). The set.mm bar uses 30 items against 60 for the learned libraries. The 30-item rows in `tab_utility.tex` cover that.
- fig3, precision at n=10: RePair is ahead on random (45.0 vs 40.0) and closed subtrees are ahead on low (28.3 vs 26.7). Stitch leads from n=20 on.

## Tables (`paper/tables/`, booktabs)

| File | Content | Takeaway |
|---|---|---|
| `tab_ablation.tex` | Stitch mode (default / first-order) x hypothesis names (shared / per-theorem), 60 iterations, seeds 0-4, with RePair, closed subtrees, Stitch's failure rate and Stitch's W/L against RePair at n=60. | RePair's hits are the same under either naming. Stitch beats it only with per-theorem names (first-order 10/10 runs, default 8/10) and loses 18 of 20 runs with shared names. |
| `tab_size_to_reach.tex` | Library size needed for 40/50/60% recall, per split (mean, min-max), RePair/Stitch ratio and 95% bootstrap CI, plus pooled ratios. | Pooled over 12 runs the ratio is 1.66 / 1.53 / 1.42 at 40 / 50 / 60%, and no CI includes 1. |
| `tab_precision60.tex` | Precision and recall at n=60 for all five systems on both splits, with RePair's full grammar as the last row. | Stitch has the highest precision at n=60 (31.9% random, 26.7% low). Run to exhaustion, RePair has the highest recall (87.2 / 83.9) at the lowest precision (7.3 / 6.7). |
| `tab_utility.tex` | Held-out proof-length reduction, total and mean, on all 1000 theorems and on those that use a hidden lemma, for Stitch, RePair and closed subtrees at 60 and 30 items, and set.mm's 30 lemmas. | At equal size (30), Stitch beats set.mm on all theorems (2.29% vs 1.89%) but trails it on theorems that use a hidden lemma (11.03% vs 14.45%). |

Note: the ablation is a separate set of 60-iteration runs (5 seeds), so its first-order / per-theorem recall@60 (62.7 random, 50.0 low) differs a little from the 150-iteration curves (63.9, 52.8 over 6 seeds). The caption says which runs it uses.
