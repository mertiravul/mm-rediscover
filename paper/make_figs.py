"""Figures and LaTeX tables for the mm-rediscover report.

Reads only results/results.json and results/utility.json. Computes nothing new except
pooling and formatting. Writes paper/figs/*.{pdf,png} and paper/tables/*.tex.

    ../.venv/bin/python paper/make_figs.py
"""
import json, os, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, '..', 'results', 'results.json')))
UPATH = os.path.join(HERE, '..', 'results', 'utility.json')
U = json.load(open(UPATH)) if os.path.exists(UPATH) else None
FIGS = os.path.join(HERE, 'figs'); TABS = os.path.join(HERE, 'tables')
os.makedirs(FIGS, exist_ok=True); os.makedirs(TABS, exist_ok=True)

# Okabe-Ito, colorblind-safe
C = dict(stitch='#0072B2', repair_g='#E69F00', repair_p='#E69F00', nohole='#009E73',
         frag='#CC79A7', setmm='#555555')
LABEL = dict(stitch='Stitch', repair_g='Tree RePair', repair_p='RePair (by savings)',
             nohole='Closed subtrees', frag='Fragment miner', setmm='set.mm lemmas (K=30)')
STYLE = dict(stitch=dict(ls='-', marker='o'), repair_g=dict(ls='-', marker='s'),
             repair_p=dict(ls=':', marker=None), nohole=dict(ls='--', marker='^'),
             frag=dict(ls='-.', marker='D'))
SPLITNAME = dict(random='Random split (usage $\\geq$ 3)', low='Low-usage split (usage 3-10)')
SPLITNAME_PLAIN = dict(random='Random split', low='Low-usage split')

plt.rcParams.update({
    'font.size': 12, 'axes.titlesize': 13, 'axes.labelsize': 12.5, 'legend.fontsize': 11,
    'xtick.labelsize': 11, 'ytick.labelsize': 11, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.grid': True, 'grid.alpha': 0.25, 'grid.linewidth': 0.6,
    'lines.linewidth': 2.2, 'lines.markersize': 5.5, 'savefig.bbox': 'tight', 'pdf.fonttype': 42,
    'ps.fonttype': 42, 'figure.dpi': 100,
})


def save(fig, name):
    for ext in ('pdf', 'png'):
        fig.savefig(os.path.join(FIGS, f'{name}.{ext}'), dpi=220 if ext == 'png' else None)
    plt.close(fig)
    print('wrote figs/' + name)


def series(split, sys, metric):
    S = R['splits'][split]
    pts = S['curves'][sys][metric]
    ns = S['n_grid']
    return (ns, [100 * p['mean'] for p in pts], [100 * p['min'] for p in pts],
            [100 * p['max'] for p in pts])


def nruns(split):
    return len(R['splits'][split]['seeds'])


# ---------------------------------------------------------------- Fig 1: recall@n
FULL_X = 172  # where the "full grammar" point sits on the x axis


def recall_panel(ax, split, systems, band=True, full=True):
    for s in systems:
        ns, m, lo, hi = series(split, s, 'recall')
        st = STYLE[s]
        ax.plot(ns, m, color=C[s], ls=st['ls'], marker=st['marker'], label=LABEL[s], zorder=3)
        if band:
            ax.fill_between(ns, lo, hi, color=C[s], alpha=0.13, lw=0, zorder=1)
    if full:
        f = R['splits'][split]['repair_full']
        m, lo, hi = 100 * f['recall']['mean'], 100 * f['recall']['min'], 100 * f['recall']['max']
        ax.errorbar([FULL_X], [m], yerr=[[m - lo], [hi - m]], fmt='s', color=C['repair_g'],
                    mfc='white', mew=2, ms=7, capsize=4, lw=1.6, zorder=4)
        ax.axvline(161, color='0.6', lw=0.8, ls=(0, (2, 2)))
        rules = f['rules']
        ax.set_xticks([0, 30, 60, 90, 120, 150, FULL_X])
        ax.set_xticklabels(['0', '30', '60', '90', '120', '150',
                            f'full\n({rules["min"]}-{rules["max"]})'])
    ax.set_xlim(0, FULL_X + 8 if full else 155)
    ax.set_ylim(0, 100)
    ax.set_xlabel('Library size $n$ (first $n$ items)')


fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
SYS1 = ['stitch', 'repair_g', 'nohole', 'frag']
for ax, sp in zip(axes, ['random', 'low']):
    recall_panel(ax, sp, SYS1)
    ax.set_title(f'{SPLITNAME[sp]}, {nruns(sp)} runs')
axes[0].set_ylabel('Hidden lemmas recovered (%)')
h, l = axes[0].get_legend_handles_labels()
h.append(Line2D([], [], color=C['repair_g'], marker='s', mfc='white', mew=2, ls='none', ms=7))
l.append('Tree RePair, full grammar')
fig.legend(h, l, loc='lower center', ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.17))
fig.text(0.5, -0.2, 'Lines: mean over runs. Bands and error bars: min-max over runs. '
         'K = 30 hidden lemmas per run.', ha='center', fontsize=10, color='0.35')
save(fig, 'fig1_recall_at_n')

# slide variant: Stitch vs RePair only, random split, big text
with plt.rc_context({'font.size': 15, 'axes.labelsize': 16, 'axes.titlesize': 16,
                     'legend.fontsize': 14, 'xtick.labelsize': 14, 'ytick.labelsize': 14,
                     'lines.linewidth': 3}):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, sp in zip(axes, ['random', 'low']):
        recall_panel(ax, sp, ['stitch', 'repair_g', 'nohole'])
        ax.set_title(SPLITNAME_PLAIN[sp])
        ax.axhline(50, color='0.3', lw=1, ls=':')
    axes[0].set_ylabel('Hidden lemmas recovered (%)')
    h, l = axes[0].get_legend_handles_labels()
    h.append(Line2D([], [], color=C['repair_g'], marker='s', mfc='white', mew=2, ls='none', ms=8))
    l.append('Tree RePair, full grammar')
    axes[0].legend(h, l, loc='upper left', frameon=False)
    axes[1].text(3, 51.5, '50% recall', fontsize=12, color='0.3')
    save(fig, 'slide_recall_at_n')

# ---------------------------------------------------------------- Fig 1b: size needed
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), sharey=True)
levels = ['0.4', '0.5', '0.6']
for ax, sp in zip(axes, ['random', 'low']):
    S = R['splits'][sp]
    for i, t in enumerate(levels):
        st, rp = S['need']['stitch'][t], S['need']['repair_g'][t]
        k = len(st)
        offs = [(j - (k - 1) / 2) * 0.025 for j in range(k)]
        for j in range(k):
            ax.plot([i - 0.22 + offs[j], i + 0.22 + offs[j]], [st[j], rp[j]], color='0.75', lw=1, zorder=1)
        ax.scatter([i - 0.22 + o for o in offs], st, color=C['stitch'], s=34, zorder=3,
                   label='Stitch' if i == 0 else None)
        ax.scatter([i + 0.22 + o for o in offs], rp, color=C['repair_g'], marker='s', s=34, zorder=3,
                   label='Tree RePair' if i == 0 else None)
        r = S['ratio']['repair_g'][t]
        ax.text(i, max(max(st), max(rp)) + 8, f'{r["ratio"]:.2f}$\\times$\n[{r["ci95"][0]:.2f}, {r["ci95"][1]:.2f}]',
                ha='center', va='bottom', fontsize=10.5)
    ax.set_xticks(range(3)); ax.set_xticklabels(['40%', '50%', '60%'])
    ax.set_xlabel('Target recall')
    ax.set_title(f'{SPLITNAME_PLAIN[sp]}, {nruns(sp)} runs')
    ax.set_ylim(0, 165); ax.grid(axis='x', visible=False)
axes[0].set_ylabel('Library size needed')
axes[0].legend(loc='upper left', frameon=False)
fig.text(0.5, -0.04, 'Each dot is one run; gray lines pair the two systems on the same hidden set. '
         'Text: RePair/Stitch ratio of mean sizes, 95% seed-bootstrap CI.', ha='center',
         fontsize=10, color='0.35')
save(fig, 'fig1b_size_to_reach_recall')

