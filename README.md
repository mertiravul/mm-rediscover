# mm-rediscover

Can a compressor find the lemmas mathematicians wrote by hand?

We take the first 2000 theorems of Metamath's [set.mm](https://github.com/metamath/set.mm), hide 30 lemmas
by inlining their proofs everywhere they were used, and compress the remaining proofs with
[Stitch](https://github.com/mlb2251/stitch) or a tree RePair grammar. Each pattern the compressor learns is
turned into a Metamath statement and proof, checked, and compared with the hidden lemmas. The question is
how many hidden lemmas come back, and how large the learned library has to be before they do.

CS 2520R final project, Harvard, fall 2026.

## How it works

1. **Proofs as trees.** Every set.mm proof is a tree of the theorem labels it cites. We keep only the
   logical steps (dropping the steps that just build formulas), so a proof becomes an s-expression such as
   `(expi (ax-mp df-bi simprim))`. The theorem's own hypotheses become leaves `H0`, `H1`, ...
2. **Hide.** Pick 30 lemmas. Wherever a proof cites one, paste the lemma's own proof tree in its place, with
   the lemma's hypotheses replaced by the actual arguments. The lemma's pattern is still in the corpus, but its
   name is gone.
3. **Compress.** Give the ~1970 remaining proofs to Stitch as if they were programs. Stitch is used unmodified
   (arity 3, first-order mode). Each abstraction it learns is a proof pattern with holes. Tree RePair and
   frequent closed subtrees are the baselines.
4. **Infer.** Each label in a pattern brings its own statement with fresh unknowns, and each hole is an
   unknown formula. Unifying every child's conclusion with the hypothesis it fills gives the most general
   statement the pattern proves; the holes become its hypotheses. Putting the formula-building steps back
   gives a complete Metamath proof.
5. **Check.** Our checker (`mmr/verify.py`) runs every proof. All proofs were checked a second time with
   metamath-knife (below).
6. **Score.** A pattern recovers a hidden lemma if its statement equals the lemma's up to renaming variables
   and reordering hypotheses. Recall@n is the share of the 30 lemmas recovered by the first n items of the
   library.

## Results

- Tree RePair run to exhaustion recovers 87.2% (random split) and 83.9% (low-usage split) of the hidden
  lemmas, at about 7% precision. Finding them is easy if the library can be large.
- To reach 50% recall, RePair needs 1.53 times as many items as Stitch (95% CI [1.31, 1.78], 12 runs).
- Stitch's advantage comes from lemmas with 3-5 proof steps. Two-step lemmas are a tie, and frequent closed
  subtrees beat Stitch on lemmas with 6 or more steps.
- Stitch needs each theorem's hypotheses to have their own names. With shared names (`H0` is the same symbol
  in every theorem) it loses to RePair at n = 60 in 18 of 20 runs.
- On 1000 later theorems, Stitch's 60-item library shortens proofs more than RePair's 60 rules in 12 of 12
  runs (2.7% vs. 1.4% of total proof size).

All numbers come from `results/results.json` and `results/utility.json`.

Forecasting is much harder than rediscovery. Mined from set.mm as of 2016, Stitch's 150 items match only 6
of the 155 lemmas people added by 2024, although 107 of those were later used to shorten proofs that
already existed in 2016. See `history/README.md`, which also covers a list of mined candidates posted to the
Metamath mailing list in 2022 (18 of 113 were later added).

## Layout

```
mmr/              core library
  mmdb.py           set.mm reader: frames, proof trees, statement parser
  unify.py          pattern -> most general statement and proof; equality up to renaming
  verify.py         Metamath proof checker (stack and substitution, with $d checks)
experiments/      one script per step of the study
  rediscover.py     hide K lemmas, run Stitch, infer and check every abstraction, score hits
  baselines.py      tree RePair, closed subtrees and a fragment miner, through the same pipeline
  curves.py         run files -> recall/precision curves, library-size ratio, bootstrap CI
  ablation.py       Stitch mode x hypothesis naming (2x2)
  leakcheck.py      flags hits that could come from a visible duplicate
  novelty.py        checked abstractions that are not in set.mm at all
  utility.py        rewrite 1000 held-out theorems with each library (aggregate_utility.py sums up)
tests/
  test_checker.py   the checker accepts all 2000 real proofs and rejects corrupted ones
  external_check.py every checked proof again with metamath-knife
  lean_check.py     propositional statements re-proved in Lean 4 as a sanity check
results/
  stitch/           Stitch runs (one JSON per run, plus Stitch's raw output)
  baselines/        baseline runs on the same hidden lemmas and corpus
  utility_runs/     held-out rewriting, one file per run
  external_check/   the theorems given to metamath-knife and its summary
  rerun_check/      a fresh rerun of one seed, compared with the stored files
  logs/             logs the numbers above come from
  history/          H1 forecast and savask runs
  results.json      curves, ratios and confidence intervals
figures/          make_figs.py draws every figure and table from results/
history/          follow-ups on set.mm's real history (H1 forecast, savask candidates)
demo.py           live demo: hide a few lemmas, run both compressors, compare
slides/           the class talk (Dec 1, 2026) and its browser demo
```

## Run

Python 3.12. Run everything from this folder.

```
python -m pip install -r requirements.txt
./fetch_setmm.sh                       # set.mm at the pinned commit, into data/
./fetch_history.sh                     # only for history/: older snapshots of set.mm
python demo.py --step                  # live demo, about 20 s
python demo.py --cached                # replay a recorded demo run
python -m tests.test_checker
python -m experiments.rediscover --split random --K 30 --iters 150 --seed 0 --fo --hmode unique
python -m experiments.baselines results/stitch/random_K30_i150_a3_s0_fo_hu.json --allrules
python -m experiments.curves           # -> results/results.json
python figures/make_figs.py            # -> figures/
```

Stitch runs are cached in `results/stitch/*.stitch.json`, so rerunning a recorded configuration reuses
them. A full Stitch run takes about a minute on a laptop.

## How the results were checked

A lemma only counts as recovered if our checker accepts a proof of its inferred statement. The checker
accepts all 2000 real set.mm proofs in the corpus and rejects every corrupted proof in
`tests/test_checker.py`. `experiments/leakcheck.py` removes hits that could leak through a visible duplicate.

Every proof was also checked by an external verifier,
[metamath-knife](https://github.com/metamath/metamath-knife) 0.3.9. `tests/external_check.py` rebuilds every
checked item of every recorded run from its saved tree (28,294 items, 2,936 distinct proofs), appends each
proof to set.mm as a `$p` theorem, and runs knife on the file. It reports no errors. Two controls run on the
same file: 300 proofs with one label swapped are all rejected, and the 67 proofs that need a
distinct-variable condition all fail without their `$d` lines. Install knife with
`cargo install --git https://github.com/metamath/metamath-knife metamath-knife`.

Some long RePair trees were first saved truncated. `baselines.py` now saves full trees, and
`results/external_check/regen/` holds a rerun of the 18 affected runs; it reproduces every stored RePair
statement and hit.

## Slides and demo

`slides/mm-rediscover.pdf` (and `.pptx`) is the talk as given in class on Dec 1, 2026. Its H1 and savask
slides come from `history/`.

`slides/race/` is the browser demo from the talk. `python slides/race/race_server.py` serves it on
http://localhost:8765. Pick a lemma, and the server runs `demo.py --pick` live and animates when Stitch
and RePair each find it. `slides/race/race.html` is a static copy that replays the recorded runs.

