# H1 forecast: mine the first 2000 proofs of set.mm 2016, check which items became human lemmas by 2024.
# Needs data/history/targets.json from history.targets.
# usage: python -m history.forecast --system stitch|subtree|random [--iters 150] [--seed 0]
#   stitch : Stitch abstractions (arity 3, first-order, per-theorem hypothesis names)
#   subtree: frequent closed subtrees ranked by (count-1)*(size-1)
#   random : random subtrees of 2-12 steps (control)
import argparse, collections, json, random, re, sys, time, os, itertools
sys.setrecursionlimit(20000)
from history.hist import load_snap
from mmr.mmdb import ess_tree, Parser
from mmr.unify import Inferer, UnifyFail, canon_keys, canon_min, match
from mmr.verify import check, VerifyError

ap = argparse.ArgumentParser()
ap.add_argument('--system', default='stitch', choices=['stitch', 'subtree', 'random'])
ap.add_argument('--year', default='2016')
ap.add_argument('--N', type=int, default=2000)
ap.add_argument('--iters', type=int, default=150)
ap.add_argument('--arity', type=int, default=3)
ap.add_argument('--threads', type=int, default=6)
ap.add_argument('--hmode', default='unique', choices=['shared', 'unique'])
ap.add_argument('--seed', type=int, default=0)
ap.add_argument('--targets', default='data/history/targets.json')
ap.add_argument('--n', type=int, default=None, help='library size for subtree/random (default: stitch library size)')
args = ap.parse_args()

db = load_snap(args.year, args.N)
INF = Inferer(db)
EH = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
ESS = {l: ess_tree(db, t, EH[l]) for l, t in db.proofs.items()}
def size(t): return 1 + sum(size(a) for a in t[1])
def sexpr(t): return t[0] if not t[1] else '(' + t[0] + ' ' + ' '.join(sexpr(a) for a in t[1]) + ')'
def uniqH(t, k):
    l, a = t
    if re.fullmatch(r'H\d+', l): return (l + 'x%d' % k, [])
    return (l, [uniqH(x, k) for x in a])
corpus_trees = list(ESS.values())
if args.hmode == 'unique': corpus_trees = [uniqH(t, k) for k, t in enumerate(corpus_trees)]
corpus = [sexpr(t) for t in corpus_trees]

TG = json.load(open(args.targets))
NEWKEY = {TG['keys'][l]: l for l in TG['N']}
ANYKEY = TG['new_anywhere_label']
P = Parser(db)
def parse_s(s):
    tk = s.replace('(', ' ( ').replace(')', ' ) ').split(); i = 0
    def p():
        nonlocal i
        t = tk[i]; i += 1
        if t == '(':
            xs = []
            while tk[i] != ')': xs.append(p())
            i += 1; return xs
        return t
    return p()
bodies = {}; arity = {}
def subst(b, av):
    if isinstance(b, str):
        if re.fullmatch(r'#\d+', b): return av[int(b[1:])]
        return b
    return [subst(x, av) for x in b]
def beta(t):
    if isinstance(t, str):
        if t in bodies: return beta([t])
        return t
    t = [t[0] if isinstance(t[0], str) else beta(t[0])] + [beta(x) for x in t[1:]]
    h = t[0]
    if isinstance(h, list): return beta(h + t[1:])
    if h in bodies:
        k = arity[h]
        av = t[1:1 + k]
        while len(av) < k:  # partial application of an abstraction: missing args -> fresh holes
            PH[0] += 1; av.append('#P%d' % PH[0])
        r = subst(bodies[h], av); extra = t[1 + k:]
        if extra: r = (r if isinstance(r, list) else [r]) + extra
        return beta(r)
    return t
PH = [0]
def to_tree(x):
    if isinstance(x, str): return (x, [])
    if not isinstance(x[0], str): raise UnifyFail('non-symbol head')
    return (x[0], [to_tree(c) for c in x[1:]])
def eta(t, nxt):
    """partial applications: missing essential args become fresh holes."""
    l, kids = t
    kids = [eta(k, nxt) for k in kids]
    if l in db.A:
        need = sum(1 for h in db.A[l]['hyps'] if db.H[h][0] == '$e')
        while len(kids) < need: kids.append(('#%d' % nxt[0], [])); nxt[0] += 1
    return (l, kids)

