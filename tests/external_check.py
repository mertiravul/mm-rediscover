# Cross-check our checker with an external Metamath verifier (metamath-knife).
# Rebuilds every checked item in results/stitch/ and results/baselines/ from its saved tree (infer ->
# finalize -> our check), writes each distinct proof as a $p theorem appended to set.mm, and runs
# metamath-knife on the result. Negative control: the same file with a few hundred corrupted proofs must
# fail on exactly those theorems, and dropping the $d lines must break the proofs that need them.
#
# Closed subtrees were saved truncated, so they are recomputed from the corpus. A few long RePair trees
# were also saved truncated; those are read from a rerun of baselines.py (--outdir results/external_check/regen).
# Every rebuilt item must give the same statement that was stored, or the script stops.
#
# usage: python -m tests.external_check [--knife PATH]
import argparse, collections, glob, json, os, random, re, shutil, subprocess, sys, time
sys.setrecursionlimit(20000)
from mmr.mmdb import load_db, ess_tree
from mmr.unify import Inferer, UnifyFail
from mmr.verify import check, VerifyError

ap = argparse.ArgumentParser()
ap.add_argument('--knife', default=shutil.which('metamath-knife') or 'metamath-knife')
ap.add_argument('--setmm', default='data/set.mm')
ap.add_argument('--out', default='results/external_check')
ap.add_argument('--bad', type=int, default=300, help='number of corrupted proofs in the negative control')
args = ap.parse_args()

db = load_db(limit_p=2000); INF = Inferer(db)
EH = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
ESS = {l: ess_tree(db, t, EH[l]) for l, t in db.proofs.items()}

def parse_s(s):
    tk = s.replace('(', ' ( ').replace(')', ' ) ').split(); i = 0
    def p():
        nonlocal i
        t = tk[i]; i += 1
        if t != '(': return (t, [])
        head = tk[i]; i += 1; kids = []
        while tk[i] != ')': kids.append(p())
        i += 1; return (head, kids)
    t = p(); assert i == len(tk), s[:80]
    return t
def sexpr(t): return t[0] if not t[1] else '(' + t[0] + ' ' + ' '.join(sexpr(a) for a in t[1]) + ')'
def size(t): return 1 + sum(size(a) for a in t[1])

def build(tree):
    """Same steps as rediscover.analyze: infer, finalize, our checker. Returns fin + needed $d pairs."""
    fin = INF.finalize(INF.infer(tree))
    dv = check(db, fin['proof'], fin['local'], fin['goal'])
    return fin, dv

def closed_subtrees(hidden, hmode, n):
    """Recompute rediscover.py's no-holes baseline (its trees were saved truncated)."""
    Ls = set(hidden)
    def expand(t, env=None):
        lab, a = t
        if env is not None and re.fullmatch(r'H\d+', lab): return env[int(lab[1:])]
        a = [expand(x, env) for x in a]
        if lab in Ls: return expand(ESS[lab], a)
        return (lab, a)
    def uniqH(t, k):
        l, a = t
        if re.fullmatch(r'H\d+', l): return (l + 'x%d' % k, [])
        return (l, [uniqH(x, k) for x in a])
    trees = [expand(p) for l, p in ESS.items() if l not in Ls]
    if hmode == 'unique': trees = [uniqH(t, k) for k, t in enumerate(trees)]
    cnt = collections.Counter(); sz = {}; rep = {}
    def walk(t):
        s = sexpr(t)
        if t[1]: cnt[s] += 1; sz[s] = size(t); rep[s] = t
        for c in t[1]: walk(c)
    for t in trees: walk(t)
    ranked = sorted((s for s in cnt if cnt[s] >= 2), key=lambda s: -(cnt[s] - 1) * (sz[s] - 1))
    return [rep[s] for s in ranked[:n]]

items = []      # (source, tree, stored goal, stored hyps, is_hit)
def add(src, tree, r):
    items.append((src, tree, r['goal'], r.get('hyps') or [], bool(r.get('match'))))

