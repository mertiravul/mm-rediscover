# Final curves for the report. Reads results/baselines/*.json written by `baselines.py --allrules` on the i150 Stitch runs
# (primary config: first-order Stitch, per-theorem hypothesis names), plus the i60 runs2 files for the 2x2 ablation.
#
# Outputs: results/results.json (machine-readable) and paper/RESULTS_final.md is written by hand from it.
#
# Clean hit (same as summarize2.py): hidden lemma l is matched (statement alpha-equal up to hypothesis
# permutation) by a verified library item with >= 2 steps, and l has no alpha-twin still visible in the
# 2000-theorem prefix. Denominator is always K=30.
# recall@n = clean hits among the first n items / K.  precision@n = items among the first n that are a
# clean hit / n.  If a system has fewer than n items, recall@n uses all of them and precision divides by
# the number available (flagged in the json as n_avail).
#
# usage: python -m experiments.curves
import re, json, glob, math, random, collections, os, sys
from mmr.mmdb import load_db, ess_tree
from mmr.unify import canon_min

db = load_db()
EH = lambda l: [['|-'] + db.H[h][2] for h in db.A[l]['hyps'] if db.H[h][0] == '$e']
key = {l: canon_min(db, ['|-'] + db.A[l]['stmt'], EH(l)) for l in db.order if db.A[l]['tc'] == '|-'}
byk = collections.defaultdict(set)
for l, k in key.items(): byk[k].add(l)
EHL = {l: [h for h in db.A[l]['hyps'] if db.H[h][0] == '$e'] for l in db.proofs}
def steps(t): return (0 if re.fullmatch(r'H\d+', t[0]) else 1) + sum(steps(k) for k in t[1])
LSTEPS = {l: steps(ess_tree(db, t, EHL[l])) for l, t in db.proofs.items()}
def bucket(l):
    s = LSTEPS[l]; return '2' if s <= 2 else ('3-5' if s <= 5 else '6+')
BUCKETS = ('2', '3-5', '6+')

def item_hits(r, hidden):
    if r.get('status') != 'ok' or (r.get('steps') or 0) < 2: return set()
    return {l for l in r['match'] if not (byk[key[l]] - hidden)}

def first_hit_ranks(items, hidden):
    """cum[i] = clean hits among first i items (cum[0]=0); prec[i] = clean-hit items among first i."""
    seen = set(); cum = [0]; prec = [0]
    for r in items:
        h = item_hits(r, hidden)
        prec.append(prec[-1] + (1 if h else 0))
        seen |= h; cum.append(len(seen))
    return cum, prec

def hits_upto(items, hidden, n):
    s = set()
    for r in items[:n]: s |= item_hits(r, hidden)
    return s

NS = list(range(10, 151, 10))
SYSTEMS = ['stitch', 'repair_g', 'repair_p', 'nohole', 'frag']
THRESH = (0.4, 0.5, 0.6)
B = 10000
rng = random.Random(12345)

def summarize_split(files):
    runs = []
    for f in files:
        D = json.load(open(f)); hid = set(D['summary']['hidden']); K = len(hid)
        S = D['systems']
        run = dict(file=f, seed=D['summary']['seed'], K=K, repair_rules=D['repair']['rules'],
                   lens={s: len(S[s]) for s in SYSTEMS}, curves={}, need={}, buckets={},
                   bucket_n=dict(collections.Counter(bucket(l) for l in hid)))
        for s in SYSTEMS:
            cum, prec = first_hit_ranks(S[s], hid)
            L = len(S[s])
            run['curves'][s] = dict(
                recall=[cum[min(n, L)] / K for n in NS], hits=[cum[min(n, L)] for n in NS],
                precision=[prec[min(n, L)] / max(min(n, L), 1) for n in NS], n_avail=[min(n, L) for n in NS])
            run['need'][s] = {}
            for t in THRESH:
                need = math.ceil(t * K - 1e-9)
                run['need'][s][str(t)] = next((i for i, c in enumerate(cum) if c >= need), None)
            run['buckets'][s] = {}
            for n in NS + ['full']:
                h = hits_upto(S[s], hid, L if n == 'full' else n)
                run['buckets'][s][str(n)] = dict(collections.Counter(bucket(l) for l in h))
        # full grammar RePair (every rule, creation order)
        cum, prec = first_hit_ranks(S['repair_g'], hid); L = len(S['repair_g'])
        run['repair_full'] = dict(rules=L, hits=cum[L], recall=cum[L] / K, precision=prec[L] / L)
        runs.append(run)
    return runs

def agg(vals):
    return dict(mean=sum(vals) / len(vals), min=min(vals), max=max(vals), per_run=vals)

def boot_ratio(nr, ns):
    """ratio of mean library sizes, RePair / Stitch, bootstrap over runs (paired)."""
    idx = list(range(len(nr)))
    point = (sum(nr) / len(nr)) / (sum(ns) / len(ns))
    bs = []
    for _ in range(B):
        sm = [rng.choice(idx) for _ in idx]
        bs.append(sum(nr[i] for i in sm) / sum(ns[i] for i in sm))
    bs.sort()
    return dict(ratio=point, ci95=[bs[int(0.025 * B)], bs[int(0.975 * B) - 1]], B=B,
                per_run_ratio=[a / b for a, b in zip(nr, ns)])

