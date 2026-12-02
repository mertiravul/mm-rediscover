# Round-2 baselines on the SAME hidden set and corpus as a finished rediscover.py run.
#   repair_g : tree RePair with parameters (digram replacement), first n rules in creation order
#   repair_p : tree RePair run to exhaustion, rules ranked by derivation savings, top n
#   frag     : hole-capable fragment miner (<= 4 steps, no rewriting), failures skip slots
# Every rule is expanded to a pattern with holes and pushed through the same infer -> verify -> match
# pipeline as Stitch. Output: results/baselines/<tag>.json with ordered per-item records for every system.
# usage: python -m experiments.baselines results/stitch/random_K30_i60_a3_s0_fo_hu.json [--maxrank 3] [--allrules]
import sys, os, re, json, time, collections, argparse
sys.setrecursionlimit(20000)
from mmr.mmdb import load_db, ess_tree
from mmr.unify import Inferer, UnifyFail, canon_keys, canon_min
from mmr.verify import check, VerifyError

ap = argparse.ArgumentParser()
ap.add_argument('run')
ap.add_argument('--maxrank', type=int, default=3)
ap.add_argument('--frag', type=int, default=4)
ap.add_argument('--outdir', default='results/baselines')
ap.add_argument('--allrules', action='store_true', help='keep every RePair rule in repair_g (creation order), so the full grammar can be scored')
args = ap.parse_args()
D = json.load(open(args.run)); S = D['summary']
db = load_db(limit_p=2000); INF = Inferer(db)
EH = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
ESS = {l: ess_tree(db, t, EH[l]) for l, t in db.proofs.items()}
L = S['hidden']; Ls = set(L); N = S['stitch']['n']

def expand(t, env=None):
    lab, a = t
    if env is not None and re.fullmatch(r'H\d+', lab): return env[int(lab[1:])]
    a = [expand(x, env) for x in a]
    if lab in Ls: return expand(ESS[lab], a)
    return (lab, a)
def uniqH(t, k):
    l, a = t
    if re.fullmatch(r'H\d+', l): return (l + 'x%d' % k, [])
    return (l, [uniqH(x, k) for x in a])
LKEY = {l: canon_min(db, ['|-'] + db.A[l]['stmt'], [['|-'] + db.H[h][2] for h in EH[l]]) for l in L}
corpus = [expand(p) for l, p in ESS.items() if l not in Ls]
if S.get('hmode') == 'unique': corpus = [uniqH(t, k) for k, t in enumerate(corpus)]
ishole = lambda l: re.fullmatch(r'#\d+|H\d+(x\d+)?', l) is not None
def nsteps(t): return (0 if ishole(t[0]) else 1) + sum(nsteps(k) for k in t[1])

def analyze(tree):
    try:
        res = INF.infer(tree); fin = INF.finalize(res)
        check(db, fin['proof'], fin['local'], fin['goal'])
    except (UnifyFail, ValueError, RecursionError, KeyError) as ex:
        return dict(status='unify_fail')
    except VerifyError:
        return dict(status='verify_fail')
    keys = canon_keys(db, fin['goal'], fin['hyps'])
    return dict(status='ok', match=[l for l in L if LKEY[l] in keys], goal=' '.join(fin['goal']),
                hyps=[' '.join(h) for h in fin['hyps']])

def sexpr(t): return t[0] if not t[1] else '(' + t[0] + ' ' + ' '.join(sexpr(a) for a in t[1]) + ')'
def record(tree, **kw):
    r = analyze(tree); r['steps'] = nsteps(tree); r['tree'] = sexpr(tree); r.update(kw); return r

# ------------------------------------------------------------------ tree RePair with parameters
t0 = time.time()
class Nd:
    __slots__ = ('l', 'k')
    def __init__(s, l, k): s.l = l; s.k = k
def mk(t): return Nd(t[0], [mk(c) for c in t[1]])
forest = [mk(t) for t in corpus]
rank = {}          # label -> number of children
def setrank(n):
    rank[n.l] = len(n.k)
    for c in n.k: setrank(c)
for n in forest: setrank(n)
rules = []         # (name, a, i, b)  N(x..) = a(..., b(...), ...)
def count():
    """non-overlapping digram counts, preorder; an occurrence (v,i,c) with a==b consumes c as a parent."""
    cnt = collections.Counter()
    def go(v, blocked):
        for i, c in enumerate(v.k):
            if ishole(c.l): go(c, None); continue
            d = (v.l, i, c.l)
            if rank[v.l] - 1 + rank[c.l] <= args.maxrank and blocked != d:
                cnt[d] += 1
                go(c, d if v.l == c.l else None)   # same-label chain: c may not start the same digram
            else:
                go(c, None)
    # NOTE: blocked marks only the identical digram on the child; matches replace() below.
    for r in forest: go(r, None)
    return cnt
def replace(d, name):
    a, i, b = d
    def go(v):
        if v.l == a and len(v.k) > i and v.k[i].l == b:
            c = v.k[i]; v.l = name; v.k = v.k[:i] + c.k + v.k[i + 1:]
        for c in v.k: go(c)
    for r in forest: go(r)
it = 0
while True:
    cnt = count()
    if not cnt: break
    d, c = max(cnt.items(), key=lambda kv: (kv[1], str(kv[0])))
    if c < 2: break
    name = 'R%d' % len(rules); rank[name] = rank[d[0]] - 1 + rank[d[2]]
    rules.append((name, d[0], d[1], d[2], c)); replace(d, name); it += 1
