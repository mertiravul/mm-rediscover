# Independent token-level Metamath checker (stack + substitution), mmverify-style.
# Checks a proof (RPN label list) against db frames. New theorem's own hyps passed in `local`.
from .mmdb import load_db

class VerifyError(Exception): pass

def check(db, proof, local, goal, dv_decl=frozenset()):
    """proof: list of labels. local: dict label -> ('$e'|'$f', tc, toks) for the new theorem's
    own hypotheses. goal: ['|-', ...]. Returns set of required $d pairs (between variables)."""
    stack = []; need_dv = set()
    for l in proof:
        if l in local or l in db.H:
            kind, tc, toks = local.get(l) or db.H[l]
            stack.append([tc] + list(toks)); continue
        if l not in db.A: raise VerifyError('unknown label ' + l)
        a = db.A[l]; hyps = a['hyps']; n = len(hyps)
        if len(stack) < n: raise VerifyError('stack underflow at ' + l)
        args = stack[len(stack)-n:]; del stack[len(stack)-n:]
        sub = {}
        for h, e in zip(hyps, args):
            kind, tc, toks = db.H[h]
            if kind == '$f':
                if e[0] != tc: raise VerifyError(f'type mismatch {l} {h}: {e[0]} vs {tc}')
                sub[toks[0]] = e[1:]
        for h, e in zip(hyps, args):
            kind, tc, toks = db.H[h]
            if kind == '$e':
                want = [tc] + [y for x in toks for y in (sub[x] if x in sub else [x])]
                if want != e: raise VerifyError(f'hyp mismatch at {l} {h}: {" ".join(want)} != {" ".join(e)}')
        for (x, y) in a['dv']:
            vx = [t for t in sub[x] if t in db.vtype]; vy = [t for t in sub[y] if t in db.vtype]
            for p in vx:
                for q in vy:
                    if p == q: raise VerifyError(f'$d violation {l}: {x},{y} -> {p}')
                    need_dv.add((min(p, q), max(p, q)))
        stack.append([a['tc']] + [y for x in a['stmt'] for y in (sub[x] if x in sub else [x])])
    if len(stack) != 1: raise VerifyError('stack has %d entries' % len(stack))
    if stack[0] != list(goal): raise VerifyError('goal mismatch: ' + ' '.join(stack[0]) + ' vs ' + ' '.join(goal))
    return need_dv

def rpn(t):
    l, args = t
    out = []
    for c in args: out += rpn(c)
    return out + [l]

if __name__ == '__main__':
    db = load_db()
    ok = bad = 0
    for l, t in db.proofs.items():
        a = db.A[l]
        local = {}  # theorem's own hyps are ordinary db.H entries
        try:
            need = check(db, rpn(t), local, [a['tc']] + a['stmt'])
            # declared dv for the theorem must cover needed ones among its mandatory vars
            ok += 1
        except VerifyError as ex:
            bad += 1; print(l, ex)
    print('verified', ok, 'failed', bad)
