#!/usr/bin/env python
# Live class demo: hide set.mm lemmas, let Stitch rediscover them, check every inferred statement,
# compare with tree RePair at the same library size, then show novel verified lemmas.
#
#   ../.venv/bin/python demo.py              live run (Stitch + RePair in parallel), saves a cache
#   ../.venv/bin/python demo.py --cached     replay the saved run instantly (no Stitch, no RePair)
#
# Options: --seed S (which 3 random lemmas), --iters N (Stitch iterations = library size, default 40),
#          --threads T, --step (press Enter between sections), --ascii, --no-color.
# No network. Everything runs from files in this folder.
import os, sys, re, json, time, argparse, collections, itertools, random, shutil, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)                      # mmdb caches and data/ are relative paths
sys.path.insert(0, HERE)
sys.setrecursionlimit(20000)

FIXED = ['syl', 'ex', 'jca']
# Audience menu for --pick: lemmas with a plain-English name. Each one was pre-run so --cached --pick works.
MENU = [('id', 'everything implies itself'),
        ('simpl', 'from "A and B", get A'),
        ('pm2.21', 'from a false statement, anything follows'),
        ('notnotb', 'double negation'),
        ('exmid', 'excluded middle: A or not A'),
        ('con34b', 'contrapositive'),
        ('anor', "De Morgan's law"),
        ('impbi', 'two implications make an iff'),
        ('alex', 'for all = not exists not'),
        ('bicom1', 'iff is symmetric')]
CACHE_DIR = os.path.join(HERE, 'results/demo_cache')

# =====================================================================================  shared setup
_CTX = {}
def ctx():
    """db, essential proof trees, usage counts. Cheap (~0.2 s) thanks to cache_db_2000.pkl."""
    if _CTX: return _CTX
    from mmr.mmdb import load_db, ess_tree
    if not os.path.exists('cache_db_2000.pkl') and not os.path.exists('data/set.mm'):
        raise SystemExit('missing data/set.mm and cache_db_2000.pkl in ' + HERE)
    db = load_db(limit_p=2000)
    EH = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
    ESS = {l: ess_tree(db, t, EH[l]) for l, t in db.proofs.items()}
    use = collections.Counter()
    def walk(t):
        if t[0] in ESS: use[t[0]] += 1
        for a in t[1]: walk(a)
    for p in ESS.values(): walk(p)
    _CTX.update(db=db, EH=EH, ESS=ESS, use=use)
    return _CTX

def size(t): return 1 + sum(size(a) for a in t[1])
def sexpr(t): return t[0] if not t[1] else '(' + t[0] + ' ' + ' '.join(sexpr(a) for a in t[1]) + ')'
ishole = lambda l: re.fullmatch(r'#\d+|H\d+(x\d+)?', l) is not None
def nsteps(t): return (0 if ishole(t[0]) else 1) + sum(nsteps(k) for k in t[1])

def hideable():
    c = ctx(); ESS, use = c['ESS'], c['use']
    return [l for l, _ in use.most_common() if size(ESS[l]) >= 2 and len(ESS[l][1]) > 0 and use[l] >= 2]

def resolve_pick(spec, ui):
    """'menu' -> ask; '3' or '3,7' -> menu entries; labels are taken as-is. Returns a list of labels."""
    if spec == 'menu':
        ui.menu()
        spec = input('  Pick a number (or a set.mm label): ').strip()
    out = []
    for x in [t for t in spec.replace(' ', ',').split(',') if t]:
        if x.isdigit() and 1 <= int(x) <= len(MENU): out.append(MENU[int(x) - 1][0])
        else: out.append(x)
    ok = set(hideable())
    bad = [l for l in out if l not in ok or l in FIXED]
    if bad or not out:
        raise SystemExit(f'Cannot hide {", ".join(bad) or "nothing"}: pick from the menu, or a lemma used 2+ times '
                         f'in the first 2000 theorems (not syl, ex or jca, which are always hidden).')
    return list(dict.fromkeys(out))

def pick_hidden(seed, n_random):
    c = ctx(); ESS, use = c['ESS'], c['use']
    cands = [l for l, _ in use.most_common() if size(ESS[l]) >= 2 and len(ESS[l][1]) > 0]
    for l in FIXED:
        if l not in cands: raise SystemExit(f'{l} is not a hideable lemma in the 2000-theorem prefix')
    pool = [l for l in cands if use[l] >= 3 and l not in FIXED]   # same pool as the 'random' split
    return FIXED + random.Random(seed).sample(pool, n_random)

