# Count infer/verify status per system over the 12 primary-config i150 baseline files (random + low).
# Output: results/logs/final/status_counts.txt. Used for the checker-failure numbers in the report.
import json, glob, collections
c = collections.defaultdict(collections.Counter)
files = sorted(f for f in glob.glob('results/baselines/*_K30_i150_a3_s?_fo_hu.json') if '/top_' not in f)
for f in files:
    d = json.load(open(f))
    for s, lst in d['systems'].items():
        c[s].update(x['status'] for x in lst)
print('files:', len(files))
for s in sorted(c):
    n = sum(c[s].values())
    print(f'{s}: items={n} ' + ' '.join(f'{k}={v}' for k, v in sorted(c[s].items())))
