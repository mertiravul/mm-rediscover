# Rerun check: compare a fresh random/seed-1 i150 run against the stored files and results.json.
import json, sys
sys.path.insert(0, ".")  # run from the repository root: python results/rerun_check/compare.py
sys.argv = ['curves']
exec(open('experiments/curves.py').read().split("NS = list")[0])  # load scoring helpers only
a = json.load(open('results/stitch/random_K30_i150_a3_s1_fo_hu.stitch.json'))['abstractions']
b = json.load(open('results/rerun_check/runs/random_K30_i150_a3_s1_fo_hu.stitch.json'))['abstractions']
print('stitch abstractions stored/rerun:', len(a), len(b), 'identical bodies in order:', [x['body'] for x in a] == [x['body'] for x in b])
S0 = json.load(open('results/baselines/random_K30_i150_a3_s1_fo_hu.json'))
S1 = json.load(open('results/rerun_check/runs2/random_K30_i150_a3_s1_fo_hu.json'))
print('hidden identical:', S0['summary']['hidden'] == S1['summary']['hidden'])
hid = set(S1['summary']['hidden'])
R = json.load(open('results/results.json'))['splits']['random']
idx = R['seeds'].index(1)
for s in ['stitch', 'repair_g', 'repair_p', 'nohole', 'frag']:
    same = [(r['match'], r['status']) for r in S0['systems'][s]] == [(r['match'], r['status']) for r in S1['systems'][s]]
    rec = [len(hits_upto(S1['systems'][s], hid, n)) for n in range(10, 151, 10)]
    stored = [round(R['curves'][s]['recall'][i]['per_run'][idx] * 30) for i in range(15)]
    print(f'{s:9s} items={len(S1["systems"][s])} match-lists identical={same} rerun clean hits@10..150={rec} results.json={stored} equal={rec == stored}')
full = len(hits_upto(S1['systems']['repair_g'], hid, 10**6))
print('repair full grammar rules', S1['repair']['rules'], 'clean hits', full, 'results.json', round(R['repair_full']['recall']['per_run'][idx] * 30), R['repair_full']['rules']['per_run'][idx])
cs, _ = first_hit_ranks(S1['systems']['stitch'], hid); cr, _ = first_hit_ranks(S1['systems']['repair_g'], hid)
need = lambda cum, k: next((i for i, c in enumerate(cum) if c >= k), None)
for t, k in ((0.4, 12), (0.5, 15), (0.6, 18)):
    print(f'need@{t}: stitch {need(cs, k)} (json {R["need"]["stitch"][str(t)][idx]}), repair_g {need(cr, k)} (json {R["need"]["repair_g"][str(t)][idx]})')
