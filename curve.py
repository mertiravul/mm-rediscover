# recall@n: Stitch abstractions in learned order vs no-holes baseline in rank order
import json, sys, glob, collections
files = sys.argv[1:]
acc = collections.defaultdict(lambda: [0, 0, 0])
for f in files:
    D = json.load(open(f)); K = D['summary']['K']
    for n in (5, 10, 20, 30, 40, 60, 80, 100, 150):
        if n > len(D['lib']): continue
        s = len(set(l for r in D['lib'][:n] for l in r['match']))
        b = len(set(l for r in D['base'][:n] for l in r['match']))
        a = acc[n]; a[0] += s / K; a[1] += b / K; a[2] += 1
print('n  stitch%  nohole%  runs')
for n in sorted(acc):
    s, b, c = acc[n]; print(n, round(100 * s / c, 1), round(100 * b / c, 1), c)
