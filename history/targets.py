# H1 target sets from the 2016 and 2024 snapshots of set.mm.
#   R: 2024 theorems up to 19.41vvvv (the part of set.mm the 2016 prefix covers)
#   N: theorems in R whose statement is not in set.mm 2016 (new lemmas)
#   F: N used at least 3 times in 2024 (the forecast targets)
#   A: N used by at least one proof of a theorem that already existed in 2016 (adopted)
# usage: python -m history.targets  -> data/history/targets.json
import sys, json, re, collections, os, pickle
sys.setrecursionlimit(20000)
from mmr.mmdb import tokens, DB
from history.hist import load_snap
from mmr.unify import canon_min

def scan(path):
    """label -> (kind, stmt, ess hyps toks, used labels) for every assertion; scope-aware $e."""
    T = tokens(path); i = 0; scope = [[]]; H = {}; out = {}; order = []
    vtype = {}
    while i < len(T):
        t = T[i]
        if t == '${': scope.append([]); i += 1; continue
        if t == '$}': scope.pop(); i += 1; continue
        if t in ('$c', '$v', '$d'):
            i = T.index('$.', i) + 1; continue
        lab, kw = t, T[i+1]; j = i + 2; stmt = []
        while T[j] not in ('$.', '$='): stmt.append(T[j]); j += 1
        proof = None
        if T[j] == '$=':
            k = T.index('$.', j); proof = T[j+1:k]; j = k
        i = j + 1
        if kw == '$f': vtype[stmt[1]] = (stmt[0], lab); continue
        if kw == '$e': H[lab] = stmt; scope[-1].append(lab); continue
        ess = [H[h] for sc in scope for h in sc]
        used = set()
        if proof:
            if proof[0] == '(': used = set(proof[1:proof.index(')')])
            else: used = set(proof)
        out[lab] = (kw, stmt, ess, used); order.append(lab)
    return out, order, vtype

class V:  # minimal db-like for canon_min
    def __init__(s, vtype): s.vtype = vtype
def key(v, stmt, ess):
    return canon_min(v, stmt, ess)

_cache = {}
def S(y):
    """Every |- assertion of snapshot y with its canonical statement key (cached in data/history/)."""
    if y not in _cache:
        cf = f'data/history/scan_{y}.pkl'
        if os.path.exists(cf): _cache[y] = pickle.load(open(cf, 'rb'))
        else:
            a, o, vt = scan(f'data/history/set_{y}.mm'); v = V(vt); K = {}
            for l in o:
                if a[l][1][0] != '|-': continue
                try: K[l] = key(v, a[l][1], a[l][2])
                except Exception: pass
            _cache[y] = dict(a=a, o=o, vt=vt, K=K); pickle.dump(_cache[y], open(cf, 'wb'))
    return _cache[y]

if __name__ == '__main__':
    OLD, NEW = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ('2016', '2024')
    a16, o16, vt16 = scan(f'data/history/set_{OLD}.mm')
    a24, o24, vt24 = scan(f'data/history/set_{NEW}.mm')
    v16, v24 = V(vt16), V(vt24)
    # statements of all 2016 assertions ($a and $p), restricted to '|-' for keys
    K16 = set()
    for l in o16:
        kw, st, ess, _ = a16[l]
        if st[0] == '|-':
            try: K16.add(key(v16, st, ess))
            except Exception: pass
    p24 = [l for l in o24 if a24[l][0] == '$p']
    R = p24[:p24.index('19.41vvvv') + 1]
    K24 = {l: key(v24, a24[l][1], a24[l][2]) for l in o24 if a24[l][1][0] == '|-'}
    users = collections.defaultdict(set)
    for l in o24:
        for u in a24[l][3]: users[u].add(l)
    old24 = {l for l in o24 if a24[l][0] == '$p' and K24.get(l) in K16}
    R = [l for l in R if l in K24]
    N = [l for l in R if K24[l] not in K16]
    F = [l for l in N if len(users[l]) >= 3]
    A = [l for l in N if users[l] & old24]
    Nany = [l for l in p24 if l in K24 and K24[l] not in K16]  # new anywhere in 2024
    print('R', len(R), 'N', len(N), 'F', len(F), 'A', len(A), 'A&F', len(set(A) & set(F)), 'new-anywhere', len(Nany))
    json.dump(dict(R=R, N=N, F=F, A=A, uses={l: len(users[l]) for l in N},
                   old_users={l: len(users[l] & old24) for l in N},
                   keys={l: K24[l] for l in (set(Nany) | set(R)) if l in K24},
                   new_anywhere_keys=sorted({K24[l] for l in Nany}),
                   new_anywhere_label={K24[l]: l for l in Nany},
                   stmt={l: ' '.join(a24[l][1]) for l in N}),
              open('data/history/targets.json' if (OLD, NEW) == ('2016', '2024') else f'data/history/targets_{OLD}_{NEW}.json', 'w'))
