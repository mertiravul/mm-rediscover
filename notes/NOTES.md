# Prior work, pinned (Step 0, read 2026-11-27 from arxiv html)

Wernhard & Zombori 2505.12305 (TreeRePair on Metamath proof terms)
- Corpus: SetCore = first 60% of set.mm (27,233 thms); compression run on MiniSet (17 top-level thms + everything they reference; grammar size 2,302, 690 productions). [corrected 2026-11-27: 2,302 is grammar size, not production count]
- Method: TreeRePair grammar compression of proof terms (+ pruning, nonlinear, same-value, MGT reductions). Productions have parameters, so lemmas have arity.
- Lemma statements: computed as most general theorems (MGT) by unification. Same idea as our unify.py, so statement inference itself is NOT new.
- Headline measure is precision-like (Sect. 5, O14, Table 3): "34% of the formulas in MiniTrp are also in set.mm", 29% also in MiniSet. MiniTrp has grammar size 3,017 and 534 productions [corrected: 3,017 is grammar size]; the 17 top-level theorems are excluded from the count. Matched modulo body permutation. Recall over human lemmas is not reported. The paper's other "about one third" (Sect. 2, Sect. 5) is the share of set.mm proofs that are nonlinear, unrelated to rediscovery.
- Human lemmas were NOT hidden first. The grammar is built over set.mm's own factored proofs, so the 34% includes lemmas that were already there as structure. No held-out split, no recall of hidden human lemmas.

Wernhard 2602.15511 (proof-structure theorem generation, DAG compression)
- Corpus: POI = 1,374 set.mm theorems provable from ax-1..3 (+defs), from the first 2/3 of set.mm.
- Method: SGCD enumerates proof terms; DAG compression picks lemmas ranked by save-value; MGTs by unification; no holes.
- Measures prover gain: Vampire 1,023 -> 1,290 of 1,374 (74%->94%), leanCoP 90 -> 609 (7%->44%). Theorem generation proves 734/1,374.
- [corrected 2026-11-27] It does compare against set.mm theorems, just not hidden lemmas: the benchmark POI is the ideal set, the paper says it targets the recall aspect (proofs generated for 734/1,374), and Sect. 6.4/Fig. 1 gives precision of compression lemmas vs POI (50% of the first 64 LMM lemmas by save-value prove a POI theorem). Lemmas come from compressing machine-generated proof terms (D_0), not human proofs, so there is no hidden-lemma split. Table 9 runs were picked from 100 test runs (median 31.5 NB theorems).

Our delta: hide K human lemmas (inline them), compress with Stitch (abstractions with holes), infer each abstraction's statement by unification, and measure statement-level RECALL of the hidden lemmas under several hidden-set selections (top-usage / random / low-usage), vs a no-holes frequent-subtree baseline at equal library size. Plus: verify every inferred statement with an independent checker and count novel non-trivial lemmas.
