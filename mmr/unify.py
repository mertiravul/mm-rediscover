# Statement inference for proof skeletons (Stitch abstractions) by first-order unification.
# A skeleton is (label, [kids]); leaves '#i' (Stitch holes) and 'Hk' (host hypotheses) become
# hypothesis metavariables. Output: most general (|- concl, [hyps]) + a full Metamath proof.
import itertools, re
from .mmdb import Parser, unparse

class UnifyFail(Exception): pass

class Inferer:
    def __init__(s, db):
        s.db = db; s.P = Parser(db); s.pcache = {}
        s.pool = {}
        for v, (tc, fl) in sorted(db.vtype.items()):
            s.pool.setdefault(tc, []).append(v)
        # deterministic, prefer classic names first
        pref = {'wff': ['ph', 'ps', 'ch', 'th', 'ta', 'et', 'ze', 'si', 'rh', 'mu', 'la', 'ka'],
                'setvar': ['x', 'y', 'z', 'w', 'v', 'u', 't'], 'class': ['A', 'B', 'C', 'D']}
        for tc in s.pool:
            p = [v for v in pref.get(tc, []) if v in s.pool[tc]]
            s.pool[tc] = p + sorted(v for v in s.pool[tc] if v not in p)
    def stmt_term(s, toks):
        key = tuple(toks)
        if key not in s.pcache: s.pcache[key] = s.P.parse('wff', list(toks))
        return s.pcache[key]
    def tc_of(s, t):
        if t[0] in ('$v', '?'): return t[2]
        return s.db.A[t[0]]['tc']
    # ---- unification ----
    def walk(s, t):
        while t[0] == '?' and t[1] in s.sub: t = s.sub[t[1]]
        return t
    def occurs(s, n, t):
        t = s.walk(t)
        if t[0] == '?': return t[1] == n
        if t[0] == '$v': return False
        return any(s.occurs(n, c) for c in t[1:])
    def bind(s, m, t):
        if m[2] == 'setvar' and not (t[0] in ('?', '$v') and s.tc_of(t) == 'setvar'):
            raise UnifyFail('setvar bound to non-variable')
        if m[2] != s.tc_of(t): raise UnifyFail('type clash')
        if s.occurs(m[1], t): raise UnifyFail('occurs')
        s.sub[m[1]] = t
    def unify(s, a, b):
        a = s.walk(a); b = s.walk(b)
        if a == b: return
        if a[0] == '?': return s.bind(a, b)
        if b[0] == '?': return s.bind(b, a)
        if a[0] == '$v' or b[0] == '$v' or a[0] != b[0] or len(a) != len(b): raise UnifyFail('clash %s %s' % (a[0], b[0]))
        for x, y in zip(a[1:], b[1:]): s.unify(x, y)
    def resolve(s, t):
        t = s.walk(t)
        if t[0] in ('?', '$v'): return t
        return (t[0],) + tuple(s.resolve(c) for c in t[1:])
    def fresh(s, tc):
        s.n += 1; return ('?', s.n, tc)
    def inst(s, t, m):
        if t[0] == '$v':
            if t[1] not in m: m[t[1]] = s.fresh(t[2])
            return m[t[1]]
        return (t[0],) + tuple(s.inst(c, m) for c in t[1:])
    # ---- inference ----
    def infer(s, tree):
        """tree: (label,[kids]) with leaves '#i'/'Hk'. Returns dict with concl, hyps (ordered by
        leaf name), and internal record for proof building. Raises UnifyFail."""
        s.sub = {}; s.n = 0; s.leaf = {}; nodes = []
        db = s.db
        def go(t):
            l, kids = t
            if re.fullmatch(r'#\d+|H\d+(x\d+)?', l):
                if kids: raise UnifyFail('higher-order hole application')
                if l not in s.leaf: s.leaf[l] = s.fresh('wff')
                return s.leaf[l], ('LEAF', l)
            if l not in db.A or db.A[l]['tc'] != '|-': raise UnifyFail('unknown label ' + l)
            a = db.A[l]; m = {}
            # pre-create metavars for every mandatory $f var in order
            for h in a['hyps']:
                if db.H[h][0] == '$f':
                    v = db.H[h][2][0]; m[v] = s.fresh(db.vtype[v][0])
            ehyps = [h for h in a['hyps'] if db.H[h][0] == '$e']
            if len(ehyps) != len(kids): raise UnifyFail(f'arity {l}: {len(kids)} vs {len(ehyps)}')
            recs = []
            for h, k in zip(ehyps, kids):
                ct, rec = go(k)
                s.unify(ct, s.inst(s.stmt_term(db.H[h][2]), m))
                recs.append(rec)
            concl = s.inst(s.stmt_term(a['stmt']), m)
            return concl, ('NODE', l, m, recs)
        concl, rec = go(tree)
        leaves = sorted(s.leaf, key=lambda x: (x[0] != '#', int(re.match(r'.(\d+)', x).group(1)), x))
        res = dict(concl=s.resolve(concl), hyps=[(x, s.resolve(s.leaf[x])) for x in leaves], rec=rec)
        return res
    # ---- naming + proof emission ----
    def finalize(s, res):
        """Assign real variable names to all metavars; return goal tokens, hyp tokens, rpn proof."""
        db = s.db; names = {}; used = {}
        def name(t):
            t = s.resolve(t)
            def nm(x):
                if x[0] == '?':
                    if x[1] not in names:
                        tc = x[2]; k = used.get(tc, 0); used[tc] = k + 1
                        if k >= len(s.pool.get(tc, [])):
                            # only proof-internal dummies can overflow (statement vars are named first);
                            # a dummy wff/class can be any term, so reuse the first variable. Checker re-validates.
                            if tc == 'setvar' or not s.pool.get(tc): raise UnifyFail('out of %s variables' % tc)
                            k = 0
                        names[x[1]] = ('$v', s.pool[tc][k], tc)
                    return names[x[1]]
                if x[0] == '$v': return x
                return (x[0],) + tuple(nm(c) for c in x[1:])
            return nm(t)
        concl = name(res['concl'])
        hyps = [(x, name(t)) for x, t in res['hyps']]
        def syn_rpn(t):
            if t[0] == '$v': return [db.vtype[t[1]][1]]
            out = []
            for c in t[1:]: out += syn_rpn(c)
            return out + [t[0]]
        hlab = {x: 'hyp.' + x.replace('#', 'h') for x, _ in hyps}
        def prf(rec):
            if rec[0] == 'LEAF': return [hlab[rec[1]]]
            _, l, m, recs = rec; a = db.A[l]; out = []; it = iter(recs)
            for h in a['hyps']:
                if db.H[h][0] == '$f': out += syn_rpn(name(m[db.H[h][2][0]]))
                else: out += prf(next(it))
            return out + [l]
        proof = prf(res['rec'])
        goal = ['|-'] + unparse(db, concl)
        local = {hlab[x]: ('$e', '|-', unparse(db, t)) for x, t in hyps}
        return dict(goal=goal, hyps=[['|-'] + local[hlab[x]][2] for x, _ in hyps], local=local, proof=proof,
                    cterm=concl, hterms=[t for _, t in hyps])

