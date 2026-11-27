# recall split by whether the hidden lemma has $e hypotheses (inference rule) or not (closed theorem)
import json, sys, collections
from mmdb import load_db
db = load_db()
nh = lambda l: sum(1 for h in db.A[l]['hyps'] if db.H[h][0] == '$e')
for pat in sys.argv[1:]:
    import glob
    c = collections.Counter()
    for f in glob.glob(pat):
        S = json.load(open(f))['summary']
        for l in S['hidden']:
            k = 'rule' if nh(l) else 'closed'
            c[k, 'n'] += 1
            c[k, 'S'] += l in S['stitch']['hits']; c[k, 'B'] += l in S['baseline']['hits']
            c[k, 'either'] += (l in S['stitch']['hits']) or (l in S['baseline']['hits'])
    print(pat, {k: f"n={c[k,'n']} stitch={c[k,'S']} nohole={c[k,'B']} union={c[k,'either']}" for k in ('rule', 'closed')})