def build_corpus(hidden):
    """Inline every hidden lemma everywhere; drop the hidden lemmas' own proofs; per-theorem H names."""
    c = ctx(); ESS = c['ESS']; Ls = set(hidden)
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
    trees = [expand(p) for l, p in ESS.items() if l not in Ls]
    return [uniqH(t, k) for k, t in enumerate(trees)]

# =====================================================================================  worker jobs
def stitch_job(hidden, iters, threads):
    """Runs in a child process. Returns Stitch's abstractions (first-order, arity 3)."""
    import stitch_core as sc
    corpus = [sexpr(t) for t in build_corpus(hidden)]
    t0 = time.time()
    res = sc.compress(corpus, iterations=iters, max_arity=3, threads=threads, silent=True,
                      no_mismatch_check=True, no_curried_metavars=True, no_curried_bodies=True)
    j = res.json
    return dict(abstractions=[dict(name=a['name'], body=a['body'], arity=a['arity'], uses=a['num_uses'])
                              for a in j['abstractions']],
                ratio=j['compression_ratio'], secs=time.time() - t0, corpus=len(corpus))

def repair_job(hidden, maxrank=3):
    """Runs in a child process. Tree RePair with parameters, same algorithm as baselines.py.
    Returns every rule (creation order) expanded to a pattern tree with holes, plus its usage."""
    t0 = time.time()
    corpus = build_corpus(hidden)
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
    rules = []
    def count():
        cnt = collections.Counter()
        def go(v, blocked):
            for i, c in enumerate(v.k):
                if ishole(c.l): go(c, None); continue
                d = (v.l, i, c.l)
                if rank[v.l] - 1 + rank[c.l] <= maxrank and blocked != d:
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
    while True:
        cnt = count()
        if not cnt: break
        d, c = max(cnt.items(), key=lambda kv: (kv[1], str(kv[0])))
        if c < 2: break
        name = 'R%d' % len(rules); rank[name] = rank[d[0]] - 1 + rank[d[2]]
        rules.append((name, d[0], d[1], d[2], c)); replace(d, name)
    RD = {r[0]: r for r in rules}
    def rexpand(name):
        k = [0]
        def plug(t, i, sub):
            cnt = [0]
            def go(t):
                if t[0] == '?':
                    cnt[0] += 1
                    return sub if cnt[0] - 1 == i else t
                return (t[0], [go(c) for c in t[1]])
            return go(t)
        def build(l):
            if l in RD:
                _, a, i, b, _ = RD[l]
                return plug(build(a), i, build(b))
            return (l, [('?', []) for _ in range(rank[l])])
        def num(t):
            if t[0] == '?': k[0] += 1; return ('#%d' % (k[0] - 1), [])
            return (t[0], [num(c) for c in t[1]])
        return num(build(name))
    return dict(rules=[dict(name=r[0], tree=rexpand(r[0]), count=r[4]) for r in rules], secs=time.time() - t0)

# =====================================================================================  analysis
class Analyzer:
    def __init__(s, hidden):
        from mmr.unify import Inferer, canon_keys, canon_min
        c = ctx(); s.db = db = c['db']; s.EH = c['EH']; s.use = c['use']
        s.INF = Inferer(db); s.canon_keys = canon_keys
        s.hidden = hidden
        stmt = lambda l: (['|-'] + db.A[l]['stmt'], [['|-'] + db.H[h][2] for h in db.A[l]['hyps'] if db.H[h][0] == '$e'])
        s.LKEY = {l: canon_min(db, *stmt(l)) for l in hidden}
        # visible alpha-twins: a hidden lemma whose exact statement is still visible under another name
        s.twin = {l: [] for l in hidden}
        want = {v: l for l, v in s.LKEY.items()}
        for l in db.order:
            a = db.A[l]
            if a['tc'] != '|-' or l in hidden: continue
            k = canon_min(db, *stmt(l))
            if k in want: s.twin[want[k]].append(l)
        s.stmt = stmt

    def analyze(s, tree):
        from mmr.unify import UnifyFail
        from mmr.verify import check, VerifyError
        try:
            fin = s.INF.finalize(s.INF.infer(tree))
        except (UnifyFail, ValueError, RecursionError, KeyError, IndexError) as ex:
            return dict(status='unify_fail', err=str(ex)[:80])
        try:
            check(s.db, fin['proof'], fin['local'], fin['goal'])
        except VerifyError as ex:
            return dict(status='verify_fail', err=str(ex)[:120])
        keys = s.canon_keys(s.db, fin['goal'], fin['hyps'])
        steps = nsteps(tree)
        match = [l for l in s.hidden if s.LKEY[l] in keys and steps >= 2 and not s.twin[l]]
        return dict(status='ok', goal=' '.join(fin['goal']), hyps=[' '.join(h) for h in fin['hyps']],
                    proof_len=len(fin['proof']), steps=steps, match=match, _fin=fin)

