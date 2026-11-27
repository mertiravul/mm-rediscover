# table of all finished runs
import json, glob, collections
rows = []
for f in sorted(glob.glob('runs/*.json')):
    if f.endswith('.stitch.json'): continue
    S = json.load(open(f))['summary']
    st = S['stitch']; bs = S['baseline']
    nfail = st['status'].get('unify_fail', 0) + st['status'].get('verify_fail', 0)
    rows.append(((S.get('fo'), S.get('hmode', 'shared')), S['split'], S['iters'], S['seed'], S['K'], st['recall'], st['recall_or_general'], bs['recall'],
                 f"{nfail}/{st['n']}", st['status'].get('verify_fail', 0), round(S['stitch_ratio'], 2), int(S['stitch_s'])))
print('fo split iters seed K stitch_recall stitch_rec+gen nohole_recall unify_fail verify_fail ratio secs')
for r in rows: print(*r)
agg = collections.defaultdict(list)
for r in rows: agg[(r[0], r[1], r[2])].append(r)
print('\nmean recall (%) over seeds: fo split iters | stitch | no-holes | n_seeds | unify-fail rate')
for k, v in sorted(agg.items(), key=lambda kv: (str(kv[0][0]), kv[0][1], kv[0][2])):
    K = v[0][4]
    s = sum(x[5] for x in v) / len(v) / K * 100; b = sum(x[7] for x in v) / len(v) / K * 100
    fr = sum(int(x[8].split('/')[0]) for x in v) / sum(int(x[8].split('/')[1]) for x in v) * 100
    print(k, f'| {s:.1f} | {b:.1f} | {len(v)} | {fr:.0f}%  per-seed stitch={[x[5] for x in v]} base={[x[7] for x in v]}')
