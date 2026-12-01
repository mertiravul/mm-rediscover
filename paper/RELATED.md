# Related work (mm-rediscover)

Read 2026-11-27. Full text was read for every arXiv paper below (arXiv HTML or PDF). E-Stitch is the
exception: the workshop PDF sits behind a script-only download link, so only its abstract and our own
hands-on notes were used. Numbers attributed to
papers are quoted from the papers. Numbers about our system come from `RESULTS_round2.md` and the files
it names (`results/logs/summary_r2.txt`, `results/logs/ablation_r2.txt`). Bib keys refer to `refs.bib`.

## Library learning by compression

**Stitch** [bowers2023stitch]. Corpus-guided top-down synthesis of lambda-abstractions with holes,
scored by an MDL-style compression utility, with branch-and-bound pruning. On DreamCoder's tasks it is
3-4 orders of magnitude faster and uses 2 orders of magnitude less memory than DreamCoder's refactoring
at comparable compression; on eight larger graphics domains it reaches test compression ratios of
2.55x-11.57x. Stitch is evaluated by compression and speed. We found no test of whether it recovers
abstractions a human wrote. We use Stitch unchanged (first-order mode, arity 3) and score it by statement-level recall of
human set.mm lemmas we hid.

**DreamCoder** [ellis2021dreamcoder, ellis2023dreamcoder]. Wake-sleep loop that alternates neural-guided
program search with refactoring into a growing library. Its rediscovery evidence is qualitative: from
1959-Lisp primitives plus a Y combinator it builds map, fold, unfold, zip and length (about five days on
64 CPUs), and on 60 physics laws it solves 93% after 8 cycles while learning vector-algebra and
inverse-square concepts. Library items are judged by inspection against known concepts. We turn that
inspection into a counted metric: hide known lemmas, then count exact statement matches.

**babble** [cao2023babble]. Library learning modulo an equational theory: e-graphs plus anti-unification
over e-classes. It reports better compression than DreamCoder, 1-2 orders of magnitude faster, on
DreamCoder's domains, but anti-unification is quadratic in corpus size. We use no equational theory.
Proofs in set.mm have obvious candidates (commuting independent premises, AC of /\ and \/) that we leave
out.

**E-Stitch** [gupta2026estitch]. Runs Stitch's top-down search over a corpus stored in an e-graph, so
equivalences can be used without babble's quadratic anti-unification. The abstract reports beating
babble on babble's benchmarks in speed and compression and calls the evaluation preliminary. We could
not read the PDF, so we quote no numbers. Like babble, it has only been run on program corpora. Running
it on proofs with logical rewrite rules is open, and we do not do it.

## Compression on proofs

**Twitch** [axelrod2026twitch]. Runs Stitch on the *terms* that occur in Twee proofs of unit-equality
problems, not on proof structure. The resulting term patterns bias Twee's clause selection as
weighting-style abstractions, not as lemmas. On 1,041 TPTP UEQ problems, domain abstractions plus goal
flattening solve roughly 25 more problems within 300 s and roughly halve runtime on problems Twee
already solved. They also solve 18 hard problems (TPTP rating >= 0.9, unsolved by plain Twee in
1000 s); the abstract counts 12 rated 1. Twitch is the other use of Stitch on proofs that we know of.
It is judged by prover speed-up and never compared against human lemmas. We compress proof trees,
where an abstraction *is* a lemma with an inferable statement, and we judge it against human lemmas.
(Twitch is 2603.06849. The id 2604.26311 is DreamProver.)

