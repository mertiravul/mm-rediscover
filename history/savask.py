# savask: on 2022-07-05 a set.mm contributor (savask) posted ~120 lemma candidates to the Metamath mailing
# list, mined automatically as repeated label sequences in compressed proofs. Which became theorems?
# Each candidate's proof skeleton is rebuilt, its most general statement inferred and checked, and the
# statement looked up in set.mm as of 2022-07-04 (before the post), 2022-12-31 and 2024-12-31.
# usage: python -m history.savask  -> results/history/savask.json
import sys, json, ast, collections
sys.setrecursionlimit(100000)
from history.hist import load_snap
from mmr.unify import Inferer, UnifyFail, canon_min
from mmr.verify import check, VerifyError
cands = [ast.literal_eval(l.strip()) for l in open('data/savask/lemmata.txt') if l.strip()]
db = load_snap('2022jul', 10**9, decode_proofs=False); INF = Inferer(db)
def ess_arity(l): return sum(1 for h in db.A[l]['hyps'] if db.H[h][0] == '$e')
def build(seq):
    st = []; nh = [0]
    for l in seq:
        k = ess_arity(l)
        args = st[len(st) - k:] if k else []
        missing = k - len(args)
        if k: del st[len(st) - len(args):]
        holes = []
        for _ in range(missing): holes.append(('#%d' % nh[0], [])); nh[0] += 1
        st.append((l, holes + args))
    if len(st) != 1: raise ValueError('stack %d' % len(st))
    return st[0]
from history.targets import scan, V, key, S
a0, o0, vt0 = scan('data/history/set_2022jul.mm'); v0 = V(vt0)
K0 = set()
for l in o0:
    if a0[l][1][0] == '|-':
        try: K0.add(key(v0, a0[l][1], a0[l][2]))
        except Exception: pass
s22 = set(S(2022)['K'].values()); s24 = S(2024); K24 = {}
for l, k in s24['K'].items(): K24.setdefault(k, l)
rows = []
for seq, score in cands:
    try:
        tree = build(seq); res = INF.infer(tree); fin = INF.finalize(res)
        check(db, fin['proof'], fin['local'], fin['goal'])
        k = canon_min(db, fin['goal'], fin['hyps'])
        rows.append(dict(seq=seq, score=score, goal=' '.join(fin['goal']), hyps=[' '.join(h) for h in fin['hyps']],
                         existed=k in K0, added_2022=(k in s22 and k not in K0),
                         added_2024=(k in K24 and k not in K0), label24=K24.get(k)))
    except Exception as ex:
        rows.append(dict(seq=seq, score=score, err=str(ex)[:80]))
ok = [r for r in rows if 'goal' in r]
print('candidates', len(rows), 'inferred', len(ok), 'already existed', sum(r['existed'] for r in ok), 'added by 2024', sum(r['added_2024'] for r in ok),
      'of those, already by 2022-12-31', sum(r['added_2024'] and r['added_2022'] for r in ok))
for r in ok:
    if r['added_2024']: print('  ADDED', r['label24'], r['seq'], r['score'])
json.dump(rows, open('results/history/savask.json', 'w'), indent=1)
