# Step 4: classify non-matching verified abstractions: trivial / in set.mm (other name) / one-step
# instance of an existing theorem / novel. Pools runs given on argv, dedups by canonical statement.
# usage: python -m experiments.novelty results/stitch/random_*_fo.json  [--top 40]
import re, json, sys, itertools, collections
from mmr.mmdb import load_db
def nsteps(tree):
    return sum(1 for t in tree.replace('(', ' ').replace(')', ' ').split() if not re.fullmatch(r'#\d+|H\d+(x\d+)?', t))
from mmr.unify import Inferer, canon_keys, canon_toks, match

files = [a for a in sys.argv[1:] if a.endswith('.json') and not a.endswith('.stitch.json')]
TOP = int(sys.argv[sys.argv.index('--top') + 1]) if '--top' in sys.argv else 40

full = load_db(limit_p=10**9, decode_proofs=False)
pre = load_db()            # prefix db (2000 theorems) for parsing/matching
INF = Inferer(pre)
# full set.mm index by canonical statement (hyps in database order)
idx = collections.defaultdict(list)
for l in full.order:
    a = full.A[l]
    if a['tc'] != '|-': continue
    hy = [['|-'] + full.H[h][2] for h in a['hyps'] if full.H[h][0] == '$e']
    idx[canon_toks(full, ['|-'] + a['stmt'], hy)].append(l)
print('indexed set.mm assertions:', sum(map(len, idx.values())), file=sys.stderr)

# one-step patterns from the prefix: axioms ($a) and theorems ($p)
steps = []
for l in pre.order:
    a = pre.A[l]
    if a['tc'] != '|-': continue
    try:
        c = INF.stmt_term(a['stmt']); hs = [INF.stmt_term(pre.H[h][2]) for h in a['hyps'] if pre.H[h][0] == '$e']
    except ValueError: continue
    steps.append((l, a['kind'], c, hs))

def one_step(cterm, hterms, kind, exclude=()):
    """is (hyps |- concl) derivable by ONE application of an assertion of `kind` whose hyp instances
    are all among our hyps?"""
    out = []
    for l, k, c, hs in steps:
        if k not in kind or l in exclude: continue
        b = {}
        if not match(c, cterm, b): continue
        # each assertion hyp must match one of our hyps under a consistent extension of b
        def ok(i, b):
            if i == len(hs): return True
            for h in hterms:
                b2 = dict(b)
                if match(hs[i], h, b2) and ok(i + 1, b2): return True
            return False
        if ok(0, b): out.append(l)
    return out

def terms(goal, hyps):
    return INF.stmt_term(goal[1:]), [INF.stmt_term(h[1:]) for h in hyps]

pool = {}
for f in files:
    D = json.load(open(f))
    for r in D['lib']:
        if r.get('match'): continue
        key = None
        if r['status'] == 'ok':
            g = r['goal'].split(); hy = [h.split() for h in r['hyps']]
            key = min(canon_keys(pre, g, hy))
        else:
            key = 'FAIL:' + (r.get('tree') or r['body'])
        if key not in pool or pool[key]['uses'] < r['uses']:
            pool[key] = dict(r, src=f, hidden=set(D['summary']['hidden']))
items = sorted(pool.values(), key=lambda r: -r['uses'])[:TOP]
cat = collections.Counter(); rows = []
for r in items:
    if r['status'] != 'ok':
        c = r['status']; info = r.get('err', '')
    else:
        g = r['goal'].split(); hy = [h.split() for h in r['hyps']]
        ct, hts = terms(g, hy)
        names = sorted(set(n for k in canon_keys(full, g, hy) for n in idx.get(k, [])))
        ex = r['hidden']; tree = r.get('tree') or ''
        steps_n = nsteps(tree)  # inference steps (labels) in the abstraction body
        if g in hy: c = 'trivial:concl=hyp'; info = ''
        elif steps_n <= 1: c = 'trivial:single-step-wrapper'; info = tree.split()[0].strip('(')
        elif one_step(ct, hts, ('$a',)): c = 'trivial:one-step-axiom-instance'; info = ','.join(one_step(ct, hts, ('$a',))[:3])
        elif names: c = 'in-set.mm(multi-step re-derivation)'; info = ','.join(names[:4])
        elif one_step(ct, hts, ('$p',), ex): c = 'specialization-of-visible-thm'; info = ','.join(one_step(ct, hts, ('$p',), ex)[:3])
        elif ct[0] == '$v': c = 'novel:schematic-concl'; info = ''
        else: c = 'novel'; info = ''
    cat[c] += 1
    rows.append((r['uses'], c, info, r.get('goal', ''), ' ; '.join(r.get('hyps', [])), (r.get('tree') or r['body'])[:90]))
for row in rows: print(*row, sep='\t')
n = len(items)
nontriv = sum(v for k, v in cat.items() if not k.startswith('trivial') and k not in ('unify_fail', 'verify_fail'))
print(f'\nPOOL files={len(files)} unique_nonmatching={len(pool)} top={n}')
for k, v in cat.most_common(): print(f'  {k}: {v}')
print(f'  verified non-trivial: {nontriv}/{n} = {nontriv / max(n, 1):.0%}')
strict = cat['novel'] + cat['in-set.mm(multi-step re-derivation)']
print(f'  strict (novel w/ structured concl + in-set.mm): {strict}/{n} = {strict / max(n, 1):.0%}')