# ---------------------------------------------------------------- Fig 2: by lemma size
BANDS = ['2', '3-5', '6+']
BANDNAME = {'2': '2-step lemmas', '3-5': '3-5-step lemmas', '6+': '6+-step lemmas'}
SYS2 = ['stitch', 'repair_g', 'nohole']
fig, axes = plt.subplots(2, 3, figsize=(12, 7.2), sharey=True, sharex=True)
for r_i, sp in enumerate(['random', 'low']):
    S = R['splits'][sp]
    ns = S['n_grid']
    for c_i, b in enumerate(BANDS):
        ax = axes[r_i, c_i]
        for s in SYS2:
            ys = [S['buckets'][s][str(n)][b]['pct'] for n in ns]
            ax.plot(ns, ys, color=C[s], ls=STYLE[s]['ls'], marker=STYLE[s]['marker'], label=LABEL[s])
        full = S['buckets']['repair_g']['full'][b]
        ax.plot([FULL_X], [full['pct']], 's', color=C['repair_g'], mfc='white', mew=2, ms=7)
        ax.axvline(161, color='0.6', lw=0.8, ls=(0, (2, 2)))
        ax.set_xticks([0, 50, 100, 150, FULL_X]); ax.set_xticklabels(['0', '50', '100', '150', 'full'])
        ax.set_xlim(0, FULL_X + 8); ax.set_ylim(0, 100)
        n_b = S['bucket_n'][b]
        ax.set_title(f'{BANDNAME[b]} ({n_b} lemma-runs)', fontsize=12)
        if c_i == 0:
            ax.set_ylabel(f'{SPLITNAME_PLAIN[sp]}\nrecovered (%)')
        if r_i == 1:
            ax.set_xlabel('Library size $n$')
h, l = axes[0, 0].get_legend_handles_labels()
h.append(Line2D([], [], color=C['repair_g'], marker='s', mfc='white', mew=2, ls='none', ms=7))
l.append('Tree RePair, full grammar')
fig.legend(h, l, loc='lower center', ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.04))
fig.text(0.5, -0.075, 'Pooled over 6 runs per split. Lemma size = essential steps in the lemma\'s own '
         'set.mm proof. Counts are lemma-runs.', ha='center', fontsize=10, color='0.35')
fig.tight_layout()
save(fig, 'fig2_recall_by_lemma_size')

# ---------------------------------------------------------------- Fig 3: precision
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
for ax, sp in zip(axes, ['random', 'low']):
    for s in SYS1:
        ns, m, lo, hi = series(sp, s, 'precision')
        ax.plot(ns, m, color=C[s], ls=STYLE[s]['ls'], marker=STYLE[s]['marker'], label=LABEL[s], zorder=3)
        ax.fill_between(ns, lo, hi, color=C[s], alpha=0.13, lw=0, zorder=1)
    f = R['splits'][sp]['repair_full']['precision']
    m, lo, hi = 100 * f['mean'], 100 * f['min'], 100 * f['max']
    ax.errorbar([FULL_X], [m], yerr=[[m - lo], [hi - m]], fmt='s', color=C['repair_g'], mfc='white',
                mew=2, ms=7, capsize=4, lw=1.6)
    ax.axvline(161, color='0.6', lw=0.8, ls=(0, (2, 2)))
    rules = R['splits'][sp]['repair_full']['rules']
    ax.set_xticks([0, 30, 60, 90, 120, 150, FULL_X])
    ax.set_xticklabels(['0', '30', '60', '90', '120', '150', f'full\n({rules["min"]}-{rules["max"]})'])
    ax.set_xlim(0, FULL_X + 8); ax.set_ylim(0, 75)
    ax.set_xlabel('Library size $n$')
    ax.set_title(f'{SPLITNAME[sp]}, {nruns(sp)} runs')
axes[0].set_ylabel('Precision@$n$ (% of items that\nare a hidden lemma)')
h, l = axes[0].get_legend_handles_labels()
h.append(Line2D([], [], color=C['repair_g'], marker='s', mfc='white', mew=2, ls='none', ms=7))
l.append('Tree RePair, full grammar')
fig.legend(h, l, loc='lower center', ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.17))
fig.text(0.5, -0.2, 'Mean over runs, min-max bands. Closed subtrees run out of candidates at 116-150 '
         'items; past that, precision divides by the items available.', ha='center', fontsize=10, color='0.35')
save(fig, 'fig3_precision_at_n')

