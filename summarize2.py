# Round-2 tables from runs2/*.json: clean recall@n, precision@n, recall by hidden-lemma size, unions.
# clean hit = hidden lemma l is matched (statement alpha-equal, up to hyp permutation) by a library item
# with >= 2 steps, and l has no alpha-twin that stayed visible in the prefix. Denominator is always K.
# usage: python summarize2.py 'runs2/*_fo_hu.json'
import sys, re, json, glob, math, collections
from mmdb import load_db, ess_tree
from unify import canon_min
db = load_db()
EH = lambda l: [['|-'] + db.H[h][2] for h in db.A[l]['hyps'] if db.H[h][0] == '$e']
key = {l: canon_min(db, ['|-'] + db.A[l]['stmt'], EH(l)) for l in db.order if db.A[l]['tc'] == '|-'}
byk = collections.defaultdict(set)
for l, k in key.items(): byk[k].add(l)
EHL = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
def steps(t): return (0 if re.fullmatch(r'H\d+', t[0]) else 1) + sum(steps(k) for k in t[1])
LSTEPS = {l: steps(ess_tree(db, t, EHL[l])) for l, t in db.proofs.items()}
def bucket(l):
    s = LSTEPS[l]; return '2' if s <= 2 else ('3-5' if s <= 5 else '6+')

NS = (10, 20, 30, 40, 60)
def hits(items, hidden, clean=True):
    h = set()
    for r in items:
        if r['status'] != 'ok': continue
        if clean and (r['steps'] or 0) < 2: continue
        for l in r['match']:
            if clean and (byk[key[l]] - hidden): continue
            h.add(l)
    return h
def nprec(items, hidden):
    return sum(1 for r in items if hits([r], hidden))

def systems(D):
    S = D['systems']; out = dict(S)
    def union(a, b, n):
        return S[a][:math.ceil(n / 2)] + S[b][:n // 2]
    out['union_st_nh'] = lambda n: union('stitch', 'nohole', n)
    out['union_st_rp'] = lambda n: union('stitch', 'repair_p', n)
    out['union_st_rg'] = lambda n: union('stitch', 'repair_g', n)
    out['both2x_st_nh'] = lambda n: S['stitch'][:n] + S['nohole'][:n]     # 2n items: NOT equal size, reference only
    return out
def take(sysv, n): return sysv(n) if callable(sysv) else sysv[:n]

ORDER = ['stitch', 'nohole', 'frag', 'repair_g', 'repair_p', 'union_st_nh', 'union_st_rp', 'union_st_rg', 'both2x_st_nh']
for pat in sys.argv[1:]:
    files = sorted(glob.glob(pat))
    if not files: continue
    print(f'\n=== {pat}  ({len(files)} runs)  repair rules: {[json.load(open(f))["repair"]["rules"] for f in files]}')
    R = collections.defaultdict(lambda: collections.defaultdict(list))   # sys -> n -> [recall]
    P = collections.defaultdict(lambda: collections.defaultdict(list))
    RAW = collections.defaultdict(list); PERSEED = collections.defaultdict(list)
    B = collections.defaultdict(collections.Counter)                       # sys -> bucket counts at n=60
    nb = collections.Counter()
    for f in files:
        D = json.load(open(f)); hid = set(D['summary']['hidden']); K = len(hid)
        for l in hid: nb[bucket(l)] += 1
        for s, v in systems(D).items():
            for n in NS:
                it = take(v, n)
                R[s][n].append(len(hits(it, hid)) / K); P[s][n].append(nprec(it, hid) / n)
            it = take(v, 60)
            h = hits(it, hid); PERSEED[s].append(len(h)); RAW[s].append(len(hits(it, hid, clean=False)))
            for l in h: B[s][bucket(l)] += 1
    print('clean recall@n % (mean over runs) | precision@n % = share of the n items that are a clean hit')
    print('system        ' + ' '.join(f'R@{n:<3}' for n in NS) + ' | ' + ' '.join(f'P@{n:<3}' for n in NS) + ' | raw@60 | clean hits per run @60')
    for s in ORDER:
        if s not in R: continue
        print(f'{s:13s} ' + ' '.join(f'{100*sum(R[s][n])/len(R[s][n]):5.1f}' for n in NS) + ' | ' +
              ' '.join(f'{100*sum(P[s][n])/len(P[s][n]):5.1f}' for n in NS) +
              f' | {sum(RAW[s])/len(RAW[s]):5.1f} | {PERSEED[s]}')
    print('clean hits at n=60 by hidden-lemma size (essential steps of its own proof):  ' +
          '  '.join(f'{b}: n={nb[b]}' for b in ('2', '3-5', '6+')))
    for s in ORDER:
        if s in B: print(f'  {s:13s} ' + '  '.join(f'{b}: {B[s][b]:3d} ({100*B[s][b]/max(nb[b],1):4.1f}%)' for b in ('2', '3-5', '6+')))
    from math import comb
    def sign_p(w, l):
        n = w + l
        return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(0, min(w, l) + 1)) / 2 ** n)
    for s in ORDER[1:]:
        if s not in PERSEED: continue
        d = [a - b for a, b in zip(PERSEED['stitch'], PERSEED[s])]
        w = sum(x > 0 for x in d); l = sum(x < 0 for x in d)
        print(f'  stitch vs {s:13s} @60: per-run diff {d}  wins/losses {w}/{l}  two-sided sign p={sign_p(w, l):.3g}')
