# mm-rediscover

Can a compressor find the lemmas humans wrote? We hide 30 lemmas from the first 2000 theorems of
Metamath's set.mm by inlining their proofs, compress the proofs with Stitch or tree RePair, turn each
learned abstraction into a statement, check its proof with our own checker, and count how many hidden lemmas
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
tests/          test_checker.py (corrupted proofs must fail), external_check.py (metamath-knife),
                lean_check.py (Lean cross-check)
results/        every recorded run: stitch/, baselines/, utility_runs/, external_check/, logs/, results.json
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
python -m tests.external_check                           # every proof again with metamath-knife, about 90 s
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
hits that could leak through a visible duplicate.

Every proof was also checked by an external verifier, [metamath-knife](https://github.com/metamath/metamath-knife)
0.3.9. `tests/external_check.py` rebuilds every checked item of every recorded run from its saved tree
(31,250 items, 3,057 distinct proofs), appends each proof to set.mm as a `$p` theorem, and runs knife on
the file: no errors. Two controls run on the same file. 300 proofs with one label swapped are all rejected,
and the 69 proofs that need a distinct-variable condition all fail without their `$d` lines. Output:
`results/logs/external_check.txt`, `results/external_check/` (the appended theorems are in `inferred.mm`).
Install knife with `cargo install --git https://github.com/metamath/metamath-knife metamath-knife`.

Some long RePair trees were saved truncated in `results/baselines/`. `baselines.py` now saves full trees,
and `results/external_check/regen/` holds a rerun of the 18 affected runs. The rerun reproduces every
stored RePair statement and hit.