# recall vs precision trajectories
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8), sharey=True, sharex=True)
for ax, sp in zip(axes, ['random', 'low']):
    for s in SYS1:
        ns, rm, _, _ = series(sp, s, 'recall')
        _, pm, _, _ = series(sp, s, 'precision')
        ax.plot(rm, pm, color=C[s], ls=STYLE[s]['ls'], marker=STYLE[s]['marker'], label=LABEL[s], zorder=3)
        for n, x, y in zip(ns, rm, pm):
            if s in ('stitch', 'repair_g') and n in (30, 60, 150):
                ax.annotate(f'{n}', (x, y), textcoords='offset points',
                            xytext=(4, 6) if s == 'stitch' else (4, -14), fontsize=9.5, color=C[s])
    f = R['splits'][sp]['repair_full']
    ax.plot([100 * f['recall']['mean']], [100 * f['precision']['mean']], 's', color=C['repair_g'],
            mfc='white', mew=2, ms=8, zorder=4)
    ax.annotate(f'full grammar\n(~{f["rules"]["mean"]:.0f} rules)',
                (100 * f['recall']['mean'], 100 * f['precision']['mean']), textcoords='offset points',
                xytext=(-10, -6), ha='right', va='top', fontsize=9.5, color='0.25')
    ax.set_xlim(0, 100); ax.set_ylim(0, 55)
    ax.set_xlabel('Recall (% of hidden lemmas recovered)')
    ax.set_title(f'{SPLITNAME_PLAIN[sp]}, {nruns(sp)} runs')
axes[0].set_ylabel('Precision (%)')
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.11))
fig.text(0.5, -0.14, 'Each point is one library size n = 10, 20, ..., 150 (means over runs); numbers mark n.',
         ha='center', fontsize=10, color='0.35')
save(fig, 'fig3b_recall_vs_precision')

# ---------------------------------------------------------------- Fig 4: utility
if U is not None:
    A = U['aggregate']['random+low']
    systems = ['stitch', 'repair_g', 'nohole', 'setmm']
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
    subsets = [('all', 'All 1000 held-out theorems'), ('uses_hidden', 'Held-out theorems that use a hidden lemma')]
    for ax, (sub, title) in zip(axes, subsets):
        xs = range(len(systems))
        ymax = 1.15 * max(100 * A[sub][s]['total']['t95'][1] for s in systems)
        ax.set_ylim(0, ymax)
        for x, s in zip(xs, systems):
            t = A[sub][s]['total']
            m = 100 * t['mean']; lo, hi = 100 * t['t95'][0], 100 * t['t95'][1]
            ax.bar(x, m, color=C[s], width=0.62, alpha=0.9 if s != 'setmm' else 0.55,
                   hatch='//' if s == 'setmm' else None, edgecolor='white' if s != 'setmm' else '0.3')
            ax.errorbar(x, m, yerr=[[m - lo], [hi - m]], color='0.15', capsize=5, lw=1.4)
            ax.text(x + 0.08, m + 0.015 * ymax, f'{m:.2f}', ha='left', va='bottom', fontsize=10.5)
        ax.set_xticks(list(xs))
        ax.set_xticklabels(['Stitch\n(60)', 'Tree RePair\n(60)', 'Closed\nsubtrees (60)', 'set.mm\nlemmas (30)'])
        ax.set_title(title, fontsize=12.5)
        ax.grid(axis='x', visible=False)
    axes[0].set_ylabel('Total proof-length reduction (%)')
    nrun = A['all']['stitch']['total']['n_seeds']
    fig.text(0.5, -0.04, f'Held-out = set.mm theorems 2001-3000. Pooled over {nrun} runs (random + low splits). '
             'Error bars: 95% t interval over runs.', ha='center', fontsize=10, color='0.35')
    fig.tight_layout()
    save(fig, 'fig4_utility_heldout')

# ---------------------------------------------------------------- LaTeX tables
def wtab(name, body):
    with open(os.path.join(TABS, name), 'w') as fh:
        fh.write(body)
    print('wrote tables/' + name)


