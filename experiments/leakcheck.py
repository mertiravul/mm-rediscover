# Leak control: a hit is suspicious if the hidden lemma has a VISIBLE alpha-twin in the 2000-theorem
# prefix (same canonical statement), or if the matching abstraction is a single-step wrapper.
import re, json, sys, glob, collections
from mmr.mmdb import load_db
def nsteps(tree):
    return sum(1 for t in tree.replace('(', ' ').replace(')', ' ').split() if not re.fullmatch(r'#\d+|H\d+(x\d+)?', t))
from mmr.unify import canon_min
db = load_db()
EH = lambda l: [['|-'] + db.H[h][2] for h in db.A[l]['hyps'] if db.H[h][0] == '$e']
key = {l: canon_min(db, ['|-'] + db.A[l]['stmt'], EH(l)) for l in db.order if db.A[l]['tc'] == '|-'}
byk = collections.defaultdict(set)
for l, k in key.items(): byk[k].add(l)
for pat in sys.argv[1:]:
    tot = clean = twin = single = bclean = 0; K = 0; twins = []
    for f in sorted(glob.glob(pat)):
        D = json.load(open(f)); S = D['summary']; hid = set(S['hidden']); K += S['K']
        for l in S['baseline']['hits']:
            ms = [r for r in D['base'] if l in r['match']]
            if not (byk[key[l]] - hid) and any(nsteps(r.get('body') or '') >= 2 for r in ms): bclean += 1
        for l in S['stitch']['hits']:
            tot += 1
            vis_twin = (byk[key[l]] - hid)
            ms = [r for r in D['lib'] if l in r['match']]
            multi = any(nsteps(r.get('tree') or '') >= 2 for r in ms)
            if vis_twin: twin += 1; twins.append((l, sorted(vis_twin)[:2]))
            if not multi: single += 1
            if not vis_twin and multi: clean += 1
    print(f'{pat}: hits={tot}/{K} with_visible_twin={twin} only_single_step={single} CLEAN={clean} ({100*clean/K:.1f}%) | nohole CLEAN={bclean} ({100*bclean/K:.1f}%)  twins={twins[:6]}')
