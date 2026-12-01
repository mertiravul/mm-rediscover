# Utility of learned libraries: rewrite HELD-OUT set.mm theorems with each library and measure proof-length
# reduction. Held-out = the next 1000 $p theorems after the 2000-theorem training prefix (theorems 2001-3000,
# database order). Libraries are rebuilt from the SAME training run as the recall numbers (same hidden set,
# same corpus), so the libraries evaluated here are exactly the ones whose recall is reported.
#
# Systems (n = 60 library items each, except setmm):
#   stitch   : the run's 60 Stitch abstractions (results/stitch/<tag>.stitch.json), creation order
#   repair_g : home-grown tree RePair (code copied from baselines.py), first 60 rules in creation order
#   nohole   : closed frequent subtrees, top 60 by (count-1)(size-1) (as in rediscover.py), applied largest first
#   setmm    : set.mm's own K=30 hidden lemmas, as abstractions (essential proof body, $e hyps -> holes)
# All rewriting is done by stitch_core.rewrite. Items that did not infer+verify as a Metamath lemma in the
# training run (status != ok) are not allowed in final proofs: their uses are beta-inlined back out.
# Every rewritten proof is beta-expanded and checked to be identical to the input.
#
# usage: python -m experiments.utility results/stitch/random_K30_i60_a3_s0_fo_hu.json  -> results/utility_runs/<tag>.json
import sys, os, re, json, time, collections
sys.setrecursionlimit(50000)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.chdir(ROOT); sys.path.insert(0, ROOT)
from mmr.mmdb import load_db, ess_tree
import stitch_core as sc

RUN = sys.argv[1]; N_TRAIN = 2000; N_HELD = 1000; NLIB = 60
D = json.load(open(RUN)); S = D['summary']; tag = os.path.basename(RUN)[:-5]
J = json.load(open(RUN[:-5] + '.stitch.json'))
B2 = json.load(open('results/baselines/' + tag + '.json'))
assert S['hmode'] == 'unique' and S['fo']
db = load_db(limit_p=N_TRAIN + N_HELD)
P = [l for l in db.order if db.A[l]['kind'] == '$p']
TRAIN, HELD = P[:N_TRAIN], P[N_TRAIN:N_TRAIN + N_HELD]
EH = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
ESS = {l: ess_tree(db, db.proofs[l], EH[l]) for l in db.proofs}
L = S['hidden']; Ls = set(L)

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
def sexpr(t): return t[0] if not t[1] else '(' + t[0] + ' ' + ' '.join(sexpr(a) for a in t[1]) + ')'
def size(t): return 1 + sum(size(a) for a in t[1])
ishole = lambda l: re.fullmatch(r'#\d+|H\d+(x\d+)?', l) is not None

# training corpus exactly as rediscover.py / baselines.py build it
corpus = [uniqH(expand(p), k) for k, (l, p) in enumerate((l, ESS[l]) for l in TRAIN) if l not in Ls]
# held-out programs: hidden lemmas inlined (the libraries must find them), per-theorem H names (offset k)
held = [l for l in HELD if l in ESS]
held_orig = {l: uniqH(ESS[l], 10**6 + i) for i, l in enumerate(held)}
held_inl = {l: uniqH(expand(ESS[l]), 10**6 + i) for i, l in enumerate(held)}

# ---------------------------------------------------------------- Stitch library
st_abs = [sc.Abstraction(a['name'], a['body'], a['arity']) for a in J['abstractions'][:NLIB]]
st_ok = {r['name'] for r in D['lib'][:NLIB] if r['status'] == 'ok'}

# ---------------------------------------------------------------- tree RePair (copied from baselines.py)
class Nd:
    __slots__ = ('l', 'k')
    def __init__(s, l, k): s.l = l; s.k = k
def mk(t): return Nd(t[0], [mk(c) for c in t[1]])
forest = [mk(t) for t in corpus]
rank = {}
def setrank(n):
    rank[n.l] = len(n.k)
    for c in n.k: setrank(c)
for n in forest: setrank(n)
MAXRANK = 3
rules = []
def count():
    cnt = collections.Counter()
    def go(v, blocked):
        for i, c in enumerate(v.k):
            if ishole(c.l): go(c, None); continue
            d = (v.l, i, c.l)
            if rank[v.l] - 1 + rank[c.l] <= MAXRANK and blocked != d:
                cnt[d] += 1
                go(c, d if v.l == c.l else None)
            else:
                go(c, None)
    for r in forest: go(r, None)
    return cnt
def replace(d, name):
    a, i, b = d
    def go(v):
        if v.l == a and len(v.k) > i and v.k[i].l == b:
            c = v.k[i]; v.l = name; v.k = v.k[:i] + c.k + v.k[i + 1:]
        for c in v.k: go(c)
    for r in forest: go(r)
t0 = time.time()
while len(rules) < NLIB:          # only the first 60 rules (creation order) are needed for repair_g
    cnt = count()
    if not cnt: break
    d, c = max(cnt.items(), key=lambda kv: (kv[1], str(kv[0])))
    if c < 2: break
    name = 'R%d' % len(rules); rank[name] = rank[d[0]] - 1 + rank[d[2]]
    rules.append((name, d[0], d[1], d[2], c)); replace(d, name)
