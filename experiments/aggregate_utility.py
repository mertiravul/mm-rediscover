# Aggregate results/utility_runs/*.json -> results/utility.json + printed tables (results/utility_tables.txt).
import json, glob, os, statistics, random, math
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(os.path.dirname(HERE))
T975 = {5: 2.5706, 11: 2.2010}
SYS = ['stitch', 'repair_g', 'nohole', 'setmm', 'original', 'stitch_all', 'stitch30', 'repair_g30']

def stats(lens, inl, keys):
    r = [1 - lens[l] / inl[l] for l in keys]
    return dict(n=len(keys), total=1 - sum(lens[l] for l in keys) / sum(inl[l] for l in keys),
                mean=statistics.fmean(r), median=statistics.median(r),
                frac_shortened=sum(x > 0 for x in r) / len(r),
                median_if_shortened=statistics.median([x for x in r if x > 0]) if any(x > 0 for x in r) else 0.0)

runs = {}
for f in sorted(glob.glob('results/utility_runs/*.json')):
    d = json.load(open(f)); inl = d['inlined']
    subsets = dict(all=d['held'], uses_hidden=[l for l in d['held'] if d['uses_hidden'][l]])
    out = dict(split=d['split'], seed=d['seed'], n_held=d['n_held'], held_range=d['held_range'], systems={})
    for s in SYS:
        lens = d['original'] if s == 'original' else d['systems'][s]['len']
        out['systems'][s] = {k: stats(lens, inl, v) for k, v in subsets.items()}
        if s != 'original':
            m = d['systems'][s]
            out['systems'][s]['meta'] = dict(items=m['items'], items_ok=m['items_ok'], items_used=m['items_used'],
                                             roundtrip_fail=m['roundtrip_fail'], skipped=m['skipped'])
    runs[d['tag']] = out

def ci(xs, B=10000, seed=0):
    n = len(xs); m = statistics.fmean(xs)
    sd = statistics.stdev(xs) if n > 1 else 0.0
    h = T975.get(n - 1, 1.96) * sd / math.sqrt(n)
    rng = random.Random(seed); bs = sorted(statistics.fmean(rng.choices(xs, k=n)) for _ in range(B))
    return dict(mean=m, t95=[m - h, m + h], boot95=[bs[int(0.025 * B)], bs[int(0.975 * B) - 1]],
                min=min(xs), max=max(xs), n_seeds=n, per_seed=xs)

agg = {}
groups = dict(random=[t for t in runs if runs[t]['split'] == 'random'], low=[t for t in runs if runs[t]['split'] == 'low'])
groups['random+low'] = groups['random'] + groups['low']
for g, tags in groups.items():
    agg[g] = {}
    for sub in ('all', 'uses_hidden'):
        agg[g][sub] = {}
        for s in SYS:
            agg[g][sub][s] = {m: ci([runs[t]['systems'][s][sub][m] for t in tags])
                              for m in ('total', 'mean', 'median', 'frac_shortened')}
        diffs = {}
        for a, b in (('stitch', 'repair_g'), ('stitch', 'nohole'), ('stitch', 'setmm'), ('repair_g', 'setmm'), ('stitch30', 'setmm'), ('stitch30', 'repair_g30')):
            for m in ('total', 'mean'):
                xs = [runs[t]['systems'][a][sub][m] - runs[t]['systems'][b][sub][m] for t in tags]
                c = ci(xs); c['wins'] = sum(x > 0 for x in xs); c['ties'] = sum(x == 0 for x in xs)
                diffs[f'{a}-{b}:{m}'] = c
        agg[g][sub]['paired'] = diffs

json.dump(dict(description='Proof-length reduction on held-out set.mm theorems 2001-3000 (database order) after '
               'rewriting with each n=60 library learned on the first 2000 theorems with K=30 hidden lemmas '
               '(fo + unique H Stitch runs). reduction = 1 - len(rewritten)/len(inlined), len = essential proof-tree '
               'nodes. setmm = set.mm hidden lemmas via the same rewriter; original = set.mm proof as written. '
               'CIs are over seeds (t and percentile bootstrap). See UTILITY.md.',
               script='experiments/utility.py, experiments/aggregate_utility.py', per_run=runs, aggregate=agg),
          open('results/utility.json', 'w'), indent=1)

pct = lambda x: '%.2f' % (100 * x)
lines = []
for g in ('random', 'low', 'random+low'):
    for sub in ('all', 'uses_hidden'):
        n = [runs[t]['systems']['stitch'][sub]['n'] for t in groups[g]]
        lines.append(f'\n== {g} | held-out subset={sub} | theorems per run {min(n)}-{max(n)} | seeds={len(groups[g])}')
        lines.append('system      total% [t95]              mean% [t95]              median%  shortened%')
        for s in SYS:
            A = agg[g][sub][s]
            lines.append('%-10s  %6s [%6s,%6s]   %6s [%6s,%6s]   %6s   %6s' % (
                s, pct(A['total']['mean']), pct(A['total']['t95'][0]), pct(A['total']['t95'][1]),
                pct(A['mean']['mean']), pct(A['mean']['t95'][0]), pct(A['mean']['t95'][1]),
                pct(A['median']['mean']), pct(A['frac_shortened']['mean'])))
        for k, c in agg[g][sub]['paired'].items():
            lines.append('  diff %-24s %6s pts [t95 %6s,%6s] [boot %6s,%6s] wins %d/%d ties %d' % (
                k, pct(c['mean']), pct(c['t95'][0]), pct(c['t95'][1]), pct(c['boot95'][0]), pct(c['boot95'][1]),
                c['wins'], c['n_seeds'], c['ties']))
t = 'top_K30_i60_a3_s0_fo_hu'
if t in runs:
    lines.append('\n== top (1 run; stitch_core rewrite panicked, fallback used; skipped: %s)' %
                 {s: runs[t]['systems'][s]['meta']['skipped'] for s in SYS if s != 'original'})
    for sub in ('all', 'uses_hidden'):
        lines.append('  ' + sub + ': ' + ', '.join('%s total %s mean %s' % (s, pct(runs[t]['systems'][s][sub]['total']),
                     pct(runs[t]['systems'][s][sub]['mean'])) for s in SYS))
lines.append('\nper-run meta (items / verified / used in rewrites / roundtrip failures):')
for t, r in runs.items():
    lines.append('  %-28s ' % t + ' '.join('%s=%d/%d/%d/%d' % (s, m['items'], m['items_ok'], m['items_used'], m['roundtrip_fail'])
                 for s in SYS if s != 'original' for m in [r['systems'][s]['meta']]))
open('results/utility_tables.txt', 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
