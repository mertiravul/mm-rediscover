# Hide K set.mm lemmas, compress with Stitch, infer + verify abstraction statements, measure recall.
# usage: python -m experiments.rediscover --split random --K 30 --iters 60 --arity 3 --seed 0 [--sanity]
import argparse, collections, json, random, re, sys, time, pickle, os
from mmr.mmdb import load_db, ess_tree, Parser
from mmr.unify import Inferer, UnifyFail, canon_keys, canon_min, match
from mmr.verify import check, VerifyError

ap = argparse.ArgumentParser()
ap.add_argument('--split', default='top', choices=['top', 'random', 'low'])
ap.add_argument('--K', type=int, default=30)
ap.add_argument('--iters', type=int, default=60)
ap.add_argument('--arity', type=int, default=3)
ap.add_argument('--seed', type=int, default=0)
ap.add_argument('--N', type=int, default=2000)
ap.add_argument('--threads', type=int, default=2)
ap.add_argument('--hmode', default='shared', choices=['shared', 'unique'], help='unique: host-hypothesis leaves get per-theorem names')
ap.add_argument('--sanity', action='store_true')
ap.add_argument('--fo', action='store_true', help='first-order abstractions only (no curried holes/bodies)')
ap.add_argument('--out', default=None)
args = ap.parse_args()

db = load_db(limit_p=args.N)
INF = Inferer(db)
EH = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
ESS = {l: ess_tree(db, t, EH[l]) for l, t in db.proofs.items()}

def size(t): return 1 + sum(size(a) for a in t[1])
def sexpr(t): return t[0] if not t[1] else '(' + t[0] + ' ' + ' '.join(sexpr(a) for a in t[1]) + ')'

use = collections.Counter()
def walk(t):
    if t[0] in ESS: use[t[0]] += 1
    for a in t[1]: walk(a)
for p in ESS.values(): walk(p)
cands = [l for l, _ in use.most_common() if size(ESS[l]) >= 2 and len(ESS[l][1]) > 0]
rng = random.Random(args.seed)
if args.split == 'top': L = cands[:args.K]
elif args.split == 'random': L = rng.sample([l for l in cands if use[l] >= 3], args.K)
else: L = rng.sample([l for l in cands if 3 <= use[l] <= 10], args.K)
Ls = set(L)

def expand(t, env=None):
    lab, a = t
    if env is not None and re.fullmatch(r'H\d+', lab): return env[int(lab[1:])]
    a = [expand(x, env) for x in a]
    if lab in Ls: return expand(ESS[lab], a)
    return (lab, a)

def lemma_stmt(l):
    return ['|-'] + db.A[l]['stmt'], [['|-'] + db.H[h][2] for h in EH[l]]

def lemma_terms(l):
    return INF.stmt_term(db.A[l]['stmt']), [INF.stmt_term(db.H[h][2]) for h in EH[l]]

LKEY = {l: canon_min(db, *lemma_stmt(l)) for l in L}

def instance_of(fin, l):
    """lemma l is a substitution instance of inferred statement (joint over concl+hyps, any hyp perm)."""
    import itertools
    c, hs = lemma_terms(l)
    ph = fin['hterms']
    if len(ph) > 6: return False
    for perm in itertools.permutations(range(len(hs)), len(ph)) if len(ph) <= len(hs) else []:
        b = {}
        if match(fin['cterm'], c, b) and all(match(ph[i], hs[perm[i]], b) for i in range(len(ph))):
            return True
    return False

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

# ---------- sanity: each hidden lemma's own inlined body must give back its statement ----------
if args.sanity:
    n_eq = n_gen = 0; rows = []
    for l in L:
        body = expand(ESS[l])
        r = analyze(body)
        eq = r['status'] == 'ok' and LKEY[l] in r['keys']
        gen = (not eq) and r['status'] == 'ok' and instance_of(r['fin'], l)
        n_eq += eq; n_gen += gen
        rows.append((l, r['status'], 'EQ' if eq else ('GEN' if gen else 'NO'),
                     ' '.join(r['fin']['goal']) if 'fin' in r else r.get('err')))
    for row in rows: print(*row, sep='\t')
    print(f'SANITY split={args.split} K={len(L)} exact={n_eq} more_general={n_gen} verified_ok={sum(r[1]=="ok" for r in rows)}')
    sys.exit()

# ---------- corpus + Stitch ----------
import stitch_core as sc
def uniqH(t, k):
    l, a = t
    if re.fullmatch(r'H\d+', l): return (l + 'x%d' % k, [])
    return (l, [uniqH(x, k) for x in a])