for f in sorted(glob.glob('results/stitch/*.json')):
    if f.endswith('.stitch.json'): continue
    D = json.load(open(f)); S = D['summary']; run = os.path.basename(f)[:-5]
    for i, r in enumerate(D['lib']):
        if r['status'] == 'ok': add(f'{run}/stitch/{i}', parse_s(r['tree']), r)
    trees = closed_subtrees(S['hidden'], S.get('hmode', 'shared'), len(D['lib']))
    assert len(trees) == len(D['base']), f
    for i, (t, r) in enumerate(zip(trees, D['base'])):
        if r['status'] == 'ok': add(f'{run}/closed/{i}', t, r)

regen_used = 0
for f in sorted(glob.glob('results/baselines/*.json')):
    D = json.load(open(f)); run = os.path.basename(f)[:-5]
    R = None
    for sysname in ('repair_g', 'repair_p', 'frag'):
        for i, r in enumerate(D['systems'][sysname]):
            if r['status'] != 'ok': continue
            tree = r['tree']
            if len(tree) >= 300:      # saved truncated: take the rerun's tree, which must give the same statement
                if R is None: R = json.load(open(f'{args.out}/regen/{run}.json'))['systems']
                r2 = R[sysname][i]; assert (r2['goal'], r2['hyps']) == (r['goal'], r['hyps']), (run, sysname, i)
                tree = r2['tree']; regen_used += 1
            add(f'{run}/{sysname}/{i}', parse_s(tree), r)
print(f'items: {len(items)} (trees from reruns: {regen_used})', flush=True)

# ---------- rebuild, compare with stored statement, dedupe ----------
uniq = {}; per_sys = collections.Counter(); hits = collections.Counter()
t0 = time.time()
for src, tree, goal, hyps, hit in items:
    fin, dv = build(tree)
    assert ' '.join(fin['goal']) == goal and [' '.join(h) for h in fin['hyps']] == hyps, (src, goal, fin['goal'])
    key = (tuple(fin['goal']), tuple(map(tuple, fin['hyps'])), tuple(fin['proof']))
    if key not in uniq: uniq[key] = dict(fin=fin, dv=dv, srcs=[])
    uniq[key]['srcs'].append(src)
    sysname = src.split('/')[1]; per_sys[sysname] += 1; hits[sysname] += hit
print(f'rebuilt {len(items)} items in {time.time() - t0:.0f}s, all match their stored statements; '
      f'{len(uniq)} distinct proofs', flush=True)

# ---------- write .mm ----------
def block(lab, fin, dv, proof=None):
    proof = proof or fin['proof']
    ren = {h: f'{lab}.{h.split(".")[1]}' for h in fin['local']}
    out = ['${']
    for p, q in sorted(dv): out.append(f'  $d {p} {q} $.')
    for h, (_, tc, toks) in fin['local'].items(): out.append(f'  {ren[h]} $e {tc} {" ".join(toks)} $.')
    out.append(f'  {lab} $p {" ".join(fin["goal"])} $=')
    body = ' '.join(ren.get(x, x) for x in proof)
    out.append('    ' + body + ' $.')
    out.append('$}')
    return '\n'.join(out)

setmm = open(args.setmm).read()
assert 'mmrx' not in setmm
os.makedirs(args.out, exist_ok=True)
U = list(uniq.values())
good = '\n'.join(block(f'mmrx{k}', u['fin'], u['dv']) for k, u in enumerate(U))
open(f'{args.out}/inferred.mm', 'w').write('$( Inferred lemmas from mm-rediscover, appended to set.mm for checking. $)\n' + good + '\n')

# negative control: change one label in the proof to another assertion with the same number of
# mandatory hypotheses but a different statement, so the proof must break.
rng = random.Random(0)
thm = [l for l in db.order if db.A[l]['tc'] == '|-']
bynh = collections.defaultdict(list)
for l in thm: bynh[len(db.A[l]['hyps'])].append(l)
bad = []; badlabs = set()
for k in rng.sample(range(len(U)), min(args.bad, len(U))):
    fin = U[k]['fin']; p = list(fin['proof'])
    idx = [i for i, x in enumerate(p) if x in db.A and db.A[x]['tc'] == '|-']
    i = rng.choice(idx); old = p[i]
    alts = [x for x in bynh[len(db.A[old]['hyps'])] if db.A[x]['stmt'] != db.A[old]['stmt']]
    p[i] = rng.choice(alts)
    try:
        check(db, p, fin['local'], fin['goal']); continue   # still valid by chance: not a corruption
    except VerifyError:
        pass
    lab = f'mmrxbad{k}'; badlabs.add(lab); bad.append(block(lab, fin, U[k]['dv'], p))
