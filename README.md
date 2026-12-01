# mm-rediscover

Can a compressor find the lemmas humans wrote? We hide 30 lemmas from the first 2000 theorems of
Metamath's set.mm by inlining their proofs, compress the proofs with Stitch or tree RePair, turn each
learned abstraction into a statement, prove it with our own checker, and count how many hidden lemmas
come back at each library size.

Result: Stitch reaches 50% recall with about two thirds of the library tree RePair needs (RePair needs
1.53x as many items, 95% CI [1.31, 1.78], 12 runs). The gain is in 3-5 step lemmas, and it depends on
giving each theorem's hypotheses their own names. Report: `paper/report/report.pdf`.

CS 2520R final project, Harvard, fall 2026.

## Layout

```
mmr/            core library
  mmdb.py         set.mm reader: frames, proof trees, statement parser
  verify.py       Metamath proof checker (stack + substitution)
  unify.py        abstraction -> most general statement; statement equality up to renaming
experiments/    each script is one step of the study
  rediscover.py   hide K lemmas, run Stitch, infer + check every abstraction, score hits
  baselines.py    tree RePair (and two weaker baselines) through the same pipeline
  curves.py       run files -> recall/precision curves, library-size ratio, bootstrap CI
  ablation.py     Stitch mode x hypothesis naming (2x2)
  leakcheck.py    flags hits with a visible twin or a one-step match
  novelty.py      which verified abstractions are not in set.mm at all
  utility.py      rewrite 1000 held-out theorems with each library (+ aggregate_utility.py)
tests/          test_checker.py (corrupted proofs must fail), lean_check.py (Lean cross-check)
results/        every recorded run: stitch/, baselines/, utility_runs/, logs/, results.json
paper/          report, figures, tables, and notes on each part (DEMO.md, RELATED.md, ...)
notes/          lab notes from the first exploration rounds
demo.py         the live class demo
```

## Run

Python 3.12 with `stitch_core`, plus `matplotlib` for figures. Run everything from this folder.

```
./fetch_setmm.sh                                         # downloads set.mm into data/
python demo.py --step                                    # live demo, about 20 s
python demo.py --cached                                  # replay the recorded demo run
python -m tests.test_checker                             # checker accepts 2000/2000 real proofs, rejects corruptions
python -m experiments.rediscover --split random --K 30 --iters 150 --seed 0 --fo --hmode unique
python -m experiments.baselines results/stitch/random_K30_i150_a3_s0_fo_hu.json --allrules
python -m experiments.curves                             # -> results/results.json
python paper/make_figs.py                                # -> paper/figs, paper/tables
```

## Where the numbers come from

Every number in the report traces to `results/results.json` (curves, ratios, CIs) or
`results/utility.json` (held-out rewriting). `paper/RESULTS_final.md` maps each claim to its source.
`results/review_rerun/` holds an independent rerun of one seed that reproduces the stored files.

## How the results were checked

A lemma only counts as recovered if our checker
(`mmr/verify.py`) accepts a proof of its inferred statement. The checker accepts all 2000 real set.mm
proofs and rejects every corrupted proof in `tests/test_checker.py`. `experiments/leakcheck.py` removes
hits that could leak through a visible duplicate. No external Metamath verifier was run on the inferred
lemmas.
