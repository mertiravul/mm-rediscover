# Ablation table: {default Stitch, first-order Stitch} x {shared, unique hypothesis names}, i60, K=30.
# Same clean-hit definition as summarize2.py (>= 2 steps, no visible alpha-twin).
import re, json, glob, collections
from mmr.mmdb import load_db
from mmr.unify import canon_min
db = load_db()
EH = lambda l: [['|-'] + db.H[h][2] for h in db.A[l]['hyps'] if db.H[h][0] == '$e']
key = {l: canon_min(db, ['|-'] + db.A[l]['stmt'], EH(l)) for l in db.order if db.A[l]['tc'] == '|-'}
byk = collections.defaultdict(set)
for l, k in key.items(): byk[k].add(l)
def nsteps(s): return sum(1 for t in (s or '').replace('(', ' ').replace(')', ' ').split() if not re.fullmatch(r'#\d+|H\d+(x\d+)?', t))
def clean(items, hid, n):
    h = set()
    for r in items[:n]:
        if r.get('status') != 'ok' or nsteps(r.get('tree') or r.get('body')) < 2: continue
        h |= {l for l in r['match'] if not (byk[key[l]] - hid)}
    return len(h)
print('config            split   seeds | Stitch R@30  R@60 | no-holes R@60 | unify/verify fail | single-step items | per-seed Stitch@60')
for fo in (False, True):
    for hu in (False, True):
        for split in ('random', 'low', 'top'):
            fs = [f for f in sorted(glob.glob(f'results/stitch/{split}_K30_i60_a3_s[0-4]{"_fo" if fo else ""}{"_hu" if hu else ""}.json'))]
            if not fs: continue
            r30 = r60 = b60 = fail = tot = single = 0; per = []
            for f in fs:
                D = json.load(open(f)); hid = set(D['summary']['hidden'])
                r30 += clean(D['lib'], hid, 30); x = clean(D['lib'], hid, 60); r60 += x; per.append(x)
                b60 += clean(D['base'], hid, 60)
                fail += sum(r['status'] != 'ok' for r in D['lib']); tot += len(D['lib'])
                single += sum(1 for r in D['lib'] if r['status'] == 'ok' and nsteps(r.get('tree')) < 2)
            K = 30 * len(fs)
            name = ('fo' if fo else 'default') + ' + ' + ('unique H' if hu else 'shared H')
            print(f'{name:18s}{split:7s} {len(fs):5d} | {100*r30/K:9.1f} {100*r60/K:5.1f} | {100*b60/K:13.1f} | {100*fail/tot:16.0f}% | {100*single/tot:16.0f}% | {per}')