open(f'{args.out}/corrupted.mm', 'w').write('\n'.join(bad) + '\n')

def knife(extra, name):
    """Run knife on set.mm + extra. Returns output, seconds, number of diagnostics, and the set of our
    theorem labels that a diagnostic points into (by line number, so errors on proof lines count too)."""
    full = f'data/external_check_{name}.mm'     # set.mm + our theorems (big; data/ is gitignored)
    text = setmm.rstrip() + '\n\n' + extra + '\n'
    open(full, 'w').write(text)
    t = time.time()
    p = subprocess.run([args.knife, '--verify', full], capture_output=True, text=True)
    secs = time.time() - t
    out = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout + p.stderr)
    m = re.search(r'(\d+) diagnostics issued', out); ndiag = int(m.group(1)) if m else -1
    owner = {}; cur = None                        # line number -> label of the $p/$e block it belongs to
    for k, line in enumerate(text.split('\n'), 1):
        g = re.match(r'\s*(mmrx(?:bad)?\d+)[ .]', line)
        if g: cur = g.group(1)
        elif line.startswith('${') and cur: cur = None
        owner[k] = cur
    hit = set()
    for ln in re.findall(re.escape(full) + r':(\d+):', out):
        lab = owner.get(int(ln))
        hit.add(lab or f'set.mm line {ln}')
    return out, secs, ndiag, hit

out1, s1, d1, flag1 = knife(open(f'{args.out}/inferred.mm').read(), 'good')
out2, s2, d2, flag2 = knife(open(f'{args.out}/inferred.mm').read() + '\n' + '\n'.join(bad), 'bad')
# second control: drop every $d line; proofs that need a distinct-variable condition must now fail
nodv = '\n'.join(l for l in open(f'{args.out}/inferred.mm').read().split('\n') if not l.strip().startswith('$d'))
out3, s3, d3, flag3 = knife(nodv, 'nodv')
need_dv = sum(1 for u in U if u['dv'])
ver = subprocess.run([args.knife, '--version'], capture_output=True, text=True).stdout.strip()
summary = dict(
    verifier=ver, setmm_lines=setmm.count('\n'),
    items=len(items), distinct_proofs=len(U), trees_from_reruns=regen_used,
    items_by_system=dict(per_sys), hits_by_system=dict(hits),
    good_run=dict(diagnostics=d1, secs=round(s1, 1), flagged=sorted(flag1), output_tail=out1[-2000:]),
    corrupted=len(bad), bad_run=dict(diagnostics=d2, secs=round(s2, 1),
                                     corrupted_flagged=len(flag2 & badlabs), good_flagged=sorted(flag2 - badlabs),
                                     output_tail=out2[-1500:]),
    no_dv_run=dict(proofs_needing_dv=need_dv, diagnostics=d3, flagged=len(flag3),
                   dv_errors=out3.count('Distinct variable violation')))
json.dump(summary, open(f'{args.out}/summary.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in summary.items() if k not in ('good_run', 'bad_run')}, indent=1))
print(f'clean file: {d1} diagnostics, {len(flag1)} of our theorems flagged, {s1:.1f}s')
print(f'with corruptions: {d2} diagnostics, {len(flag2 & badlabs)}/{len(bad)} corrupted flagged, '
      f'{len(flag2 - badlabs)} good flagged')
print(f'without $d lines: {d3} diagnostics ({out3.count("Distinct variable violation")} distinct-variable violations), '
      f'{need_dv} proofs need a $d condition')
print('--- knife output (clean file) ---'); print(out1[-1500:])