corpus_trees = [expand(p) for l, p in ESS.items() if l not in Ls]
if args.hmode == 'unique': corpus_trees = [uniqH(t, k) for k, t in enumerate(corpus_trees)]
corpus = [sexpr(t) for t in corpus_trees]
t0 = time.time()
tag = f'{args.split}_K{args.K}_i{args.iters}_a{args.arity}_s{args.seed}' + ('_fo' if args.fo else '') + ('_hu' if args.hmode == 'unique' else '')
os.makedirs('results/stitch', exist_ok=True)
scache = f'results/stitch/{tag}.stitch.json'
if os.path.exists(scache):
    j = json.load(open(scache)); st_time = j.get('_time', 0)
else:
    kw = dict(no_mismatch_check=True)
    if args.fo: kw.update(no_curried_metavars=True, no_curried_bodies=True)
    res = sc.compress(corpus, iterations=args.iters, max_arity=args.arity, threads=args.threads, **kw)
    j = res.json; st_time = time.time() - t0; j['_time'] = st_time
    json.dump(j, open(scache, 'w'))
absl = j['abstractions']
print(f'split={args.split} K={len(L)} corpus={len(corpus)} ratio={j["compression_ratio"]:.3f} abstractions={len(absl)} stitch_s={st_time:.0f}', flush=True)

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
bodies = {a['name']: parse_s(a['body']) for a in absl}
arity = {a['name']: a['arity'] for a in absl}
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

lib = []
for a in absl:
    try:
        tree = abs_tree(a['name']); r = analyze(tree)
    except (UnifyFail, RecursionError, KeyError, IndexError) as ex:
        tree = None; r = dict(status='unify_fail', err=str(ex)[:80])
    r['name'] = a['name']; r['uses'] = a['num_uses']; r['body'] = a['body']
    r['tree'] = sexpr(tree) if tree else None
    r['match'] = [l for l in L if r['status'] == 'ok' and LKEY[l] in r['keys']]
    r['gen'] = [l for l in L if r['status'] == 'ok' and l not in r['match'] and instance_of(r['fin'], l)]
    lib.append(r)

# ---------- no-holes baseline: frequent closed subtrees, count*size, same library size ----------
cnt = collections.Counter(); sz = {}; rep = {}
def sub_walk(t):
    s = sexpr(t)
    if t[1]:
        cnt[s] += 1; sz[s] = size(t); rep[s] = t
    for c in t[1]: sub_walk(c)
for t in corpus_trees: sub_walk(t)
# greedy, skip subtrees nested in an already chosen one? keep simple: top by (count-1)*(size-1), count>=2
ranked = sorted((s for s in cnt if cnt[s] >= 2), key=lambda s: -(cnt[s] - 1) * (sz[s] - 1))
base = []
for s in ranked[:len(absl)]:
    r = analyze(rep[s])
    r['match'] = [l for l in L if r['status'] == 'ok' and LKEY[l] in r['keys']]
    r['gen'] = [l for l in L if r['status'] == 'ok' and l not in r['match'] and instance_of(r['fin'], l)]
    r['body'] = s[:200]; r['uses'] = cnt[s]
    base.append(r)

def summ(lst):
    hit = set(l for r in lst for l in r['match']); hitg = hit | set(l for r in lst for l in r['gen'])
    st = collections.Counter(r['status'] for r in lst)
    return dict(n=len(lst), recall=len(hit), recall_or_general=len(hitg), status=dict(st), hits=sorted(hit),
                gen_hits=sorted(hitg - hit))
S = dict(fo=args.fo, hmode=args.hmode, split=args.split, K=len(L), iters=args.iters, arity=args.arity, seed=args.seed, hidden=L,
         uses={l: use[l] for l in L}, stitch_ratio=j['compression_ratio'], stitch_s=st_time,
         stitch=summ(lib), baseline=summ(base))
print(json.dumps({k: v for k, v in S.items() if k not in ('hidden', 'uses')}, indent=1))
out = args.out or f'results/stitch/{tag}'
os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
def ser(r):
    d = {k: v for k, v in r.items() if k not in ('fin', 'keys')}
    if 'fin' in r: d['goal'] = ' '.join(r['fin']['goal']); d['hyps'] = [' '.join(h) for h in r['fin']['hyps']]; d['proof_len'] = len(r['fin']['proof'])
    return d
json.dump(dict(summary=S, lib=[ser(r) for r in lib], base=[ser(r) for r in base]), open(out + '.json', 'w'), indent=1)