def split_report(runs):
    out = dict(seeds=[r['seed'] for r in runs], n_grid=NS, repair_rules=[r['repair_rules'] for r in runs],
               lens={s: [r['lens'][s] for r in runs] for s in SYSTEMS}, curves={}, need={}, ratio={},
               buckets={}, repair_full={}, sign={})
    for s in SYSTEMS:
        out['curves'][s] = dict(
            recall=[agg([r['curves'][s]['recall'][i] for r in runs]) for i in range(len(NS))],
            precision=[agg([r['curves'][s]['precision'][i] for r in runs]) for i in range(len(NS))])
        out['need'][s] = {t: [r['need'][s][t] for r in runs] for t in map(str, THRESH)}
    for other in ('repair_g', 'repair_p', 'nohole', 'frag'):
        out['ratio'][other] = {}
        for t in map(str, THRESH):
            ns_ = out['need']['stitch'][t]; nr = out['need'][other][t]
            if any(v is None for v in ns_ + nr):
                out['ratio'][other][t] = dict(censored=True, stitch=ns_, other=nr,
                    note='at least one run never reaches this recall within the available library')
            else:
                out['ratio'][other][t] = boot_ratio(nr, ns_)
    tot = collections.Counter()
    for r in runs:
        for b, c in r['bucket_n'].items(): tot[b] += c
    out['bucket_n'] = {b: tot[b] for b in BUCKETS}
    for s in SYSTEMS:
        out['buckets'][s] = {}
        for n in [str(x) for x in NS] + ['full']:
            h = collections.Counter()
            for r in runs:
                for b, c in r['buckets'][s][n].items(): h[b] += c
            out['buckets'][s][n] = {b: dict(hits=h[b], n=tot[b], pct=100 * h[b] / tot[b] if tot[b] else None) for b in BUCKETS}
    out['repair_full'] = dict(rules=agg([r['repair_full']['rules'] for r in runs]),
                              recall=agg([r['repair_full']['recall'] for r in runs]),
                              precision=agg([r['repair_full']['precision'] for r in runs]),
                              hits=[r['repair_full']['hits'] for r in runs])
    for other in ('repair_g', 'repair_p', 'nohole'):
        out['sign'][other] = []
        for i, n in enumerate(NS):
            d = [r['curves']['stitch']['hits'][i] - r['curves'][other]['hits'][i] for r in runs]
            out['sign'][other].append(dict(n=n, diff=d, wins=sum(x > 0 for x in d), losses=sum(x < 0 for x in d)))
    return out

# ---------------------------------------------------------------- main curves
res = dict(config=dict(corpus='first 2000 set.mm theorems', K=30, stitch='first-order (--fo), per-theorem hypothesis names (--hmode unique), 150 iterations, arity 3',
                       repair='home-grown tree RePair, maxrank 3; repair_g = creation order, repair_p = top-n by derivation savings, full grammar = all rules',
                       clean_hit='statement alpha-equal up to hyp permutation, item has >= 2 steps, no visible alpha-twin in prefix',
                       bootstrap=f'{B} resamples of runs with replacement, ratio of mean library sizes, percentile 95% CI, rng seed 12345'),
           splits={})
for sp in ('random', 'low', 'top'):
    files = sorted(glob.glob(f'results/baselines/{sp}_K30_i150_a3_s?_fo_hu.json'))
    files = [f for f in files if json.load(open(f)).get('allrules')]
    if not files: continue
    runs = summarize_split(files)
    res['splits'][sp] = split_report(runs)
    res['splits'][sp]['files'] = files

# pooled ratio over random + low (12 runs), bootstrap stratified by split
pool = {}
if 'random' in res['splits'] and 'low' in res['splits']:
    for other in ('repair_g', 'repair_p'):
        pool[other] = {}
        for t in map(str, THRESH):
            a = res['splits']['random']['need']; b = res['splits']['low']['need']
            ns_ = a['stitch'][t] + b['stitch'][t]; nr = a[other][t] + b[other][t]
            if any(v is None for v in ns_ + nr): pool[other][t] = dict(censored=True); continue
            ka = len(a['stitch'][t]); bs = []
            for _ in range(B):
                ia = [rng.randrange(ka) for _ in range(ka)]; ib = [ka + rng.randrange(len(ns_) - ka) for _ in range(len(ns_) - ka)]
                sm = ia + ib
                bs.append(sum(nr[i] for i in sm) / sum(ns_[i] for i in sm))
            bs.sort()
            pool[other][t] = dict(ratio=(sum(nr) / len(nr)) / (sum(ns_) / len(ns_)), ci95=[bs[int(0.025 * B)], bs[int(0.975 * B) - 1]], B=B)
res['pooled_random_low_ratio'] = pool