# ---- Stitch abstraction -> plain pattern tree (same as rediscover.py)
def stitch_trees(absl):
    from mmr.unify import UnifyFail
    def parse_s(x):
        tk = x.replace('(', ' ( ').replace(')', ' ) ').split(); i = 0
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
    db = ctx()['db']; PH = [0]
    def subst(b, av):
        if isinstance(b, str):
            return av[int(b[1:])] if re.fullmatch(r'#\d+', b) else b
        return [subst(x, av) for x in b]
    def beta(t):
        if isinstance(t, str):
            return beta([t]) if t in bodies else t
        t = [t[0] if isinstance(t[0], str) else beta(t[0])] + [beta(x) for x in t[1:]]
        h = t[0]
        if isinstance(h, list): return beta(h + t[1:])
        if h in bodies:
            k = arity[h]; av = t[1:1 + k]
            while len(av) < k: PH[0] += 1; av.append('#P%d' % PH[0])
            r = subst(bodies[h], av); extra = t[1 + k:]
            if extra: r = (r if isinstance(r, list) else [r]) + extra
            return beta(r)
        return t
    def to_tree(x):
        if isinstance(x, str): return (x, [])
        if not isinstance(x[0], str): raise UnifyFail('non-symbol head')
        return (x[0], [to_tree(c) for c in x[1:]])
    def eta(t, nxt):
        l, kids = t
        kids = [eta(k, nxt) for k in kids]
        if l in db.A:
            need = sum(1 for h in db.A[l]['hyps'] if db.H[h][0] == '$e')
            while len(kids) < need: kids.append(('#%d' % nxt[0], [])); nxt[0] += 1
        return (l, kids)
    out = []
    for a in absl:
        try:
            t = to_tree(beta(bodies[a['name']]))
            ren = {}; nxt = [arity[a['name']]]
            def rn(t):
                l, kids = t
                if l.startswith('#P'):
                    if l not in ren: ren[l] = '#%d' % nxt[0]; nxt[0] += 1
                    l = ren[l]
                return (l, [rn(k) for k in kids])
            out.append(eta(rn(t), nxt))
        except (UnifyFail, RecursionError, KeyError, IndexError):
            out.append(None)
    return out

# ---- novelty: is a verified statement in full set.mm, a one-step instance, or new?
def classify_novel(A, items, want=3):
    from mmr.mmdb import load_db
    from mmr.unify import canon_toks, match
    db = A.db
    full = load_db(limit_p=10**9, decode_proofs=False)      # cache_db_1000000000_nodec.pkl, statements only
    idx = collections.defaultdict(list); n_idx = 0
    for l in full.order:
        a = full.A[l]
        if a['tc'] != '|-': continue
        hy = [['|-'] + full.H[h][2] for h in a['hyps'] if full.H[h][0] == '$e']
        idx[canon_toks(full, ['|-'] + a['stmt'], hy)].append(l); n_idx += 1
    steps = []
    for l in db.order:
        a = db.A[l]
        if a['tc'] != '|-': continue
        try:
            c = A.INF.stmt_term(a['stmt']); hs = [A.INF.stmt_term(db.H[h][2]) for h in a['hyps'] if db.H[h][0] == '$e']
        except ValueError: continue
        steps.append((l, a['kind'], c, hs))
    def one_step(ct, hts, kinds, exclude=()):
        for l, k, c, hs in steps:
            if k not in kinds or l in exclude: continue
            b = {}
            if not match(c, ct, b): continue
            def ok(i, b):
                if i == len(hs): return True
                for h in hts:
                    b2 = dict(b)
                    if match(hs[i], h, b2) and ok(i + 1, b2): return True
                return False
            if ok(0, b): return l
        return None
    novel, rederived = [], []
    for it in items:
        r = it['r']; fin = r['_fin']
        g = r['goal'].split(); hy = [h.split() for h in r['hyps']]
        if g in hy or r['steps'] < 2: continue
        ct, hts = fin['cterm'], fin['hterms']
        if ct[0] == '$v': continue                                 # bare-variable conclusion: MP-chain rule
        names = sorted(set(n for k in A.canon_keys(full, g, hy) for n in idx.get(k, [])))
        if names:
            rederived.append(dict(it, names=names[:3])); continue
        if one_step(ct, hts, ('$a',)) or one_step(ct, hts, ('$p',), set(A.hidden_all)): continue
        novel.append(dict(it, names=[]))
    return novel, rederived, n_idx