# T1: naming ablation 2x2 with RePair
ab = R['ablation_i60']
rows = []
for sp in ['random', 'low']:
    for fo in [False, True]:
        for uh in [False, True]:
            a = next(x for x in ab if x['split'] == sp and x['fo'] == fo and x['unique_h'] == uh)
            wins = sum(1 for d in a['stitch_minus_repair_g_r60'] if d > 0)
            losses = sum(1 for d in a['stitch_minus_repair_g_r60'] if d < 0)
            bold = fo and uh
            st = f'{a["stitch_r60_pct"]:.1f}'
            rows.append((sp, 'first-order' if fo else 'default', 'per-theorem' if uh else 'shared',
                         f'{a["stitch_r30_pct"]:.1f}', ('\\textbf{%s}' % st) if bold else st,
                         f'{a["repair_g_r60_pct"]:.1f}', f'{a["nohole_r60_pct"]:.1f}',
                         f'{a["stitch_fail_pct"]:.0f}', f'{wins}/{losses}', len(a['seeds'])))
nseeds = rows[0][-1]
body = ['% generated by paper/make_figs.py from results/results.json (ablation_i60)',
        '\\begin{table}[t]', '\\centering', '\\small',
        '\\caption{Naming ablation. Stitch mode $\\times$ hypothesis naming, 60 Stitch iterations, '
        f'{nseeds} seeds per split. Clean recall in \\%. RePair treats every hypothesis leaf as a '
        'parameter, so its hits are identical under both namings. W/L: runs where Stitch has more / '
        'fewer clean hits than RePair at $n=60$.}',
        '\\label{tab:ablation}',
        '\\begin{tabular}{lllrrrrrc}', '\\toprule',
        'Split & Stitch mode & Hyp.\\ names & Stitch R@30 & Stitch R@60 & RePair R@60 & Closed R@60 & Stitch fail \\% & W/L vs RePair \\\\',
        '\\midrule']
prev = None
for r in rows:
    if prev is not None and r[0] != prev:
        body.append('\\midrule')
    body.append(f'{r[0] if r[0] != prev else ""} & {r[1]} & {r[2]} & {r[3]} & {r[4]} & {r[5]} & {r[6]} & {r[7]} & {r[8]} \\\\')
    prev = r[0]
body += ['\\bottomrule', '\\end{tabular}', '\\end{table}', '']
wtab('tab_ablation.tex', '\n'.join(body))

# T2: library size to reach recall, ratio CI
body = ['% generated by paper/make_figs.py from results/results.json (splits.*.need, ratio; pooled_random_low_ratio)',
        '\\begin{table}[t]', '\\centering', '\\small',
        '\\caption{Library size needed to reach a recall level (smallest $n$ whose first $n$ items '
        'contain $\\lceil t\\cdot 30\\rceil$ clean hits). Mean over runs, min--max in parentheses. '
        'RePair uses its full grammar, so it is never censored. Ratio = RePair mean / Stitch mean; '
        '95\\% CI from 10{,}000 bootstrap resamples of runs (pooled: stratified by split).}',
        '\\label{tab:size}',
        '\\begin{tabular}{llrrrr}', '\\toprule',
        'Split & Recall & Stitch & Tree RePair & Ratio & 95\\% CI \\\\', '\\midrule']
for sp in ['random', 'low']:
    S = R['splits'][sp]
    for i, t in enumerate(levels):
        st, rp = S['need']['stitch'][t], S['need']['repair_g'][t]
        r = S['ratio']['repair_g'][t]
        lab = f'{sp} ({len(st)} runs)' if i == 0 else ''
        body.append(f'{lab} & {int(float(t)*100)}\\% & {sum(st)/len(st):.1f} ({min(st)}--{max(st)}) & '
                    f'{sum(rp)/len(rp):.1f} ({min(rp)}--{max(rp)}) & {r["ratio"]:.2f} & '
                    f'[{r["ci95"][0]:.2f}, {r["ci95"][1]:.2f}] \\\\')
    body.append('\\midrule')
P = R['pooled_random_low_ratio']['repair_g']
for i, t in enumerate(levels):
    lab = 'pooled (12 runs)' if i == 0 else ''
    body.append(f'{lab} & {int(float(t)*100)}\\% & & & {P[t]["ratio"]:.2f} & [{P[t]["ci95"][0]:.2f}, {P[t]["ci95"][1]:.2f}] \\\\')
body += ['\\bottomrule', '\\end{tabular}', '\\end{table}', '']
wtab('tab_size_to_reach.tex', '\n'.join(body))