# pooled two-sided sign test, Stitch vs each system, per n (random + low runs, ties dropped)
def sign_p(w, l):
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(w, l) + 1)) / 2 ** n)
psign = {}
if 'random' in res['splits'] and 'low' in res['splits']:
    for other in ('repair_g', 'repair_p', 'nohole'):
        psign[other] = []
        for a, b in zip(res['splits']['random']['sign'][other], res['splits']['low']['sign'][other]):
            w = a['wins'] + b['wins']; l = a['losses'] + b['losses']
            psign[other].append(dict(n=a['n'], wins=w, losses=l, ties=len(a['diff']) + len(b['diff']) - w - l, p=sign_p(w, l)))
res['pooled_sign_test'] = psign

# ---------------------------------------------------------------- 2x2 ablation, i60, seeds 0-4 (top: 1 run)
abl = []
for fo in (False, True):
    for hu in (False, True):
        for sp in ('random', 'low', 'top'):
            suf = ('_fo' if fo else '') + ('_hu' if hu else '')
            fs = [f for f in sorted(glob.glob(f'results/baselines/{sp}_K30_i60_a3_s[0-4]{suf}.json'))]
            if not fs: continue
            row = dict(fo=fo, unique_h=hu, split=sp, seeds=[], stitch_r30=[], stitch_r60=[], repair_g_r60=[],
                       repair_p_r60=[], nohole_r60=[], stitch_fail=0, stitch_items=0)
            for f in fs:
                D = json.load(open(f)); hid = set(D['summary']['hidden']); S = D['systems']
                row['seeds'].append(D['summary']['seed'])
                row['stitch_r30'].append(len(hits_upto(S['stitch'], hid, 30)))
                row['stitch_r60'].append(len(hits_upto(S['stitch'], hid, 60)))
                for s in ('repair_g', 'repair_p', 'nohole'): row[s + '_r60'].append(len(hits_upto(S[s], hid, 60)))
                row['stitch_fail'] += sum(r['status'] != 'ok' for r in S['stitch']); row['stitch_items'] += len(S['stitch'])
            K = 30
            for k in ('stitch_r30', 'stitch_r60', 'repair_g_r60', 'repair_p_r60', 'nohole_r60'):
                row[k + '_pct'] = 100 * sum(row[k]) / (K * len(fs))
            row['stitch_minus_repair_g_r60'] = [a - b for a, b in zip(row['stitch_r60'], row['repair_g_r60'])]
            row['stitch_fail_pct'] = 100 * row['stitch_fail'] / row['stitch_items']
            abl.append(row)
res['ablation_i60'] = abl

os.makedirs('results', exist_ok=True)
json.dump(res, open('results/results.json', 'w'), indent=1)

# ---------------------------------------------------------------- terse console print (for the log)
for sp, R in res['splits'].items():
    print(f'\n=== {sp}: seeds {R["seeds"]}  repair rules {R["repair_rules"]}  lens {R["lens"]}')
    print('recall@n mean [min,max] %:')
    for s in SYSTEMS:
        print(f'  {s:9s} ' + ' '.join(f'{n}:{100*R["curves"][s]["recall"][i]["mean"]:.1f}[{100*R["curves"][s]["recall"][i]["min"]:.0f},{100*R["curves"][s]["recall"][i]["max"]:.0f}]'
                                     for i, n in enumerate(NS) if n in (10, 30, 60, 90, 120, 150)))
    print('precision@n mean %:')
    for s in SYSTEMS:
        print(f'  {s:9s} ' + ' '.join(f'{n}:{100*R["curves"][s]["precision"][i]["mean"]:.1f}' for i, n in enumerate(NS) if n in (10, 30, 60, 90, 120, 150)))
    print('library size needed (per run):')
    for s in SYSTEMS: print(f'  {s:9s} ' + '  '.join(f'{t}: {R["need"][s][t]}' for t in map(str, THRESH)))
    for o, d in R['ratio'].items():
        for t, v in d.items():
            print(f'  ratio {o}/stitch @{t}: ' + (f'{v["ratio"]:.2f} CI [{v["ci95"][0]:.2f}, {v["ci95"][1]:.2f}]' if not v.get('censored') else 'censored'))
    print('full RePair grammar:', {k: (v['mean'] if isinstance(v, dict) else v) for k, v in R['repair_full'].items()})
    print('bucket n:', R['bucket_n'])
    for s in SYSTEMS:
        print(f'  {s:9s} ' + ' | '.join(f'n={n}: ' + ' '.join(f'{b}:{R["buckets"][s][n][b]["hits"]}/{R["buckets"][s][n][b]["n"]}' for b in BUCKETS) for n in ('30', '60', '150', 'full')))
print('\npooled ratio:', json.dumps(pool, indent=0))
print('\nablation:')
for r in abl:
    print(f'  fo={r["fo"]!s:5} uH={r["unique_h"]!s:5} {r["split"]:6s} st30 {r["stitch_r30_pct"]:.1f} st60 {r["stitch_r60_pct"]:.1f} rg60 {r["repair_g_r60_pct"]:.1f} rp60 {r["repair_p_r60_pct"]:.1f} nh60 {r["nohole_r60_pct"]:.1f} diff {r["stitch_minus_repair_g_r60"]} fail {r["stitch_fail_pct"]:.0f}%')
