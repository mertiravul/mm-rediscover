# history: does compression forecast the lemmas people add later?

The main experiment hides lemmas that already exist and asks whether compression finds them again. This
folder asks the harder, forward-looking version on set.mm's real history, plus one natural experiment.
Both were shown in the class talk. They are one snapshot and one list each, so treat them as exploratory.

```
./fetch_history.sh                         # set.mm 2016, 2022-07, 2022, 2024 (pinned commits) + savask's list
python -m history.targets                  # -> data/history/targets.json (about 5 min)
python -m history.forecast --system stitch
python -m history.forecast --system subtree
python -m history.forecast --system random --seed 0     # seeds 0-4
python -m history.savask                   # -> results/history/savask.json
```

## H1: forecasting from 2016

Freeze set.mm at the end of 2016 and take its first 2000 proofs (roughly the same part of set.mm as
the main experiment). Mine 150 items with Stitch, then look at set.mm at the end of 2024.

Targets (`history/targets.py`), over the 1910 theorems of 2024 that fall in the same part of set.mm:

| set | definition | size |
|---|---|---|
| N | statement not in set.mm 2016 | 285 |
| F | in N and used at least 3 times by 2024 (the targets) | 155 |
| A | in N and used by a proof of a theorem that already existed in 2016 | 144 |
| F and A | | 107 |

Result at 150 items (`history/forecast.py`, exact statement match up to renaming):

| system | checked items | hits in F | new anywhere in set.mm 2024 |
|---|---|---|---|
| Stitch | 146 | 6 (3.9%) | 9 |
| closed subtrees | 150 | 3 | 9 |
| random subtrees, 5 seeds | 150 | 0.4 (mean) | 2.2 (mean) |

Stitch's hits are `sylg`, `dfnot`, `biancomi`, `nsyl5`, `aleximi` and `ala1`.

107 of the 155 future lemmas (69%) were used to shorten proofs of theorems that already existed in 2016.
So the redundancy they remove was already in the 2016 proofs, yet compression proposes almost none of
them. The same pipeline recovers most *hidden* lemmas, so finding a lemma that was once there is much easier
than predicting one nobody has written yet.

## savask: candidates shown to people

On 2022-07-05 a set.mm contributor (savask) posted about 120 lemma candidates to the Metamath mailing list
([gist](https://gist.github.com/savask/13649ae9f1114544dd3d79f3ba01622f)). They were mined automatically
as repeated label sequences of 2-7 steps in compressed proofs, ranked by (length - 1) x (number of theorems).

`history/savask.py` rebuilds each candidate's proof skeleton, infers its most general statement with the
same unification step as the main experiment, checks it, and looks the statement up in set.mm before the
post (2022-07-04), at the end of 2022 and at the end of 2024.

- All 120 candidates give a checked statement. 7 already existed as theorems.
- 18 of the other 113 (16%) are theorems by the end of 2024, 17 of them already by the end of 2022.

Most adoptions came within six months of the post, so the list probably prompted them, though some may have
been added independently. For a rough comparison, 9 of Stitch's 146 items in H1 (6%) became theorems with no
one showing them to anyone. The two are different corpora and years, so this is not a controlled comparison.