# T3: precision@60 (and recall@60) with full-grammar anchor
i60 = R['splits']['random']['n_grid'].index(60)
body = ['% generated by paper/make_figs.py from results/results.json (curves.*.precision/recall at n=60, repair_full)',
        '\\begin{table}[t]', '\\centering', '\\small',
        '\\caption{Precision and recall at library size 60, mean over 6 runs per split (min--max). '
        'Precision = share of library items that are a clean hit. The last row is RePair run to '
        'exhaustion: high recall, low precision.}',
        '\\label{tab:precision}',
        '\\begin{tabular}{lrrrr}', '\\toprule',
        ' & \\multicolumn{2}{c}{Random} & \\multicolumn{2}{c}{Low usage} \\\\',
        '\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}',
        'System ($n$ items) & Precision & Recall & Precision & Recall \\\\', '\\midrule']


def cell(p):
    return f'{100*p["mean"]:.1f} ({100*p["min"]:.0f}--{100*p["max"]:.0f})'


for s in ['stitch', 'repair_g', 'repair_p', 'nohole', 'frag']:
    cells = []
    for sp in ['random', 'low']:
        c = R['splits'][sp]['curves'][s]
        cells += [cell(c['precision'][i60]), cell(c['recall'][i60])]
    name = LABEL[s] + ' (60)'
    if s == 'stitch':
        cells = [f'\\textbf{{{x.split(" ")[0]}}} {" ".join(x.split(" ")[1:])}' for x in cells]
    body.append(f'{name} & ' + ' & '.join(cells) + ' \\\\')
body.append('\\midrule')
fr, fl = R['splits']['random']['repair_full'], R['splits']['low']['repair_full']
rr = f'{fr["rules"]["min"]}--{fr["rules"]["max"]}'
rl = f'{fl["rules"]["min"]}--{fl["rules"]["max"]}'
body.append(f'Tree RePair, full grammar ({rr} / {rl}) & {cell(fr["precision"])} & {cell(fr["recall"])} & '
            f'{cell(fl["precision"])} & {cell(fl["recall"])} \\\\')
body += ['\\bottomrule', '\\end{tabular}', '\\end{table}', '']
wtab('tab_precision60.tex', '\n'.join(body))

# T4: utility (bonus)
if U is not None:
    A = U['aggregate']['random+low']
    def uc(sub, s):
        t = A[sub][s]['total']
        return f'{100*t["mean"]:.2f} [{100*t["t95"][0]:.2f}, {100*t["t95"][1]:.2f}]'
    def um(sub, s):
        return f'{100*A[sub][s]["mean"]["mean"]:.2f}'
    nrun = A['all']['stitch']['total']['n_seeds']
    body = ['% generated by paper/make_figs.py from results/utility.json (aggregate.random+low)',
            '\\begin{table}[t]', '\\centering', '\\small',
            '\\caption{Proof-length reduction on 1000 held-out set.mm theorems (2001--3000) after '
            f'rewriting with each library. Pooled over {nrun} runs (random + low splits); '
            '95\\% $t$ interval over runs. ``Total\'\' = 1 $-$ total rewritten length / total length; '
            '``mean\'\' = mean per-theorem reduction. Length = essential proof-tree nodes.}',
            '\\label{tab:utility}',
            '\\begin{tabular}{lrrrr}', '\\toprule',
            ' & \\multicolumn{2}{c}{All 1000} & \\multicolumn{2}{c}{Uses a hidden lemma} \\\\',
            '\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}',
            'Library (items) & Total \\% & Mean \\% & Total \\% & Mean \\% \\\\', '\\midrule']
    names = [('stitch', 'Stitch (60)'), ('repair_g', 'Tree RePair (60)'), ('nohole', 'Closed subtrees (60)'),
             ('stitch30', 'Stitch (30)'), ('repair_g30', 'Tree RePair (30)'), ('setmm', 'set.mm hidden lemmas (30)')]
    for s, nm in names:
        if s == 'stitch30':
            body.append('\\midrule')
        if s == 'setmm':
            body.append('\\midrule')
        body.append(f'{nm} & {uc("all", s)} & {um("all", s)} & {uc("uses_hidden", s)} & {um("uses_hidden", s)} \\\\')
    body += ['\\bottomrule', '\\end{tabular}', '\\end{table}', '']
    wtab('tab_utility.tex', '\n'.join(body))