# =====================================================================================  live run
def live(args, ui):
    hidden = FIXED + args.picked if args.picked else pick_hidden(args.seed, args.random)
    A = Analyzer(hidden)
    # A lemma whose exact statement also exists under another name (e.g. syl = luklem1 = tbwsyl, from
    # alternative axiom systems) would stay visible through that copy. Hide the copies too.
    twins = {l: list(A.twin[l]) for l in hidden}
    hidden_all = hidden + sorted(set(x for v in twins.values() for x in v) - set(hidden))
    A.twin = {l: [] for l in hidden}; A.hidden_all = hidden_all
    c = ctx(); db = c['db']
    res = dict(version=1, seed=args.seed, iters=args.iters, hidden=hidden, hidden_all=hidden_all, picked=args.picked,
               recorded=time.strftime('%Y-%m-%d %H:%M:%S'), host_threads=args.threads)
    res['lemmas'] = [dict(name=l, uses=c['use'][l], goal=' '.join(A.stmt(l)[0]),
                          hyps=[' '.join(h) for h in A.stmt(l)[1]], copies=twins[l]) for l in hidden]
    ui.intro(res)

    ui.header('1 · ERASE', 'Inline the hidden lemmas into every proof that used them')
    corpus = build_corpus(hidden_all)
    res['corpus'] = len(corpus)
    res['copies_uses'] = sum(c['use'][x] for x in hidden_all if x not in hidden)
    ui.erase(res)

    ui.header('2 · COMPRESS', f'Stitch learns {args.iters} abstractions; RePair runs alongside')
    import concurrent.futures as cf, multiprocessing as mp
    t0 = time.time()
    ex = cf.ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context('spawn'))
    try:
        f_rp = ex.submit(repair_job, hidden_all)
        f_st = ex.submit(stitch_job, hidden_all, args.iters, args.threads)
        ui.wait(f_st, 'Stitch: learning abstractions', t0)
        st = f_st.result()
    except KeyboardInterrupt:
        stop_pool(ex)
        raise
    except Exception as e:
        stop_pool(ex)
        raise DemoError('Stitch failed: %s: %s' % (type(e).__name__, e))
    res['stitch'] = dict(secs=st['secs'], ratio=st['ratio'], n=len(st['abstractions']))
    ui.done(f'Stitch finished in {st["secs"]:.1f} s · {len(st["abstractions"])} abstractions · '
            f'corpus compressed {st["ratio"]:.2f}x')

    # analyze Stitch library
    trees = stitch_trees(st['abstractions'])
    items = []
    for i, (a, t) in enumerate(zip(st['abstractions'], trees)):
        r = A.analyze(t) if t is not None else dict(status='unify_fail', err='beta')
        items.append(dict(idx=i + 1, uses=a['uses'], tree=sexpr(t) if t else a['body'], r=r))
    nok = sum(it['r']['status'] == 'ok' for it in items)
    nvf = sum(it['r']['status'] == 'verify_fail' for it in items)
    res['stitch'].update(verified=nok, verify_fail=nvf, no_statement=len(items) - nok - nvf)

    ui.header('3 · CHECK', 'Each hidden lemma vs the statement inferred from Stitch\'s library')
    found = {}
    for l in hidden:
        hit = next((it for it in items if l in it['r'].get('match', [])), None)
        found[l] = hit
    res['stitch_hits'] = {l: (None if h is None else dict(idx=h['idx'], uses=h['uses'], tree=h['tree'],
                              goal=h['r']['goal'], hyps=h['r']['hyps'], proof_len=h['r']['proof_len'],
                              steps=h['r']['steps'])) for l, h in found.items()}
    ui.check(res)

    ui.header('4 · BASELINE', f'Tree RePair with the same library size (n = {len(items)})')
    try:
        if not f_rp.done(): ui.wait(f_rp, 'RePair: building its grammar', t0)
        rp = f_rp.result()
    except KeyboardInterrupt:
        stop_pool(ex); raise
    except Exception as e:
        raise DemoError('RePair failed: %s: %s' % (type(e).__name__, e))
    finally:
        stop_pool(ex)
    N = len(items); first = {}; nver = 0
    for j, rule in enumerate(rp['rules']):
        if len(first) == len(hidden) and j >= N: break
        r = A.analyze(rule['tree'])
        if j < N and r['status'] == 'ok': nver += 1
        for l in r.get('match', []):
            first.setdefault(l, j + 1)
    res['repair'] = dict(secs=rp['secs'], rules=len(rp['rules']), n=N, verified_at_n=nver, first=first)
    ui.repair(res)

    ui.header('5 · BONUS', 'Lemmas Stitch found that set.mm does not have')
    rest = [it for it in items if it['r']['status'] == 'ok' and not it['r']['match']]
    rest.sort(key=lambda it: -it['uses'])
    novel, rederived, n_idx = classify_novel(A, rest)
    res['n_novel'] = len(novel)
    # show the 3 shortest statements (most readable from the back of the room)
    novel = sorted(novel, key=lambda it: (len(it['r']['goal']) + sum(map(len, it['r']['hyps'])), it['idx']))[:3]
    pack = lambda it: dict(idx=it['idx'], uses=it['uses'], tree=it['tree'], goal=it['r']['goal'],
                           hyps=it['r']['hyps'], proof_len=it['r']['proof_len'], steps=it['r']['steps'],
                           names=it['names'])
    res['novel'] = [pack(it) for it in novel]
    res['rederived'] = [pack(it) for it in rederived[:3]]
    res['n_indexed'] = n_idx
    ui.novel(res)
    res['wall_secs'] = time.time() - ui.t_start
    ui.summary(res)
    return res