def abs_tree(name):
    b = beta(bodies[name])
    t = to_tree(b)
    ren = {}; nxt = [arity[name]]
    def rn(t):
        l, kids = t
        if l.startswith('#P'):
            if l not in ren: ren[l] = '#%d' % nxt[0]; nxt[0] += 1
            l = ren[l]
        return (l, [rn(k) for k in kids])
    t = rn(t)
    return eta(t, nxt)

def analyze(tree):
    """infer -> finalize -> verify. returns dict(status, ...)."""
    try:
        res = INF.infer(tree); fin = INF.finalize(res)
    except (UnifyFail, ValueError, RecursionError) as ex:
        return dict(status='unify_fail', err=str(ex)[:80])
    try:
        dv = check(db, fin['proof'], fin['local'], fin['goal'])
    except VerifyError as ex:
        return dict(status='verify_fail', err=str(ex)[:120], fin=fin)
    keys = canon_keys(db, fin['goal'], fin['hyps'])
    return dict(status='ok', fin=fin, keys=keys, dv=sorted(dv))


tag = f'{args.system}_{args.year}_N{args.N}_i{args.iters}_a{args.arity}_s{args.seed}_{args.hmode}'
os.makedirs('results/history', exist_ok=True)
items = []   # list of (tree, meta)
if args.system == 'stitch':
    import stitch_core as sc
    scache = f'results/history/stitch_{args.year}_N{args.N}_i{args.iters}_a{args.arity}_{args.hmode}' + '.stitch.json'
    if os.path.exists(scache): j = json.load(open(scache))
    else:
        t0 = time.time()
        res = sc.compress(corpus, iterations=args.iters, max_arity=args.arity, threads=args.threads,
                          no_mismatch_check=True, no_curried_metavars=True, no_curried_bodies=True)
        j = res.json; j['_time'] = time.time() - t0; json.dump(j, open(scache, 'w'))
    absl = j['abstractions']
    bodies.update({a['name']: parse_s(a['body']) for a in absl})
    arity.update({a['name']: a['arity'] for a in absl})
    for a in absl:
        try: tree = abs_tree(a['name'])
        except (UnifyFail, RecursionError, KeyError, IndexError): tree = None
        items.append((tree, dict(uses=a['num_uses'], body=a['body'])))
    print('stitch ratio', j['compression_ratio'], 'abstractions', len(absl), 'time', j.get('_time'))
else:
    n = args.n or 150
    cnt = collections.Counter(); rep = {}; sz = {}
    def sub_walk(t):
        s = sexpr(t)
        if t[1]: cnt[s] += 1; rep[s] = t; sz[s] = size(t)
        for c in t[1]: sub_walk(c)
    for t in corpus_trees: sub_walk(t)
    if args.system == 'subtree':
        ranked = sorted((s for s in cnt if cnt[s] >= 2), key=lambda s: -(cnt[s] - 1) * (sz[s] - 1))[:n]
    else:
        rng = random.Random(args.seed); pool = sorted(s for s in cnt if 2 <= sz[s] <= 12)
        ranked = rng.sample(pool, n)
    for s in ranked: items.append((rep[s], dict(uses=cnt[s], body=s[:200])))

lib = []
for tree, meta in items:
    r = analyze(tree) if tree is not None else dict(status='unify_fail')
    rec = dict(meta, status=r['status'])
    if r['status'] == 'ok':
        rec['goal'] = ' '.join(r['fin']['goal']); rec['hyps'] = [' '.join(h) for h in r['fin']['hyps']]
        ks = r['keys']
        rec['region_new'] = sorted({NEWKEY[k] for k in ks if k in NEWKEY})
        rec['any_new'] = sorted({ANYKEY[k] for k in ks if k in ANYKEY})
        rec['steps'] = size(tree)
    lib.append(rec)

F, A = set(TG['F']), set(TG['A'])
def at(n):
    top = lib[:n]
    hitN = set(l for r in top for l in r.get('region_new', []))
    ok = [r for r in top if r['status'] == 'ok']
    return dict(n=n, verified=len(ok), recall_F=len(hitN & F), recall_A=len(hitN & A), recall_N=len(hitN),
                prec_region=sum(bool(r.get('region_new')) for r in ok), prec_any=sum(bool(r.get('any_new')) for r in ok))
summary = [at(n) for n in (25, 50, 100, 150) if n <= len(lib)] + [at(len(lib))]
print(json.dumps(dict(system=args.system, F=len(F), A=len(A), N=len(TG['N']), at=summary), indent=1))
json.dump(dict(args=vars(args), summary=summary, lib=lib), open(f'results/history/{tag}.json', 'w'), indent=1)
