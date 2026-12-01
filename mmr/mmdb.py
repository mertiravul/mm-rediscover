# Full set.mm reader for the prefix: frames ($f/$e/$d), full proof trees, statement parser.
# Tree = (label, [children]) with ALL mandatory args (syntax + essential), in frame order.
import re, sys, pickle, os

class DB:
    def __init__(s):
        s.A = {}        # assertion label -> dict
        s.H = {}        # hyp label -> (kind, tc, toks)
        s.order = []    # assertion labels in order
        s.vtype = {}    # var -> (tc, flabel)   (last $f seen; set.mm is consistent)
        s.consts = set()
        s.syn = []      # syntax axioms (label) with tc != '|-'
        s.proofs = {}   # $p label -> full tree

def tokens(path):
    txt = open(path).read()
    txt = re.sub(r'\$\((.|\n)*?\$\)', '', txt)
    return txt.split()

def load(path='data/set.mm', limit_p=2000, decode_proofs=True):
    T = tokens(path); i = 0; db = DB()
    scope = [dict(v=set(), f=[], e=[], d=[])]   # f/e: ordered list of labels
    nP = 0
    while i < len(T):
        t = T[i]
        if t == '${': scope.append(dict(v=set(), f=[], e=[], d=[])); i += 1; continue
        if t == '$}': scope.pop(); i += 1; continue
        if t in ('$c', '$v', '$d'):
            j = T.index('$.', i); body = T[i+1:j]; i = j+1
            if t == '$c': db.consts |= set(body)
            elif t == '$v': scope[-1]['v'] |= set(body)
            else: scope[-1]['d'].append(body)
            continue
        lab = t; kw = T[i+1]; j = i+2; stmt = []
        while T[j] not in ('$.', '$='): stmt.append(T[j]); j += 1
        proof = None
        if T[j] == '$=':
            k = T.index('$.', j); proof = T[j+1:k]; j = k
        i = j+1
        if kw == '$f':
            db.H[lab] = ('$f', stmt[0], stmt[1:]); scope[-1]['f'].append(lab)
            db.vtype[stmt[1]] = (stmt[0], lab); continue
        if kw == '$e':
            db.H[lab] = ('$e', stmt[0], stmt[1:]); scope[-1]['e'].append(lab); continue
        # assertion: build mandatory frame
        ess = [h for sc in scope for h in sc['e']]
        vs = set(x for h in ess for x in db.H[h][2]) | set(stmt[1:])
        allh = [h for sc in scope for h in (sc['f'] + sc['e'])]
        # order of appearance: we need interleaved order; keep per-scope order of declaration
        allh = sorted(allh, key=lambda h: db._pos[h]) if hasattr(db, '_pos') else allh
        mand = [h for h in allh if db.H[h][0] == '$e' or db.H[h][2][0] in vs]
        mvars = set(db.H[h][2][0] for h in mand if db.H[h][0] == '$f')
        dv = set()
        for sc in scope:
            for d in sc['d']:
                for a in d:
                    for b in d:
                        if a < b and a in mvars and b in mvars: dv.add((a, b))
        db.A[lab] = dict(kind=kw, tc=stmt[0], stmt=stmt[1:], hyps=mand, dv=dv, idx=len(db.order))
        db.order.append(lab)
        if kw == '$a' and stmt[0] != '|-': db.syn.append(lab)
        if kw == '$p':
            nP += 1
            if not decode_proofs: pass
            else:
              try: db.proofs[lab] = decode(db, proof, mand)
              except Exception as ex: print('decode fail', lab, ex, file=sys.stderr)
            if nP >= limit_p: break
    return db

def _attach_pos(path):
    pass

def decode(db, proof, mand):
    def arity(l): return len(db.A[l]['hyps']) if l in db.A else 0
    stack = []
    def push(l):
        a = arity(l)
        args = stack[len(stack)-a:] if a else []
        if a: del stack[len(stack)-a:]
        stack.append((l, args))
    if proof[0] == '(':
        k = proof.index(')'); plabs = list(mand) + proof[1:k]; s = ''.join(proof[k+1:])
        saved = []; n = 0
        for ch in s:
            if ch == 'Z': saved.append(stack[-1]); continue
            if 'U' <= ch <= 'Y': n = n*5 + (ord(ch)-ord('U')+1); continue
            n = n*20 + (ord(ch)-ord('A')+1); idx = n-1; n = 0
            if idx < len(plabs): push(plabs[idx])
            else: stack.append(saved[idx-len(plabs)])
    else:
        for l in proof: push(l)
    assert len(stack) == 1
    return stack[0]