# =====================================================================================  terminal UI
SYM = [('<->', '↔'), ('->', '→'), ('/\\', '∧'), ('\\/', '∨'), ('-.', '¬'), ('A.', '∀'), ('E.', '∃'),
       ('-/\\', '⊼'), ('T.', '⊤'), ('F.', '⊥')]
GREEK = dict(ph='φ', ps='ψ', ch='χ', th='θ', ta='τ', et='η', ze='ζ', si='σ', rh='ρ', mu='μ', la='λ', ka='κ')

class UI:
    def __init__(s, color=True, ascii=False, step=False, delay=0.0):
        s.c = color; s.ascii = ascii; s.step = step; s.delay = delay; s.t_start = time.time()
        s.W = max(60, min(110, shutil.get_terminal_size((100, 30)).columns))
    def col(s, code, x): return f'\033[{code}m{x}\033[0m' if s.c else x
    B = lambda s, x: s.col('1', x)
    G = lambda s, x: s.col('1;32', x)
    R = lambda s, x: s.col('1;31', x)
    Y = lambda s, x: s.col('1;33', x)
    C = lambda s, x: s.col('1;36', x)
    M = lambda s, x: s.col('1;35', x)
    D = lambda s, x: s.col('2', x)
    def out(s, x=''): print(x, flush=True)
    def pause(s):
        if s.delay: time.sleep(s.delay)
    def fmt(s, toks):
        t = toks.split()
        if t and t[0] == '|-': t = t[1:]
        if not s.ascii:
            m = dict(SYM)
            t = [m.get(x, GREEK.get(x, x)) for x in t]
        x = ' '.join(t)
        return x.replace('( ', '(').replace(' )', ')')
    def rule(s, hyps, goal):
        h = '   '.join(s.fmt(x) for x in hyps)
        return (h + '   ⊢   ' if h else '⊢   ') + s.fmt(goal) if not s.ascii else \
               (h + '   |-   ' if h else '|-   ') + s.fmt(goal)
    def header(s, title, sub):
        if s.step:
            try: input(s.D('   [Enter] ') )
            except EOFError: pass
        bar = f'  {title}  '
        s.out(); s.out(s.col('1;97;44', bar.ljust(s.W)))
        s.out(s.B('  ' + sub)); s.out()
    def menu(s):
        s.out(); s.out(s.col('1;97;45', '  YOUR PICK: WHICH LEMMA SHOULD WE HIDE?  '.ljust(s.W)))
        s.out(s.D('  syl, ex and jca are always hidden. Your lemma gets hidden with them.')); s.out()
        c = ctx(); A = Analyzer(['syl'])
        for i, (l, name) in enumerate(MENU, 1):
            g, hs = A.stmt(l)
            s.out(f'  {s.B(str(i).rjust(2))}  {s.B(l.ljust(8))} {s.D(name.ljust(42))} '
                  f'{s.rule([" ".join(h) for h in hs], " ".join(g))}  {s.D("(used %d×)" % c["use"][l])}')
        s.out()
    def intro(s, res):
        s.out(); s.out(s.col('1;97;45', '  CAN COMPRESSION REDISCOVER THE LEMMAS HUMANS WROTE?  '.ljust(s.W)))
        how = 'audience pick' if res.get('picked') else f'seed {res["seed"]}'
        s.out(s.D(f'  set.mm, first 2000 theorems · Stitch (POPL\'23) vs tree RePair · {how}'))
        s.out(); s.out(s.B('  Hidden lemmas:'))
        for L in res['lemmas']:
            tag = s.Y('fixed ') if L['name'] in FIXED else (s.M('picked') if res.get('picked') else s.C('random'))
            s.out(f'   {tag}  {s.B(L["name"].ljust(10))} {s.rule(L["hyps"], L["goal"])}')
        s.pause()
    def erase(s, res):
        tot = sum(L['uses'] for L in res['lemmas'])
        s.out(f'   {len(res["lemmas"])} lemmas erased · {tot} uses inlined · {res["corpus"]} proofs left in the corpus')
        for L in res['lemmas']:
            if L.get('copies'):
                s.out(s.D(f'   {L["name"]} also exists as {", ".join(L["copies"])} (same statement); erased those too'))
        s.out(s.D('   The compressor sees only the inlined proof trees: no names, no statements.'))
        s.pause()
    def wait(s, fut, msg, t0):
        spin = '|/-\\'; k = 0; warned = False
        while not fut.done():
            el = time.time() - t0
            if s.c and sys.stdout.isatty():
                sys.stdout.write(f'\r   {s.C(spin[k % 4])} {msg}  {s.B(f"{el:5.1f}s")} '); sys.stdout.flush()
            if el > 150 and not warned:
                s.out(); s.out(s.Y('   Slower than usual. Ctrl-C and rerun with --cached to replay the saved run.'))
                warned = True
            time.sleep(0.2); k += 1
        if s.c and sys.stdout.isatty(): sys.stdout.write('\r' + ' ' * (s.W - 1) + '\r'); sys.stdout.flush()
    def done(s, msg): s.out('   ' + s.G('✔ ') + msg)
    def check(s, res):
        lem = {L['name']: L for L in res['lemmas']}
        n = 0
        for l in res['hidden']:
            L = lem[l]; h = res['stitch_hits'][l]
            s.out(f'  {s.B("▌ " + l)}  ' + s.D(f'used {L["uses"]}× before we erased it'))
            s.out(f'     {s.D("hidden :")}  {s.rule(L["hyps"], L["goal"])}')
            if h is None:
                s.out(f'     {s.D("Stitch :")}  {s.R("✘ not in the " + str(res["stitch"]["n"]) + "-item library")}')
            else:
                n += 1
                s.out(f'     {s.D("Stitch :")}  {s.G(s.rule(h["hyps"], h["goal"]))}')
                s.out(f'     {s.D("check  :")}  {s.G("✔ PROOF VERIFIED")}   {s.G("✔ SAME STATEMENT")} {s.D("(up to renaming)")}')
                s.out(f'     {s.D("found  :")}  {s.D("item #%d, used %d×, %d-label proof · %s" % (h["idx"], h["uses"], h["proof_len"], s.short(h["tree"], s.W - 52)))}')
            s.out(); s.pause()
        st = res['stitch']
        s.out(s.B('  Stitch recovered ') + s.G(str(n)) + s.B(f' of {len(res["hidden"])} hidden lemmas.'))
        s.out(s.D(f'  {st["verified"]}/{st["n"]} library items have a verified statement'
                  + (f'; {st["verify_fail"]} REJECTED by the checker' if st['verify_fail'] else '')
                  + (f'; {st["no_statement"]} have none.' if st['no_statement'] else '.')))
    def short(s, tree, k=60):
        k = max(20, k)
        return tree if len(tree) <= k else tree[:k - 1] + '…'
    def repair(s, res):
        rp = res['repair']; N = rp['n']
        s.out(s.D(f'   RePair grammar: {rp["rules"]} rules in {rp["secs"]:.1f} s. Library = its first {N} rules.'))
        s.out()
        s.out('   ' + s.B('lemma'.ljust(12) + 'Stitch@%d'.ljust(14) % N + 'RePair@%d'.ljust(14) % N + 'RePair rules needed'))
        ns = nr = 0
        for l in res['hidden']:
            h = res['stitch_hits'][l]; f = rp['first'].get(l)
            sv = s.G('✔ #%d' % h['idx']) if h else s.R('✘')
            rv = s.G('✔ #%d' % f) if f and f <= N else s.R('✘')
            need = (f'{f}' if f else f'not in all {rp["rules"]}')
            ns += bool(h); nr += bool(f and f <= N)
            pad = lambda x, w: x + ' ' * max(0, w - len(re.sub(r'\033\[[0-9;]*m', '', x)))
            s.out('   ' + s.B(l.ljust(12)) + pad(sv, 14) + pad(rv, 14) + s.D(need))
            s.pause()
        s.out()
        s.out(s.B('  Same library size: Stitch ') + s.G(str(ns)) + s.B(', RePair ') + s.Y(str(nr)) + s.B('.'))
        s.out(s.D('  "rules needed" = where RePair\'s full grammar first contains the lemma.'))
    def novel(s, res):
        s.out(s.D(f'   Looked up in all {res["n_indexed"]:,} |- statements of full set.mm (up to renaming).'))
        s.out(s.D('   Novel = verified, 2+ steps, not in set.mm, and not one step'))
        s.out(s.D('   from an axiom or a visible theorem.'))
        if res['novel']:
            s.out(s.D(f'   {res.get("n_novel", len(res["novel"]))} novel lemmas in this library; showing the {len(res["novel"])} shortest.'))
        s.out()
        if not res['novel']: s.out(s.Y('   No novel lemma in this library.'))
        for x in res['novel']:
            s.out(f'  {s.M("★ new")}  {s.B(s.rule(x["hyps"], x["goal"]))}')
            s.out(f'         {s.G("✔ PROOF VERIFIED")} {s.D("· item #%d, used %d× · %s" % (x["idx"], x["uses"], s.short(x["tree"], s.W - 46)))}')
            s.out(); s.pause()
        if len(res['novel']) < 2 and res['rederived']:
            for x in res['rederived'][:2]:
                s.out(f'  {s.C("↺ re-derived")}  {s.B(s.rule(x["hyps"], x["goal"]))}  {s.D("= set.mm " + ", ".join(x["names"]))}')
                s.out(); s.pause()
    def summary(s, res):
        st = res['stitch']; rp = res['repair']
        ns = sum(1 for v in res['stitch_hits'].values() if v)
        nr = sum(1 for l in res['hidden'] if rp['first'].get(l, 10**9) <= rp['n'])
        s.out(s.col('1;97;42', f'  RESULT  Stitch@{st["n"]}: {ns}/{len(res["hidden"])}   '
                               f'RePair@{rp["n"]}: {nr}/{len(res["hidden"])}   novel verified lemmas: {res.get("n_novel", len(res["novel"]))}  '.ljust(s.W)))
        s.out(s.D(f'  Stitch {st["secs"]:.1f} s · RePair {rp["secs"]:.1f} s (in parallel) · wall {res["wall_secs"]:.1f} s'))
        s.out(s.D(f'  One run with {len(res["hidden"])} hidden lemmas is an illustration.'))
        s.out(s.D('  The evidence is K=30 hidden lemmas, 6 seeds, recall@n up to n=150.'))
        s.out()