rep_time = time.time() - t0
RD = {r[0]: r for r in rules}
def rexpand(name):
    """rule -> pattern tree over original labels; parameters become holes #0.. left to right."""
    k = [0]
    def build(l):
        # returns tree with fresh holes for every parameter position
        if l in RD:
            _, a, i, b, _ = RD[l]
            ta = build(a); tb = build(b)
            # ta's i-th hole (in order) is replaced by tb
            return plug(ta, i, tb)
        return (l, [('?', []) for _ in range(rank[l])])
    def plug(t, i, sub):
        cnt = [0]
        def go(t):
            if t[0] == '?':
                cnt[0] += 1
                return sub if cnt[0] - 1 == i else t
            return (t[0], [go(c) for c in t[1]])
        return go(t)
    t = build(name)
    def num(t):
        if t[0] == '?': k[0] += 1; return ('#%d' % (k[0] - 1), [])
        return (t[0], [num(c) for c in t[1]])
    return num(t)
# derivation usage of each rule in the final grammar (how often it is expanded when deriving the corpus)
direct = collections.Counter()
def walk(v):
    if v.l in RD: direct[v.l] += 1
    for c in v.k: walk(c)
for r in forest: walk(r)
usage = collections.Counter(direct)
for name, a, i, b, _ in reversed(rules):    # later rules reference earlier ones
    for sym in (a, b):
        if sym in RD: usage[sym] += usage[name]
esize = {}
for name, a, i, b, _ in rules:
    esize[name] = (esize.get(a, 1) if a in RD else 1) + (esize.get(b, 1) if b in RD else 1)
sav = {n: usage[n] * (esize[n] - 1) - esize[n] for n in RD}
greedy = [r[0] for r in (rules if args.allrules else rules[:N])]
pruned = sorted(RD, key=lambda n: (-sav[n], n))[:N]
rep_g = [record(rexpand(n), rule=n, uses=usage[n]) for n in greedy]
rep_p = [record(rexpand(n), rule=n, uses=usage[n], sav=sav[n]) for n in pruned]

# ------------------------------------------------------------------ fragment baseline (no rewriting)
t1 = time.time()
def frags(t, budget):
    l, kids = t
    if ishole(l) or budget < 1: return
    def rec(i, used, acc):
        if i == len(kids):
            yield (l, tuple(acc)), used; return
        yield from rec(i + 1, used, acc + [('?', ())])
        for f, n in frags(kids[i], budget - used):
            yield from rec(i + 1, used + n, acc + [f])
    yield from rec(0, 1, [])
fc = collections.Counter(); fn = {}
def fwalk(t):
    for f, n in frags(t, args.frag):
        if n >= 2: fc[f] += 1; fn[f] = n
    for k in t[1]: fwalk(k)
for t in corpus: fwalk(t)
def f2t(f, c):
    l, kids = f
    if l == '?': c[0] += 1; return ('#%d' % (c[0] - 1), [])
    return (l, [f2t(k, c) for k in kids])
# ranking = the best variant on seed 7 ("cclosed": drop f if a one-step extension has the same
# count, then rank by count). Chosen to be generous to the baseline.
def cuts(f, root=True):
    l, kids = f
    if l == '?': return
    if not root and all(k[0] == '?' for k in kids): yield ('?', ())
    for i, k in enumerate(kids):
        for k2 in cuts(k, False): yield (l, kids[:i] + (k2,) + kids[i + 1:])
nonclosed = set()
for g in fc:
    for f in cuts(g):
        if f in fc and fc[f] == fc[g]: nonclosed.add(f)
frag = []
for f in sorted((f for f in fc if fc[f] >= 2 and f not in nonclosed), key=lambda f: (-fc[f], -fn[f], str(f))):
    if len(frag) >= N: break
    r = record(f2t(f, [0]), uses=fc[f])
    if r['status'] == 'ok': frag.append(r)     # generous: failures do not use a slot
frag_time = time.time() - t1

def slim(r, src):
    return dict(status=r.get('status'), match=r.get('match', []), steps=r.get('steps') if 'steps' in r else
                sum(1 for x in (r.get('tree') or r.get('body') or '').replace('(', ' ').replace(')', ' ').split()
                    if not ishole(x)), goal=r.get('goal'), hyps=r.get('hyps'), tree=r.get('tree') or r.get('body') or '')
out = dict(run=args.run, summary={k: S.get(k, 'shared' if k == 'hmode' else None) for k in ('split', 'seed', 'K', 'iters', 'fo', 'hmode', 'hidden')},
           maxrank=args.maxrank, allrules=args.allrules, repair=dict(rules=len(rules), secs=round(rep_time, 1)), frag_secs=round(frag_time, 1),
           systems=dict(stitch=[slim(r, 's') for r in D['lib']], nohole=[slim(r, 'b') for r in D['base']],
                        repair_g=[slim(r, 'g') for r in rep_g], repair_p=[slim(r, 'p') for r in rep_p],
                        frag=[slim(r, 'f') for r in frag]))
os.makedirs(args.outdir, exist_ok=True)
tag = os.path.basename(args.run)[:-5] + ('_r%d' % args.maxrank if args.maxrank != 3 else '')
json.dump(out, open(os.path.join(args.outdir, '%s.json' % tag), 'w'), indent=0)
hits = {k: len(set(l for r in v for l in r['match'])) for k, v in out['systems'].items()}
print(tag, 'rules=%d repair_s=%.0f frag_s=%.0f' % (len(rules), rep_time, frag_time), hits, flush=True)