rep_time = time.time() - t0
RD = {r[0]: r for r in rules}
def rexpand(name):        # identical to baselines.py: rule -> pattern over original labels, holes #0.. left to right
    k = [0]
    def build(l):
        if l in RD:
            _, a, i, b, _ = RD[l]
            return plug(build(a), i, build(b))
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
# sanity: the recomputed rules are the stored repair_g library
stored = B2['systems']['repair_g']
assert len(stored) == NLIB == len(rules)
for (name, *_), r in zip(rules, stored): assert sexpr(rexpand(name))[:300] == r['tree'], name
rp_ok = {name for (name, *_), r in zip(rules, stored) if r['status'] == 'ok'}
# Stitch's canonical hole order: scanning the body right to left, the first hole seen is #0, the next new one
# #1, ... (matches the stored Stitch bodies). rewrite() panics otherwise. So when an abstraction body refers to
# an earlier abstraction X, X's arguments must be listed in X's canonical order. PERM[X][j] = the semantic
# parameter index of X's argument j. Semantic order: RePair = left-to-right in the expanded pattern;
# set.mm lemma = $e hypothesis index.
PERM = {}
def build_abs(name, sem):
    """sem: tree whose leaves ('P', m) are semantic params and whose nodes for abstractions list args in
    semantic order. Returns a stitch Abstraction with canonical holes and records PERM[name]."""
    def emit(t):
        l, kids = t
        if l == 'P': return 'P%d' % kids
        if l in PERM: kids = [kids[m] for m in PERM[l]]
        ks = [emit(k) for k in kids]
        return l if not ks else '(' + l + ' ' + ' '.join(ks) + ')'
    toks = emit(sem).replace('(', ' ( ').replace(')', ' ) ').split(); m = {}
    for t in reversed(toks):
        if re.fullmatch(r'P\d+', t) and t not in m: m[t] = len(m)
    PERM[name] = [int(t[1:]) for t, j in sorted(m.items(), key=lambda kv: kv[1])]
    body = ' '.join(('#%d' % m[t]) if t in m else t for t in toks).replace('( ', '(').replace(' )', ')')
    return sc.Abstraction(name, body, len(m))
def rule_sem(name):
    _, a, i, b, _ = RD[name]; rb = rank[b]
    bt = (b, [('P', i + j) for j in range(rb)])
    kids = []
    for sl in range(rank[a]):
        kids.append(bt if sl == i else ('P', sl if sl < i else sl + rb - 1))
    return (a, kids)
rp_abs = [build_abs(name, rule_sem(name)) for name, *_ in rules]
for ab in rp_abs: assert ab.arity == rank[ab.name]

# ---------------------------------------------------------------- closed subtrees (as rediscover.py)
cnt = collections.Counter(); sz = {}
def sub_walk(t):
    s = sexpr(t)
    if t[1]: cnt[s] += 1; sz[s] = size(t)
    for c in t[1]: sub_walk(c)
for t in corpus: sub_walk(t)
ranked = sorted((s for s in cnt if cnt[s] >= 2), key=lambda s: -(cnt[s] - 1) * (sz[s] - 1))[:NLIB]
storedb = D['base']
assert len(storedb) == len(ranked)
for s, r in zip(ranked, storedb): assert s[:200] == r['body']
nh_names = {s: 'C%d' % i for i, s in enumerate(ranked)}
nh_ok = {nh_names[s] for s, r in zip(ranked, storedb) if r['status'] == 'ok'}
nh_abs = [sc.Abstraction(nh_names[s], s, 0) for s in sorted(ranked, key=lambda s: (-sz[s], ranked.index(s)))]

# ---------------------------------------------------------------- set.mm's own hidden lemmas
def hsem(t):
    l, a = t
    if re.fullmatch(r'H\d+', l): return ('P', int(l[1:]))
    return (('L_' + l) if l in Ls else l, [hsem(x) for x in a])   # hidden-lemma refs use abstraction names
sm_abs = [build_abs('L_' + l, hsem(ESS[l])) for l in sorted(L, key=lambda l: db.A[l]['idx'])]  # db order = dependency order
sm_ok = {a.name for a in sm_abs}
for ab in st_abs:      # Stitch's own bodies are already canonical
    toks = re.findall(r'#\d+', ab.body); seen = []
    for t in reversed(toks):
        if t not in seen: seen.append(t)
    assert seen == ['#%d' % j for j in range(len(seen))], ab.body

# ---------------------------------------------------------------- rewrite + post-process + check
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
def to_tree(x):
    if isinstance(x, str): return (x, [])
    h = x[0]
    if isinstance(h, list):      # flatten curried head ((f a) b) -> (f a b)
        ht = to_tree(h); return (ht[0], ht[1] + [to_tree(c) for c in x[1:]])
    return (h, [to_tree(c) for c in x[1:]])