class DemoError(Exception): pass

def stop_pool(ex):
    """Kill worker processes outright (a Stitch call in Rust ignores SIGINT until it returns)."""
    for p in list(getattr(ex, '_processes', {}).values()):
        try: p.kill()
        except Exception: pass
    try: ex.shutdown(wait=False, cancel_futures=True)
    except Exception: pass

def replay(res, ui):
    ui.intro(res)
    ui.header('1 · ERASE', 'Inline the hidden lemmas into every proof that used them'); ui.erase(res)
    ui.header('2 · COMPRESS', f'Stitch learns {res["iters"]} abstractions; RePair runs alongside')
    ui.out(ui.Y(f'   REPLAY of the run recorded {res["recorded"]} (no computation now).'))
    ui.done(f'Stitch finished in {res["stitch"]["secs"]:.1f} s · {res["stitch"]["n"]} abstractions · '
            f'corpus compressed {res["stitch"]["ratio"]:.2f}x')
    ui.header('3 · CHECK', 'Each hidden lemma vs the statement inferred from Stitch\'s library'); ui.check(res)
    ui.header('4 · BASELINE', f'Tree RePair with the same library size (n = {res["repair"]["n"]})'); ui.repair(res)
    ui.header('5 · BONUS', 'Lemmas Stitch found that set.mm does not have'); ui.novel(res)
    ui.summary(res)
    ui.out(ui.D(f'  (cached replay; the live run took {res["wall_secs"]:.1f} s)'))

