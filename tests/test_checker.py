# Negative controls: the checker must reject corrupted proofs.
# Round 2 fixes: (1) the theorem's own hypotheses are passed explicitly as `local` (they used to be
# resolved through the global db.H table, which works for set.mm because labels are unique, but hid the
# frame); (2) a swap to an assertion with the SAME statement and the SAME hypotheses is not a corruption.
# The one "accepted corruption" from round 1 was exactly that: con1i's proof with id -> idALT, two
# labels for |- ( ph -> ph ) with frame [wph]. That proof is still valid, so accepting it is correct.
import random
from mmr.mmdb import load_db
from mmr.verify import check, rpn, VerifyError
db = load_db(); rng = random.Random(0)
labs = [l for l in db.proofs]
thm = [l for l in db.order if db.A[l]['tc'] == '|-']
def sig(x):
    a = db.A[x]
    return (tuple(a['stmt']), tuple(tuple(db.H[h][2]) if db.H[h][0] == '$e' else ('$f',) + tuple(db.H[h][2]) for h in a['hyps']))
rej = tot = same = 0; acc = []
for l in rng.sample(labs, 300):
    p = rpn(db.proofs[l]); a = db.A[l]
    local = {h: db.H[h] for h in a['hyps']}            # the theorem's own frame, passed explicitly
    q = list(p)
    idxs = [i for i, x in enumerate(q) if x in db.A and db.A[x]['tc'] == '|-']
    i = rng.choice(idxs); n = len(db.A[q[i]]['hyps'])
    alts = [x for x in thm if len(db.A[x]['hyps']) == n and x != q[i] and db.A[x]['idx'] < a['idx']]
    if not alts: continue
    old = q[i]; q[i] = rng.choice(alts)
    if sig(q[i]) == sig(old):
        same += 1; continue                               # equivalent swap: still a valid proof
    tot += 1
    try: check(db, q, local, [a['tc']] + a['stmt']); acc.append((l, old, q[i]))
    except VerifyError: rej += 1
print(f'corrupted proofs rejected: {rej}/{tot}  (equivalent-label swaps skipped: {same})  accepted={acc}')
# positive control with explicit local frames
ok = 0
for l, t in db.proofs.items():
    a = db.A[l]
    check(db, rpn(t), {h: db.H[h] for h in a['hyps']}, [a['tc']] + a['stmt']); ok += 1
print(f'real proofs accepted with explicit local frames: {ok}/{len(db.proofs)}')
# second corruption type: replace one variable-hypothesis step ($f, e.g. wph) by another variable of the
# same type. This exercises substitution/hypothesis matching rather than label lookup.
rng = random.Random(1); rej2 = tot2 = 0; acc2 = []
byt = {}
for v, (tc, fl) in db.vtype.items(): byt.setdefault(tc, []).append(fl)
for l in rng.sample(labs, 300):
    p = rpn(db.proofs[l]); a = db.A[l]; local = {h: db.H[h] for h in a['hyps']}
    idxs = [i for i, x in enumerate(p) if x in db.H and db.H[x][0] == '$f']
    if not idxs: continue
    q = list(p); i = rng.choice(idxs); tc = db.H[q[i]][1]
    q[i] = rng.choice([f for f in byt[tc] if f != q[i]]); tot2 += 1
    try: check(db, q, local, [a['tc']] + a['stmt']); acc2.append((l, p[i], q[i]))
    except VerifyError: rej2 += 1
print(f'variable-swap corruptions rejected: {rej2}/{tot2}  accepted={acc2[:5]}')