**Wernhard & Zombori 2025** [wernhard2025grammar]. Treats a Metamath database as a tree grammar over
condensed-detachment proof terms (a production is a theorem's proof, its arity is the number of $e
hypotheses) and computes most general theorems (MGTs) by unification. Our `unify.py` does the same thing
independently, so statement inference is not our contribution. Their compression experiment expands the
proofs of 17 set.mm theorems: the 17 of 44 Theorem Sampler theorems that could be expanded and
compressed in under a minute, with expanded size 5 x 10^22. They compress these with TreeRePair, pruning,
nonlinear compression and same-value/MGT reductions into MiniTrp (grammar size 3,017, 534 productions),
against the human grammar MiniSet (2,302, 690). The rediscovery number (their observation O14) is that
**34% of the formulas in MiniTrp also occur in set.mm, and 29% occur in MiniSet**. The 17 top-level
statements are excluded and matching is modulo body permutation. That is a precision-style overlap over
machine lemmas. Nothing is hidden, since the input is the human proofs fully expanded, and recall over
MiniSet's human lemmas is not reported. The paper's other "about one third" is the share of set.mm
proofs that are nonlinear, which is unrelated. They also compress the human grammars of 18 set.mm topics
further (7% total grammar-size reduction) and list new frequently used lemmas. Our protocol differs in
four ways. We hide K lemmas from a fixed 2000-theorem prefix and inline them everywhere. We measure
recall of those K at matched library size n. We compare several compressors. We check every inferred
statement with an independent verifier. Our precision@60 (31.7% random, 26.7% low) counts only hits on
the 30 hidden lemmas, so it is not comparable to their 34%, which counts a match against any set.mm
statement.

**Wernhard 2026** [wernhard2026generating]. Generates theorems from the three propositional axioms of
set.mm, with no proof goal, by enumerating proof terms level by level (SGCD). The target is POI, 1,374
set.mm theorems provable from ax-1..3 after definitions are unfolded. The paper frames this as recall
against that ideal set and produces proofs for 734 of the 1,374. Lemma synthesis by minimal-DAG
compression of machine-generated proof terms (no holes, ranked by save-value) lifts Vampire from 1,023
to 1,290 solved POI problems (74% to 94%) and leanCoP from 90 to 609 (7% to 44%). The Table 9 runs were
picked from 100 test runs, whose median is 31.5 newly proved hard theorems. Sect. 6.4 measures
precision: 50% of the first 64 compression lemmas (sequence LMM, ordered by save-value) prove a POI
theorem. This paper does measure recall and precision against set.mm. What it lacks is a hidden-lemma
split over *human* proofs: its compressed corpus is machine-generated proofs, not set.mm's own.