def make_inliner(abs_list):
    bodies = {a.name: (to_tree(parse_s(a.body)), a.arity) for a in abs_list}
    def subst(b, av):
        l, kids = b
        if re.fullmatch(r'#\d+', l): return av[int(l[1:])]
        return (l, [subst(k, av) for k in kids])
    def inline(t, which):
        l, kids = t
        kids = [inline(k, which) for k in kids]
        if l in bodies and l in which:
            b, ar = bodies[l]; assert len(kids) >= ar, (l, len(kids), ar)
            r = subst(b, kids[:ar]); extra = kids[ar:]
            if extra: r = (r[0], r[1] + extra)
            return inline(r, which)
        return (l, kids)
    return inline

# semantic check: each built abstraction, applied and fully inlined, is exactly the intended pattern
def qtree(t, f):
    l, kids = t
    m = f(l)
    return (m, []) if m else (l, [qtree(k, f) for k in kids])
inl_rp = make_inliner(rp_abs); names_rp = {a.name for a in rp_abs}
for ab in rp_abs:
    app = (ab.name, [('Q%d' % m, []) for m in PERM[ab.name]])
    want = qtree(rexpand(ab.name), lambda l: ('Q' + l[1:]) if re.fullmatch(r'#\d+', l) else None)
    assert inl_rp(app, names_rp) == want, ab.name
inl_sm = make_inliner(sm_abs); names_sm = {a.name for a in sm_abs}
for ab in sm_abs:
    app = (ab.name, [('Q%d' % m, []) for m in PERM[ab.name]])
    want = qtree(expand(ESS[ab.name[2:]]), lambda l: ('Q' + l[1:]) if re.fullmatch(r'H\d+', l) else None)
    assert inl_sm(app, names_sm) == want, ab.name

def run_system(name, abs_list, ok):
    t0 = time.time()
    progs = [sexpr(held_inl[l]) for l in held]
    skipped = []
    try:
        rw = sc.rewrite(progs, abs_list).rewritten
    except sc.StitchException:
        # stitch_core's rewrite panicked (an internal cost assertion; seen once, top split). Fallback: rewrite
        # one abstraction at a time in the same order, earlier abstraction names acting as primitives, and
        # skip any abstraction that panics on its own. Recorded in the output.
        rw = progs
        for ab in abs_list:
            try: rw = sc.rewrite(rw, [ab]).rewritten
            except sc.StitchException: skipped.append(ab.name)
    inline = make_inliner(abs_list)
    allnames = {a.name for a in abs_list}
    per = {}; used = collections.Counter(); bad = 0
    for l, p, r in zip(held, progs, rw):
        t = to_tree(parse_s(r))
        # soundness: fully expanding the rewrite gives back the input exactly
        if sexpr(inline(t, allnames)) != p: bad += 1
        t2 = inline(t, allnames - ok)          # unverified items may not appear in a proof
        def walk(x):
            if x[0] in allnames: used[x[0]] += 1
            for k in x[1]: walk(k)
        walk(t2)
        per[l] = size(t2)
        # same check after partial inlining
        if sexpr(inline(t2, allnames)) != p: bad += 1
    return dict(len=per, roundtrip_fail=bad, items=len(abs_list), items_ok=len(ok & allnames),
                items_used=len(used), skipped=skipped, secs=round(time.time() - t0, 1))

res = dict(run=RUN, tag=tag, split=S['split'], seed=S['seed'], hidden=L, held=held,
           held_range=[HELD[0], HELD[-1]], n_held=len(held), repair_secs=round(rep_time, 1),
           inlined={l: size(held_inl[l]) for l in held}, original={l: size(held_orig[l]) for l in held},
           uses_hidden={l: any(x in Ls for x in sexpr(ESS[l]).replace('(', ' ').replace(')', ' ').split()) for l in held},
           systems={})
res['systems']['stitch'] = run_system('stitch', st_abs, st_ok)
res['systems']['stitch_all'] = run_system('stitch_all', st_abs, {a.name for a in st_abs})
res['systems']['repair_g'] = run_system('repair_g', rp_abs, rp_ok)
res['systems']['nohole'] = run_system('nohole', nh_abs, nh_ok)
# equal-size check against set.mm's K=30: the first 30 items of the two learned libraries
res['systems']['stitch30'] = run_system('stitch30', st_abs[:30], st_ok)
res['systems']['repair_g30'] = run_system('repair_g30', rp_abs[:30], rp_ok)
res['systems']['setmm'] = run_system('setmm', sm_abs, sm_ok)
os.makedirs('results/utility_runs', exist_ok=True)
json.dump(res, open('results/utility_runs/%s.json' % tag, 'w'))
tot = sum(res['inlined'].values())
print(tag, 'held=%d' % len(held), 'repair_s=%.0f' % rep_time,
      {k: (round(1 - sum(v['len'].values()) / tot, 4), v['roundtrip_fail'], v['items_ok'], v['items_used'], v['secs'])
       for k, v in res['systems'].items()},
      'orig=%.4f' % (1 - sum(res['original'].values()) / tot), flush=True)