def cache_path(seed, iters, nrand, picked=None):
    if picked:
        return os.path.join(CACHE_DIR, f'run_pick_{"+".join(picked)}_i{iters}.json')
    return os.path.join(CACHE_DIR, f'run_seed{seed}_i{iters}_r{nrand}.json')

def main():
    ap = argparse.ArgumentParser(description='mm-rediscover live demo')
    ap.add_argument('--cached', nargs='?', const='', default=None, metavar='FILE',
                    help='replay a saved run (default: the cache matching --seed/--iters)')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--iters', type=int, default=40)
    ap.add_argument('--random', type=int, default=3, help='number of random lemmas hidden besides syl, ex, jca')
    ap.add_argument('--threads', type=int, default=max(1, min(6, (os.cpu_count() or 2) - 2)))
    ap.add_argument('--step', action='store_true', help='press Enter before each section')
    ap.add_argument('--delay', type=float, default=0.15, help='pause between printed items (s)')
    ap.add_argument('--ascii', action='store_true', help='set.mm ASCII instead of logic symbols')
    ap.add_argument('--no-color', action='store_true')
    ap.add_argument('--no-save', action='store_true', help='do not overwrite the cache after a live run')
    ap.add_argument('--pick', nargs='?', const='menu', default=None, metavar='N|LABEL',
                    help='hide syl, ex, jca plus a lemma the audience picks: no value shows the menu')
    args = ap.parse_args()
    color = not args.no_color and 'NO_COLOR' not in os.environ and sys.stdout.isatty()
    ui = UI(color=color, ascii=args.ascii, step=args.step, delay=args.delay)
    args.picked = resolve_pick(args.pick, ui) if args.pick is not None else None

    if args.cached is not None:
        p = args.cached or cache_path(args.seed, args.iters, args.random, args.picked)
        if not os.path.exists(p):
            have = sorted(os.listdir(CACHE_DIR)) if os.path.isdir(CACHE_DIR) else []
            sys.exit(f'No cached run at {p}.\nAvailable: {", ".join(have) or "none"}.\n'
                     f'Make one with: ../.venv/bin/python demo.py --seed {args.seed} --iters {args.iters}')
        try:
            res = json.load(open(p))
        except (OSError, ValueError) as e:
            sys.exit(f'Cached run {p} is unreadable: {e}')
        replay(res, ui); return

    try:
        import stitch_core  # noqa: F401
    except ImportError:
        sys.exit('stitch_core is not importable. Run with ../.venv/bin/python, or use --cached.')
    try:
        res = live(args, ui)
    except KeyboardInterrupt:
        print('\n   Interrupted. Replay the saved run with: ../.venv/bin/python demo.py --cached', flush=True)
        os._exit(130)
    except DemoError as e:
        sys.exit(f'\n   {e}\n   Fallback: ../.venv/bin/python demo.py --cached')
    except Exception:
        traceback.print_exc()
        sys.exit('\n   Demo crashed (trace above). Fallback: ../.venv/bin/python demo.py --cached')
    if not args.no_save:
        os.makedirs(CACHE_DIR, exist_ok=True)
        p = cache_path(args.seed, args.iters, args.random, args.picked)
        json.dump(res, open(p, 'w'), indent=1)
        ui.out(ui.D(f'  saved replay cache: {os.path.relpath(p, HERE)}'))

if __name__ == '__main__':
    main()