**REFACTOR** [zhou2024refactor]. The closest protocol to ours. For each human proof P that uses a
theorem t, it inlines t's proof once ("expansion") and trains a GNN to label the nodes of the embedded
copy of t. Train, validation and test are split by target theorem, and test targets are capped at 10
occurrences. The headline 19.6% is test *proof accuracy*: the share of single-expansion instances in
which every node is labelled correctly. Their frequency-based symbolic baseline (top 1,923 closed
subtrees by frequency) gets 1.7%, measured as the share of extracted theorems that are actual set.mm
theorems. REFACTOR also extracts 16 new theorems from set.mm itself (average 733.5 uses after
refactoring) and, with refactored data, raises Holophrasm from 557 to 632 of 2,720 test theorems.
Inline-then-recover is REFACTOR's idea. Our differences are as follows. We are unsupervised. We hide K
lemmas simultaneously across the whole corpus, not one expansion per input. The compressor gets no hint
of where or whether a lemma is embedded. We score a library of fixed size n, not per-instance
localization. Their 19.6% and our recall are different metrics on different set.mm versions (theirs is
Holophrasm's 27,220-theorem copy), so they are not a head-to-head.

**TacMiner** [xin2025tacminer]. Mines custom Rocq tactics by top-down search over tactic dependence
graphs, a compression objective that abstracts tactic order. On 918 proofs (CoqArt, CompCert, BigNums,
program logics) it learns about 3x as many tactics as Peano's anti-unification [poesia2023peano]. Its
compression power is 1.35 vs 1.1, a 26% vs 9% corpus-size reduction. It lifts Copra from 11/50 to 30/50
on a selected set of 50 theorems, against 18/50 with Peano tactics. Tactics are scored by compression and
downstream use, not by matching tactics humans wrote. Metamath has no tactic layer, so our analogue
works directly on proof terms.

**Hetzl et al., cut-introduction** [hetzl2012towards, hetzl2014algorithmic]. Inverts Gentzen
cut-elimination in first-order logic. It computes a tree-grammar compression of the Herbrand terms of a
cut-free proof, then cut formulas (lemmas) that realize it, which can compress proofs exponentially.
This is the logic-side ancestor of "lemma = grammar rule". It works on the instance terms of single
analytic proofs, not on a library-scale corpus of human proofs, and has no rediscovery evaluation.

**Vyskočil, Stanovský, Urban 2010** [vyskocil2010compression] and **Kaliszyk & Urban 2015**
[kaliszyk2015millions]. The first compresses ATP proofs by inventing definitions over formula terms,
using substitution-tree heuristics. As Wernhard & Zombori note, it reports that mechanically invented
definitions are rarely interesting to mathematicians. The second mines millions of unnamed intermediate
lemmas from the HOL Light/Flyspeck inference graph, ranks them by usefulness criteria, and shows they
help premise selection and ATP on new Flyspeck conjectures. Neither measures recovery of the lemmas
humans actually named.

**Informal set.mm practice.** A 2022 Metamath mailing-list thread ("Finding lemmata which minimize
set.mm", user savask) scores linear k-step label sequences in compressed proofs by (length-1) x
occurrences, for k = 2..7, and uses the top hits to propose shortening lemmas. Mario Carneiro suggests
moving from label sequences to common subtrees. This is a frequency miner without holes, close to our
no-holes baseline, used to propose lemmas rather than evaluated.

## Lemma libraries grown by LLMs, and the reuse critique

**LEGO-Prover reuse critique** [berlot2025lego], with [berlot2024doesnt]. Berlot-Attwell, Rudzicz and
Si audit LEGO-Prover [wang2024lego]. They find no direct reuse: one name reuse in 189 successful proofs,
and it was not in the final verified proof. They also find evidence against soft reuse, and the accuracy
gain over a prompting baseline disappears once compute is matched. The earlier paper finds function
reuse "extremely infrequent" in LEGO-Prover and TroVE and attributes the gains to self-correction and
self-consistency. This is why our evaluation counts exact statement matches against a known target
instead of claiming usefulness, and why any utility claim we add needs a matched-budget baseline.

**Ota, Osa, Harada 2026** [ota2026selfsupervised]. Grows a theorem library from the three Hilbert axioms
in a Python kernel, alternating proof search with useful-theorem extraction. The agent finds
Hilbert-system proofs for 30% of 30 Kleene textbook problems, and its lemmas help GPT-5 as prompt
lemmas. It discovers from axioms, like Wernhard 2026, rather than compressing human proofs.

**DreamProver** [zhang2026dreamprover]. Wake-sleep in Lean with LLM-proposed lemmas from embedding
clusters and a capped, forgetting library. Listed only to fix the id mix-up above. It is LLM-driven and
not compression-based.

## Our delta, stated precisely

REFACTOR already turned "hide human lemmas by inlining, then recover them" into a supervised extraction
task on set.mm. Wernhard & Zombori already compressed set.mm proof terms with TreeRePair, inferred lemma
statements as MGTs, and reported that about a third of the machine lemmas are set.mm statements. Our
contribution is neither the inlining idea nor MGT inference. It is a rediscovery benchmark for
*unsupervised* compressors. On the first 2000 set.mm theorems we hide K=30 lemmas at once (random,
low-usage and top-usage splits, 6 seeds) and inline them throughout the corpus. We infer every library
item's statement by unification and check each one with an independent Metamath checker, which rejects
299/299 label-swap and 295/295 variable-swap corruptions. We then report statement-level recall of the
hidden lemmas as a function of library size n, for Stitch, a home-grown tree RePair with parameters, a
closed-subtree miner and a hole-capable fragment miner. On that benchmark, recall is not what separates
the compressors. Full-grammar RePair recovers 28/30 and 26/30 on seed 0 (random, low) at about 7%
precision. The difference is library-size efficiency. At n=60 Stitch gets 63.3% vs 45.0% for RePair
(random) and 52.8% vs 32.2% (low), winning 6/6 runs per split. The gap narrows to 26 vs 24 of 30 by
n=150 (seed 0), and it sits in 3-5 step lemmas (74.6% vs 32.2% random). The result depends on encoding.
Under shared hypothesis names RePair beats Stitch (43.3% vs 35.3% random), so per-theorem names, the
setting RePair gets implicitly, are required for a fair comparison. None of the cited papers reports
recall of hidden human lemmas against library size, compares compressors with and without holes at
matched size, or ablates the hypothesis encoding. Our limits: one corpus prefix (mostly propositional
and early predicate calculus), a home-grown RePair rather than TreeRePair, only our own checker (no
metamath-exe or mmverify.py), and no prover-utility result. The last item is the question Wernhard 2026,
Twitch and REFACTOR each answer for their own lemmas.
