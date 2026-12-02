"""Build slides/race/race.html: a visual replay of demo runs (the race) and of H1 (the time machine).

Reads every saved demo run in results/demo_cache/ and the H1 Stitch library in results/history/.
Writes one self-contained page (no network). Rerun after a live demo run to include it.
Run from the repository root: python slides/race/make_race.py
"""
import glob
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = HERE / "race.html"

SYM = [('<->', '↔'), ('->', '→'), ('-/\\', '⊼'), ('/\\', '∧'), ('\\/', '∨'), ('-.', '¬'), ('A.', '∀'), ('E.', '∃'),
       ('T.', '⊤'), ('F.', '⊥')]
GREEK = dict(ph='φ', ps='ψ', ch='χ', th='θ', ta='τ', et='η', ze='ζ', si='σ', rh='ρ', mu='μ', la='λ', ka='κ')


def pretty(stmt):
    toks = stmt.split()
    if toks and toks[0] == '|-':
        toks = toks[1:]
    out = []
    for t in toks:
        for a, b in SYM:
            if t == a:
                t = b
                break
        out.append(GREEK.get(t, t))
    s = ' '.join(out)
    s = re.sub(r'\( ', '(', s)
    s = re.sub(r' \)', ')', s)
    return s


def rule(hyps, goal):
    h = ',  '.join(pretty(x) for x in hyps)
    return (h + '  ⊢  ' if h else '⊢  ') + pretty(goal)


MENU_NAMES = {}
try:
    src = (REPO / 'demo.py').read_text()
    for lab, q, name in re.findall(r"""\('([^']+)', (['"])(.+?)\2\)""", src.split('MENU = [', 1)[1].split(']\n', 1)[0]):
        MENU_NAMES[lab] = name
except Exception:
    pass

def convert(d, base):
    """One demo run (the dict demo.py saves) -> what the race page needs."""
    if d.get('picked'):
        label = 'Audience pick: ' + ', '.join(d['picked'])
        order = 1
    else:
        label = f'Seed {d["seed"]}: ' + ', '.join(d['hidden'][3:])
        order = 0 if d['seed'] == 1 else 2
    lemmas = []
    for L in d['lemmas']:
        h = d['stitch_hits'].get(L['name'])
        lemmas.append(dict(
            name=L['name'], uses=L['uses'], stmt=rule(L['hyps'], L['goal']),
            fixed=L['name'] in ('syl', 'ex', 'jca'), plain=MENU_NAMES.get(L['name'], ''),
            s=h['idx'] if h else None, stree=h['tree'] if h else None,
            r=d['repair']['first'].get(L['name'])))
    return dict(id=base, label=label, order=order, n=d['stitch']['n'], rules=d['repair']['rules'],
                recorded=d.get('recorded', ''), wall=round(d.get('wall_secs', 0), 1), lemmas=lemmas,
                novel=d.get('n_novel', 0))


def load_runs():
    runs = []
    for f in sorted(glob.glob(str(REPO / 'results/demo_cache/*.json'))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if 'repair' not in d or 'stitch_hits' not in d:
            continue
        runs.append(convert(d, os.path.basename(f)))
    runs.sort(key=lambda r: (r['order'], r['label']))
    return runs


def load_h1():
    """H1 (time split): Stitch's 150 items on set.mm as of 2016, and which lemmas added by 2024 they match."""
    try:
        lib = json.load(open(REPO / 'results/history/stitch_2016_N2000_i150_a3_s0_unique.json'))['lib']
    except Exception as e:
        print('H1 data not available:', e)
        return None
    items = []
    for i, x in enumerate(lib, 1):
        items.append(dict(i=i, ok=x['status'] == 'ok', hit=(x.get('region_new') or [None])[0],
                          elsewhere=None if x.get('region_new') else (x.get('any_new') or [None])[0],
                          stmt=rule(x['hyps'], x['goal']) if x['status'] == 'ok' else ''))
    return dict(items=items, targets=155, adopted=107, subtrees=3, random=0.4, guess=10)


def menu():
    """The --pick menu, with statements taken from the pre-recorded pick runs."""
    out = []
    for lab, name in MENU_NAMES.items():
        stmt = ''
        f = REPO / f'results/demo_cache/run_pick_{lab}_i40.json'
        if f.exists():
            for L in json.load(open(f))['lemmas']:
                if L['name'] == lab:
                    stmt = rule(L['hyps'], L['goal'])
        out.append(dict(label=lab, name=name, stmt=stmt))
    return out


def page(live=False):
    data = dict(runs=load_runs(), h1=load_h1(), menu=menu(), live=live)
    return (HERE / 'race_template.html').read_text().replace('/*DATA*/null', json.dumps(data, ensure_ascii=False))


if __name__ == '__main__':
    OUT.write_text(page(live=False))
    print('wrote', OUT)
