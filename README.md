# mm-rediscover

Does compression rediscover human lemmas? We hide human lemmas in set.mm by inlining their proofs,
run library learning (Stitch) and baselines (RePair, closed subtrees), and measure statement-level
recall of the hidden lemmas. Every inferred abstraction is checked by our own Metamath verifier.

- Report: `final/report/report.pdf`
- Results: `final/RESULTS_final.md`, `final/results.json`
- Demo: `python demo.py --step` (live, ~20 s) or `python demo.py --cached`

Setup: `./fetch_setmm.sh`, then `pip install stitch_core numpy matplotlib`.

The tag `baseline` is the CS 2520R class-project version (2026-11-28).
