# Load a set.mm snapshot prefix (first N $p) with its own cache.
import os, pickle, sys
import mmr.mmdb as mmdb
from mmr.mmdb import DB, tokens, load

def load_snap(year, limit_p=2000, decode_proofs=True):
    path = f'data/history/set_{year}.mm'
    cf = f'data/history/cache_{year}_{limit_p}_{int(decode_proofs)}.pkl'
    if os.path.exists(cf):
        db = DB(); db.__dict__.update(pickle.load(open(cf, 'rb'))); return db
    T = tokens(path); pos = {}
    for k in range(len(T)-1):
        if T[k+1] in ('$f', '$e'): pos[T[k]] = k
    DB._pos = pos
    db = load(path, limit_p, decode_proofs)
    pickle.dump(db.__dict__, open(cf, 'wb'))
    return db

if __name__ == '__main__':
    y, n = sys.argv[1], int(sys.argv[2])
    db = load_snap(y, n)
    ps = [l for l in db.order if db.A[l]['kind'] == '$p']
    print(y, 'assertions', len(db.order), 'proofs', len(db.proofs), 'last', ps[-1])