# ---------- order-of-appearance fix: hyps must be in database order ----------
def load_db(path='data/set.mm', limit_p=2000, cache=True, decode_proofs=True):
    cf = f'cache_db_{limit_p}' + ('' if decode_proofs else '_nodec') + '.pkl'
    if cache and os.path.exists(cf):
        db = DB(); db.__dict__.update(pickle.load(open(cf, 'rb'))); return db
    # first pass: positions of every $f/$e label
    T = tokens(path); pos = {}
    for k in range(len(T)-1):
        if T[k+1] in ('$f', '$e'): pos[T[k]] = k
    DB._pos = pos
    db = load(path, limit_p, decode_proofs)
    db.full_count = len(db.proofs)
    if cache: pickle.dump(db.__dict__, open(cf, 'wb'))
    return db

# ---------- statement parser (syntax axioms) -> term trees same shape as syntax proofs ----------
class Parser:
    def __init__(s, db):
        s.db = db
        s.byfirst = {}
        for l in db.syn:
            a = db.A[l]; pat = a['stmt']
            f0 = pat[0]
            key = ('c', f0) if f0 in db.consts else ('v', db.vtype[f0][0])
            s.byfirst.setdefault(key, []).append(l)
    def parse(s, tc, toks):
        memo = {}; db = s.db
        def P(tc, i):
            if (tc, i) in memo: return memo[(tc, i)]
            memo[(tc, i)] = []
            out = []
            if i < len(toks):
                t = toks[i]
                if t in db.vtype and db.vtype[t][0] == tc: out.append((('$v', t, tc), i+1))
                cands = s.byfirst.get(('c', t), []) if t in db.consts else []
                cands = cands + [l for (k, v) in s.byfirst.items() if k[0] == 'v' for l in v]
                for l in cands:
                    a = db.A[l]
                    if a['tc'] != tc: continue
                    for (binds, j) in s.match(a['stmt'], 0, i, {}, P):
                        fl = [h for h in a['hyps']]  # all $f for syntax axioms
                        kids = tuple(binds[db.H[h][2][0]] for h in fl)
                        out.append(((l,) + kids, j))
            memo[(tc, i)] = out
            return out
        s._toks = toks
        res = [t for (t, j) in P(tc, 0) if j == len(toks)]
        if not res: raise ValueError('no parse: ' + ' '.join(toks))
        return res[0]
    def match(s, pat, k, i, binds, P):
        if k == len(pat): yield dict(binds), i; return
        p = pat[k]; toks = s._toks; db = s.db
        if p in db.consts:
            if i < len(toks) and toks[i] == p: yield from s.match(pat, k+1, i+1, binds, P)
            return
        tc = db.vtype[p][0]
        for (t, j) in P(tc, i):
            b2 = dict(binds); b2[p] = t
            yield from s.match(pat, k+1, j, b2, P)

def unparse(db, t):
    # term -> token list
    if t[0] == '$v': return [t[1]]
    if t[0] == '?': return ['?%d' % t[1]]
    l = t[0]; a = db.A[l]
    m = {db.H[h][2][0]: c for h, c in zip(a['hyps'], t[1:])}
    out = []
    for x in a['stmt']:
        out += unparse(db, m[x]) if x in m else [x]
    return out

def ess_tree(db, t, ehyps):
    # full tree -> essential-only tree; theorem's own $e hyps -> 'H<i>'
    l, args = t
    if l in db.H:
        if db.H[l][0] == '$e': return ('H%d' % ehyps.index(l) if l in ehyps else l, [])
        return None
    a = db.A[l]
    kids = [ess_tree(db, c, ehyps) for h, c in zip(a['hyps'], args) if db.H[h][0] == '$e']
    return (l, kids)

if __name__ == '__main__':
    db = load_db(limit_p=int(sys.argv[1]) if len(sys.argv) > 1 else 2000)
    print('assertions', len(db.order), 'proofs', len(db.proofs), 'syntax', len(db.syn))
    P = Parser(db)
    bad = 0
    for l in db.order:
        a = db.A[l]
        if a['tc'] != '|-': continue
        try: t = P.parse('wff', a['stmt']); assert unparse(db, t) == a['stmt']
        except Exception as ex: bad += 1; print('parse fail', l, ex)
    print('parse failures', bad)
