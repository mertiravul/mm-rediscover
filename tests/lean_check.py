# Optional cross-check in Lean 4: restate the propositional slice of the inferred statements as Lean
# theorems and let `tauto` prove them. This checks TRUTH (classical tautology), not derivability from
# set.mm's axioms, so it is an independent sanity check on the unifier + our checker, not a replacement
# for an external Metamath verifier. Negative controls: statements with a scrambled conclusion that a
# truth table says are false must FAIL in Lean.
# usage: python -m tests.lean_check 'results/stitch/*_i60_a3_s?_fo_hu.json'
import sys, glob, json, itertools, random, subprocess, re, os, time
from mmr.mmdb import load_db
from mmr.unify import Inferer
db = load_db(); INF = Inferer(db)
OPS = {'wi': 2, 'wb': 2, 'wn': 1, 'wa': 2, 'wo': 2, 'w3a': 3, 'w3o': 3, 'wtru': 0, 'wfal': 0, 'wnan': 2}
def ok(t):
    if t[0] == '$v': return t[2] == 'wff'
    return t[0] in OPS and all(ok(c) for c in t[1:])
def lean(t):
    if t[0] == '$v': return t[1]
    l = t[0]; a = [lean(c) for c in t[1:]]
    return {'wi': lambda: f'({a[0]} → {a[1]})', 'wb': lambda: f'({a[0]} ↔ {a[1]})', 'wn': lambda: f'(¬{a[0]})',
            'wa': lambda: f'({a[0]} ∧ {a[1]})', 'wo': lambda: f'({a[0]} ∨ {a[1]})',
            'w3a': lambda: f'({a[0]} ∧ {a[1]} ∧ {a[2]})', 'w3o': lambda: f'({a[0]} ∨ {a[1]} ∨ {a[2]})',
            'wtru': lambda: 'True', 'wfal': lambda: 'False', 'wnan': lambda: f'(¬({a[0]} ∧ {a[1]}))'}[l]()
def ev(t, v):
    if t[0] == '$v': return v[t[1]]
    l = t[0]; a = [ev(c, v) for c in t[1:]]
    return {'wi': lambda: (not a[0]) or a[1], 'wb': lambda: a[0] == a[1], 'wn': lambda: not a[0], 'wa': lambda: a[0] and a[1],
            'wo': lambda: a[0] or a[1], 'w3a': lambda: all(a), 'w3o': lambda: any(a), 'wtru': lambda: True,
            'wfal': lambda: False, 'wnan': lambda: not (a[0] and a[1])}[l]()
def vars_(t, s):
    if t[0] == '$v': s.add(t[1])
    else:
        for c in t[1:]: vars_(c, s)
    return s
def valid(c, hs):
    vs = sorted(set().union(*[vars_(x, set()) for x in [c] + hs]))
    for bits in itertools.product([False, True], repeat=len(vs)):
        v = dict(zip(vs, bits))
        if all(ev(h, v) for h in hs) and not ev(c, v): return False
    return True
seen = {}; items = []
for f in sorted(glob.glob(sys.argv[1])):
    for r in json.load(open(f))['lib']:
        if r.get('status') != 'ok': continue
        c = INF.stmt_term(r['goal'].split()[1:]); hs = [INF.stmt_term(h.split()[1:]) for h in r['hyps']]
        if not all(ok(x) for x in [c] + hs): continue
        k = (r['goal'], tuple(r['hyps']))
        if k in seen: continue
        seen[k] = 1; items.append(dict(c=c, hs=hs, hit=bool(r['match']), src=os.path.basename(f), name=r['name']))
rng = random.Random(0); pool = [it['c'] for it in items]
neg = []
for it in items:
    for _ in range(20):
        c2 = rng.choice(pool)
        if not valid(c2, it['hs']): neg.append(dict(c=c2, hs=it['hs'])); break
    if len(neg) >= 40: break
lines = ['import Mathlib.Tactic.Tauto', '']
where = {}
def emit(name, c, hs):
    vs = sorted(set().union(*[vars_(x, set()) for x in [c] + hs]))
    binders = f'({" ".join(vs)} : Prop)' if vs else ''
    hb = ' '.join(f'(h{i} : {lean(h)})' for i, h in enumerate(hs))
    where[len(lines) + 1] = name
    lines.append(f'theorem {name} {binders} {hb} : {lean(c)} := by tauto')
for i, it in enumerate(items): emit(f'pos{i}', it['c'], it['hs'])
for i, it in enumerate(neg): emit(f'neg{i}', it['c'], it['hs'])
os.makedirs('tests/lean', exist_ok=True)
fn = os.path.abspath('tests/lean/Inferred.lean'); open(fn, 'w').write('\n'.join(lines) + '\n')
truth_pos = sum(valid(it['c'], it['hs']) for it in items)
print(f'propositional inferred statements: {len(items)} (hits {sum(it["hit"] for it in items)}), truth-table valid: {truth_pos}; negatives: {len(neg)}')
t0 = time.time()
mathlib = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lean', 'mathlib')
p = subprocess.run(['lake', 'env', 'tests/lean', fn], cwd=mathlib, capture_output=True, text=True)
bad = set()
for m in re.finditer(r'Inferred\.lean:(\d+):\d+: error', p.stdout + p.stderr):
    ln = int(m.group(1))
    if ln in where: bad.add(where[ln])
pf = [n for n in bad if n.startswith('pos')]; nf = [n for n in bad if n.startswith('neg')]
print(f'lean {time.time()-t0:.0f}s: positives proved {len(items)-len(pf)}/{len(items)}  negatives rejected {len(nf)}/{len(neg)}')
if pf: print('positive failures:', pf[:10]); print((p.stdout + p.stderr)[:1500])