# ---- token-level canonical forms (alpha-equivalence up to hyp permutation) ----
def canon_toks(db, concl, hyps):
    m = {}; cnt = {}
    def r(tok):
        if tok in db.vtype:
            if tok not in m:
                tc = db.vtype[tok][0]; k = cnt.get(tc, 0); cnt[tc] = k + 1
                m[tok] = tc[0].upper() + str(k)
            return m[tok]
        return tok
    return ' '.join(r(t) for t in concl) + ' || ' + ' | '.join(' '.join(r(t) for t in h) for h in hyps)

def canon_keys(db, concl, hyps, maxperm=720):
    """All canonical strings over hyp permutations (dedup hyps)."""
    hs = []
    for h in hyps:
        if h not in hs: hs.append(h)
    keys = set()
    for i, p in enumerate(itertools.permutations(hs)):
        if i >= maxperm: break
        keys.add(canon_toks(db, concl, list(p)))
    return keys

def canon_min(db, concl, hyps):
    return min(canon_keys(db, concl, hyps))

# ---- one-way matching: is target an instance of pattern? (terms) ----
def match(p, t, b):
    if p[0] == '$v':
        if p[1] in b: return b[p[1]] == t
        if p[2] == 'setvar' and t[0] != '$v': return False
        b[p[1]] = t; return True
    if p[0] != t[0] or len(p) != len(t): return False
    return all(match(x, y, b) for x, y in zip(p[1:], t[1:]))
