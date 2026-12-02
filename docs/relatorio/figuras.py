"""Figuras de dados do relatório técnico (docs/relatorio/figuras/*.pdf). Nenhum número digitado à mão.

Fontes: results/summary.csv (lido com os helpers de bench/plots.py), results/compare_cost.csv,
results/policy/choice.csv, results/occupancy.csv e a base gerada por bench.generator (escala 1).
Os esquemas conceituais (camadas, página, hash, B+, algoritmos) são TikZ, em diagramas.tex.

Uso (da raiz do repositório): python docs/relatorio/figuras.py
Depois: python -m bench.report --pdf
"""
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from bench.plots import blocks, join_series, select_series, status_label  # noqa: E402

OUT = Path(__file__).resolve().parent / 'figuras'
RESULTS = ROOT / 'results'
FONT = Path(os.path.expandvars('%APPDATA%')) / 'TinyTeX/texmf-dist/fonts/opentype/ibm/plex/IBMPlexSans-Regular.otf'
TEXT, MUTED, GRID, ACCENT = '#14181F', '#6A717C', '#D9DDE3', '#1F5FBF'
ALG = {'nl_join': ('nested-loop', '#2a78d6'), 'sort_merge_join': ('sort-merge', '#eb6834'),
       'hash_join': ('hash join', '#1baf7a')}
# (rótulo da matriz, letra da configuração, organização de r / de s); r = mestre, s = detalhe
CONFIGS = [('a', 'a', 'heap\nheap'),
           ('b_r_btree', 'b', 'B+\nheap'), ('b_r_hash', 'b', 'hash\nheap'),
           ('b_s_btree', 'b', 'heap\nB+'), ('b_s_hash', 'b', 'heap\nhash'),
           ('c_btree', 'c', 'B+\nB+'), ('c_hash', 'c', 'hash\nhash'), ('c_hash_eq', 'c', 'hash=\nhash='),
           ('d_r_btree', 'd', 'B+\nsec.'), ('d_r_hash', 'd', 'hash\nsec.'),
           ('d_s_btree', 'd', 'sec.\nB+'), ('d_s_hash', 'd', 'sec.\nhash'),
           ('e', 'e', 'sec.\nsec.')]
J = r'$\bowtie$'
COMBOS = {'small_small': f'curso {J} disciplina', 'small_large': f'curso {J} aluno',
          'large_large': f'aluno {J} inscricao'}
EQ_PATHS = [('a_scan', 'heap\n(varredura)'), ('b_btree', 'B+\nprimária'), ('b_hash', 'hash\nprimário'),
            ('c_secondary_unsorted', 'hash sec.\nsobre heap')]
RANGE_PATHS = [('a_scan', 'heap\n(varredura)'), ('b_btree', 'B+\nprimária'), ('b_hash', 'hash\nprimário'),
               ('c_secondary_unsorted', 'B+ sec.\nheap'), ('c_secondary_sorted', 'B+ sec.\nheap, ord.'),
               ('c_secondary_on_btree_unsorted', 'B+ sec.\nB+(dre)'),
               ('c_secondary_on_btree_sorted', 'B+ sec.\nB+(dre), ord.'),
               ('c_secondary_on_hash_unsorted', 'B+ sec.\nhash(dre)'),
               ('c_secondary_on_hash_sorted', 'B+ sec.\nhash(dre), ord.')]


def setup():
    if FONT.exists():          # mesma fonte da apresentação; sem ela, a padrão do matplotlib
        fm.fontManager.addfont(str(FONT))
        plt.rcParams['font.family'] = fm.FontProperties(fname=str(FONT)).get_name()
    plt.rcParams.update({'font.size': 9, 'axes.edgecolor': GRID, 'axes.labelcolor': MUTED,
                         'xtick.color': TEXT, 'ytick.color': MUTED, 'axes.spines.top': False,
                         'axes.spines.right': False, 'xtick.major.size': 0, 'ytick.major.size': 0})
    OUT.mkdir(parents=True, exist_ok=True)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f'{name}.pdf')
    plt.close(fig)
    print('figura', name)


def _csv(path):
    with Path(path).open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def _grid(ax, axis='y'):
    getattr(ax, f'{axis}axis').grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def grouped(ax, labels, series, cells, ylabel, log=False):
    """Barras agrupadas; series = [(chave, rótulo, cor)]; cells[rótulo][chave] = (medido, estimado)
    ou rótulo de status. Estimado = traço escuro sobre a barra."""
    n = len(series)
    width = 0.8 / n
    ax.set_xlim(-0.6, len(labels) - 0.4)
    ax.set_xticks(range(len(labels)), [lab for _, lab in labels], fontsize=7.5)
    ax.set_ylabel(ylabel + (' (escala log)' if log else ''))
    _grid(ax)
    if log:
        ax.set_yscale('log')
    for i, (key, _, color) in enumerate(series):
        for k, (label, _) in enumerate(labels):
            cell = cells.get(label, {}).get(key)
            x = k + (i - (n - 1) / 2) * width
            if isinstance(cell, str):
                ax.text(x, 0.03, cell, rotation=90, ha='center', va='bottom', fontsize=7, color=MUTED,
                        transform=ax.get_xaxis_transform())
            elif cell and cell[0] is not None:
                ax.bar(x, cell[0], width * 0.9, color=color, edgecolor='white', lw=0.5)
                if cell[1] is not None:
                    ax.plot([x - width * 0.45, x + width * 0.45], [cell[1]] * 2, color=TEXT, lw=1.3)
    vals = [v for c in cells.values() for cell in c.values() if not isinstance(cell, str) for v in cell if v]
    if log and vals:
        ax.set_ylim(min(vals) / 2.5, max(vals) * 2.5)
    handles = [Patch(color=c, label=l) for _, l, c in series]
    handles.append(Line2D([], [], color=TEXT, lw=1.3, label='estimado pela fórmula'))
    ax.legend(handles=handles, loc='upper center', bbox_to_anchor=(0.5, -0.22), ncol=len(handles),
              frameon=False, fontsize=8)


def config_bands(ax):
    start = 0
    for letter in 'abcde':
        n = sum(1 for _, c, _ in CONFIGS if c == letter)
        ax.text(start + (n - 1) / 2, 1.01, letter, ha='center', va='bottom', fontsize=11, color=TEXT,
                transform=ax.get_xaxis_transform())
        if start:
            ax.axvline(start - 0.5, color=GRID, lw=0.8)
        start += n


# ------------------------------------------------------------------ base
def fig_base():
    """aluno.curso (Zipf) e aluno.cr (Normal truncada), da base real em escala 1."""
    from bench.generator import Dataset
    from bench.schema import SCHEMAS
    s = SCHEMAS['aluno']
    i_curso, i_cr = s.idx('curso'), s.idx('cr')
    cursos, crs = Counter(), []
    for r in Dataset().records('aluno'):
        cursos[r[i_curso]] += 1
        crs.append(r[i_cr])
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.5))
    ks = sorted(cursos)
    a.bar(ks, [cursos[k] for k in ks], color=ACCENT, width=0.8)
    a.set_xlabel('curso (código)')
    a.set_ylabel('alunos')
    a.set_title('aluno.curso: Zipf (s = 0,7)', loc='left', fontsize=9, color=TEXT, pad=14)
    b.hist(crs, bins=50, color=ACCENT, edgecolor='white', lw=0.4)
    crs.sort()
    for q, lab in ((crs[len(crs) // 2], 'faixa 50%: cr ≤ 6,45'), (crs[int(len(crs) * 0.99)], 'faixa 1%: cr ≥ 9,76')):
        b.axvline(q, color=TEXT, lw=1, ls='--')
        b.text(q, 1.02, lab, transform=b.get_xaxis_transform(), color=TEXT, fontsize=7, ha='center', va='bottom')
    b.set_xlabel('cr')
    b.set_title('aluno.cr: Normal(6,5; 1,8) em [0, 10]', loc='left', fontsize=9, color=TEXT, pad=14)
    for ax in (a, b):
        _grid(ax)
    save(fig, 'base_distribuicoes')


# ------------------------------------------------------------------ junções
def fig_joins(rows):
    series = [(k, l, c) for k, (l, c) in ALG.items()]
    labels = [(key, lab) for key, _, lab in CONFIGS]
    for combo in COMBOS:
        fig, ax = plt.subplots(figsize=(7.0, 3.0))
        grouped(ax, labels, series, join_series(rows, combo), 'blocos transferidos', log=True)
        config_bands(ax)
        save(fig, f'join_{combo}')


def fig_vencedores(rows):
    """Para cada configuração e tamanho, o algoritmo com menos blocos (empate: célula dividida)."""
    fig, ax = plt.subplots(figsize=(7.0, 2.4))
    ax.set_xlim(-0.5, len(CONFIGS) - 0.5)
    ax.set_ylim(-0.5, len(COMBOS) - 0.5)
    ax.set_xticks(range(len(CONFIGS)), [lab for _, _, lab in CONFIGS], fontsize=7)
    ax.set_yticks(range(len(COMBOS)), list(COMBOS.values()), fontsize=8)
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    for j, combo in enumerate(COMBOS):
        cells = join_series(rows, combo)
        for i, (key, _, _) in enumerate(CONFIGS):
            good = {a: v[0] for a, v in cells.get(key, {}).items() if not isinstance(v, str)}
            low = min(good.values())
            best = [a for a in ALG if good.get(a) == low]
            w = 0.94 / len(best)
            for k, alg in enumerate(best):
                ax.add_patch(plt.Rectangle((i - 0.47 + k * w, j - 0.45), w, 0.9, color=ALG[alg][1]))
            ax.text(i, j, f'{low:,.0f}'.replace(',', '.'), ha='center', va='center', fontsize=6.5, color='white')
    config_bands(ax)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in ALG.values()], loc='upper center',
              bbox_to_anchor=(0.5, -0.32), ncol=3, frameon=False, fontsize=8)
    save(fig, 'vencedores')


def fig_lados(rows):
    """curso ⋈ aluno, configuração a: externo do nested-loop e construtor do hash join forçados."""
    want = [('nl_join.outer_r', 'externo:\ncurso'), ('nl_join.outer_s', 'externo:\naluno'),
            ('hash_join.build_r', 'construtor:\ncurso'), ('hash_join.build_s', 'construtor:\naluno')]
    by_id = {r['exp_id']: r for r in rows}
    cells = {}
    for key, _ in want:
        row = by_id[f'join.small_large.a.{key}']
        cells[key] = {'m': status_label(row) or (blocks(row), blocks(row, 'est'))}
    fig, ax = plt.subplots(figsize=(4.4, 2.7))
    grouped(ax, want, [('m', 'medido', ACCENT)], cells, 'blocos transferidos')
    for k, (key, _) in enumerate(want):
        m = cells[key]['m'][0]
        ax.text(k, m, f'{m:,.0f}'.replace(',', '.'), ha='center', va='bottom', fontsize=7, color=TEXT)
    save(fig, 'lados')


def fig_maior_heap(rows):
    """aluno ⋈ inscricao sobre dois heaps: leituras e gravações de cada algoritmo, e o efeito de WORK."""
    by_id = {r['exp_id']: r for r in rows}
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.8), gridspec_kw={'width_ratios': (1, 1.3)})
    algs = list(ALG)
    reads = [float(by_id[f'join.large_large.a.{x}']['io.reads']) for x in algs]
    writes = [float(by_id[f'join.large_large.a.{x}']['io.writes']) for x in algs]
    a.bar(range(3), reads, 0.6, color=[ALG[x][1] for x in algs], label='leituras')
    a.bar(range(3), writes, 0.6, bottom=reads, color=[ALG[x][1] for x in algs], alpha=0.45, hatch='///',
          edgecolor='white', label='gravações')
    for k, x in enumerate(algs):
        est = blocks(by_id[f'join.large_large.a.{x}'], 'est')
        a.plot([k - 0.3, k + 0.3], [est] * 2, color=TEXT, lw=1.3)
        a.text(k, reads[k] + writes[k], f'{reads[k] + writes[k]:,.0f}'.replace(',', '.'), ha='center',
               va='bottom', fontsize=7)
    a.set_yscale('log')
    a.set_ylim(3000, 300000)
    a.set_xticks(range(3), [ALG[x][0] for x in algs])
    a.set_ylabel('blocos (escala log)')
    a.set_title('M = 64 páginas', loc='left', fontsize=9, color=TEXT)
    a.legend(handles=[Patch(color=MUTED, label='leituras'),
                      Patch(facecolor=MUTED, alpha=0.45, hatch='///', edgecolor='white', label='gravações'),
                      Line2D([], [], color=TEXT, lw=1.3, label='estimado')],
             frameon=False, fontsize=7, loc='upper right')
    _grid(a)
    levels = ('16', '64', '256')
    for x, info_key in (('sort_merge_join', 'passes'), ('hash_join', 'partitions')):
        rs = [by_id[f'factor.work_{lv}.join.large_large.a.{x}'] for lv in levels]
        ys = [blocks(r) for r in rs]
        b.plot([int(lv) for lv in levels], ys, 'o-', color=ALG[x][1], label=ALG[x][0])
        b.plot([int(lv) for lv in levels], [blocks(r, 'est') for r in rs], ls=':', color=ALG[x][1], lw=1)
        up = x == 'sort_merge_join'          # rótulo do sort-merge acima, do hash join abaixo
        for lv, y, r in zip(levels, ys, rs):
            n = json.loads(r['info_json'])[info_key]
            b.annotate(f"{y:,.0f}\n{n} {'passadas' if info_key == 'passes' else 'partições'}".replace(',', '.'),
                       (int(lv), y), textcoords='offset points', xytext=(0, 6 if up else -8), ha='center',
                       va='bottom' if up else 'top', fontsize=6.5, color=ALG[x][1])
    b.set_xscale('log', base=2)
    b.set_xticks([16, 64, 256], ['16', '64 (base)', '256'])
    b.set_xlim(11, 370)
    b.set_ylim(8000, 52000)
    b.set_xlabel('páginas de WORK (M)')
    b.set_ylabel('blocos transferidos')
    b.set_title('variando WORK (pontilhado = estimado)', loc='left', fontsize=9, color=TEXT)
    b.legend(frameon=False, fontsize=7, loc='upper right')
    _grid(b)
    save(fig, 'maior_heap')


# ------------------------------------------------------------------ seleções
def fig_selecoes(rows):
    eq, rng = select_series(rows)
    fig, ax = plt.subplots(figsize=(3.6, 2.7))
    grouped(ax, EQ_PATHS, [('m', 'média de 20 DREs', ACCENT)], {p: {'m': eq[p]} for p in eq},
            'blocos transferidos', log=True)
    for k, (p, _) in enumerate(EQ_PATHS):
        m = eq[p][0]
        ax.text(k, m * 1.15, f'{m:.1f}'.replace('.', ',').replace(',0', ''), ha='center', va='bottom', fontsize=7)
    save(fig, 'sel_igualdade')
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    grouped(ax, RANGE_PATHS, [('0.01', 'faixa de 1% (509 linhas)', '#2a78d6'),
                              ('0.5', 'faixa de 50% (25.058 linhas)', '#eb6834')],
            dict(rng.items()), 'blocos transferidos', log=True)
    ax.axhline(1664, color=MUTED, lw=0.8, ls='--')
    ax.text(2, 1664 * 1.12, 'varredura = 1.664', ha='center', fontsize=7, color=MUTED)
    save(fig, 'sel_faixa')


# ------------------------------------------------------------------ estimado × medido
REASONS = [  # (início do rótulo em compare_cost.csv, rótulo curto, cor)
    ('reaproveitamento do buffer', 'reuso no buffer', '#2a78d6'),
    ('teto do INL', 'teto do INL em hash', '#9b59b6'),
    ('posição do registro', 'posição do registro (varredura)', '#eb6834'),
    ('distribuição não uniforme', 'CR não uniforme', '#c2362b'),
    ('ponteiros ordenados', 'RIDs ordenados', '#e0a400'),
    ('páginas temporárias', 'temporários no buffer', '#1baf7a'),
    ('skew de chaves', 'skew (GRACE)', '#14181f')]


def fig_estimado():
    rows = _csv(RESULTS / 'compare_cost.csv')
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    pts = [(float(r['est.reads']) + float(r['est.writes'] or 0), float(r['io.reads']) + float(r['io.writes'] or 0), r)
           for r in rows]
    lo, hi = 0.7, max(max(e, m) for e, m, _ in pts) * 1.5
    xs = [lo, hi]
    ax.fill_between(xs, [x * 0.9 for x in xs], [x * 1.1 for x in xs], color=GRID, lw=0)
    ax.plot(xs, xs, color=TEXT, lw=0.7)
    ok = [(e, m) for e, m, r in pts if r['within_tolerance'] == 'True']
    ax.scatter([e for e, _ in ok], [m for _, m in ok], s=10, color='#b8bec7', label=f'dentro de 10% ({len(ok)})')
    for prefix, label, color in REASONS:
        sel = [(e, m) for e, m, r in pts if r['within_tolerance'] != 'True' and r['reason'].startswith(prefix)]
        if sel:
            ax.scatter([e for e, _ in sel], [m for _, m in sel], s=16, color=color, edgecolor='white', lw=0.3,
                       label=f'{label} ({len(sel)})')
    notes = {'join.large_large.c_btree.nl_join': ('INL, aluno e inscricao em B+', (8, -12)),
             'join.large_large.c_hash_eq.nl_join': ('INL, hash= nos dois lados', (8, 4)),
             'join.small_large.b_r_btree.nl_join': ('INL, curso em B+', (-8, -12)),
             'select.range_cr_0.5.c_secondary_sorted': ('faixa 50%, RIDs ordenados', (-8, 6))}
    for e, m, r in pts:
        if r['exp_id'] in notes:
            text, off = notes[r['exp_id']]
            ax.annotate(text, (e, m), textcoords='offset points', xytext=off, ha='left' if off[0] > 0 else 'right',
                        fontsize=6.5, color=TEXT, arrowprops=dict(arrowstyle='-', color=MUTED, lw=0.5))
    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel('estimado pela fórmula (blocos)')
    ax.set_ylabel('medido (blocos)')
    ax.legend(frameon=False, fontsize=6.8, loc='upper left', ncol=2)
    _grid(ax)
    _grid(ax, 'x')
    save(fig, 'estimado_medido')


# ------------------------------------------------------------------ buffer pool
POLICY_CASES = [  # (chave, exp_id em choice.csv, rótulo)
    ('flood', 'join.large_large.a.nl_join', 'nested-loop em blocos,\nDATA = 3.445 (demonstração)'),
    ('nl_join.block', 'join.large_large.a.nl_join', 'nested-loop em blocos'),
    ('nl_join.indexed', 'join.large_large.b_s_btree.nl_join', 'nested-loop indexado'),
    ('sort_merge_join', 'join.large_large.a.sort_merge_join', 'sort-merge'),
    ('hash_join', 'join.large_large.a.hash_join', 'hash join (GRACE)'),
    ('select.index', 'select.range_cr_0.5.c_secondary_unsorted', 'faixa 50%, B+ sec.'),
    ('select.index', 'select.range_cr_0.5.c_secondary_sorted', 'faixa 50%, B+ sec., ord.'),
    ('select.scan', 'select.range_cr_0.5.a_scan', 'faixa 50%, varredura')]


def fig_politica():
    """Leituras com MRU / leituras com LRU por operação (< 1: MRU lê menos)."""
    rows = {(r['key'], r['exp_id']): r for r in _csv(RESULTS / 'policy/choice.csv')}
    cases = [(lab, rows[(k, e)]) for k, e, lab in POLICY_CASES if (k, e) in rows]
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    ys = range(len(cases))
    ratios = [int(r['MRU.reads']) / int(r['LRU.reads']) for _, r in cases]
    ax.barh(list(ys), ratios, color=[ACCENT if q < 1 else '#eb6834' if q > 1 else MUTED for q in ratios], height=0.6)
    ax.axvline(1, color=TEXT, lw=0.8)
    for y, (_, r), q in zip(ys, cases, ratios):
        ax.text(max(q, 1) + 0.02, y, f"LRU {int(r['LRU.reads']):,} · MRU {int(r['MRU.reads']):,}"
                .replace(',', '.'), va='center', fontsize=7, color=TEXT)
    ax.set_yticks(list(ys), [lab for lab, _ in cases], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.75)
    ax.set_xlabel('leituras com MRU ÷ leituras com LRU   (< 1: MRU lê menos)')
    _grid(ax, 'x')
    save(fig, 'politica')


def fig_ocupacao():
    """Blocos por estrutura depois da carga e o efeito da manutenção (+10%/−10%)."""
    rows = _csv(RESULTS / 'occupancy.csv')
    bars = [  # (rótulo, variante, estrutura)
        ('aluno: heap', 'aluno__heap_mnt', 'data'), ('aluno: B+ (dre)', 'aluno__bt_dre', 'data'),
        ('aluno: hash (dre)', 'aluno__hs_dre_mnt', 'data'), ('aluno: índice hash (dre)', 'aluno__heap_mnt', 'index:dre'),
        ('aluno: índice B+ (cr)', 'aluno__heap', 'index:cr'),
        ('inscricao: heap', 'inscricao__heap_mnt', 'data'), ('inscricao: B+ (dre)', 'inscricao__bt_dre', 'data'),
        ('inscricao: hash (dre)', 'inscricao__hs_dre_mnt', 'data'), ('inscricao: índice B+ (dre)', 'inscricao__heap', 'index:dre')]
    first = {}
    for r in rows:
        if r['phase'] in ('before', 'bulk_only'):
            first.setdefault((r['variant'], r['structure']), r)
    parts = []
    for label, variant, structure in bars:
        r = first[(variant, structure)]
        total, ovf = int(r['blocks']), int(r['overflow_blocks'] or 0)
        main = int(r['leaf_blocks'] or 0) or int(r['buckets'] or 0) or total - int(r['meta_blocks'] or 0)
        parts.append((label, main, ovf, total - main - ovf))
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw={'width_ratios': (3, 2)})
    xs = list(range(len(parts)))
    base = [0] * len(parts)
    for i, (name, color) in enumerate((('dados, folhas ou buckets', '#2a78d6'),
                                       ('overflow ou páginas de RIDs', '#eb6834'),
                                       ('nós internos e metadados', '#1baf7a'))):
        vals = [p[1 + i] for p in parts]
        a.barh(xs, vals, 0.7, left=base, color=color, label=name, edgecolor='white', lw=0.4)
        base = [x + v for x, v in zip(base, vals)]
    for x, total in zip(xs, base):
        a.text(total + 40, x, f'{total:,}'.replace(',', '.'), va='center', fontsize=6.5)
    a.set_yticks(xs, [p[0] for p in parts], fontsize=7)
    a.invert_yaxis()
    a.set_xlim(0, 5200)
    a.set_xlabel('blocos')
    a.set_title('depois da carga em massa', loc='left', fontsize=9, color=TEXT)
    a.legend(loc='upper center', bbox_to_anchor=(0.35, -0.2), ncol=2, frameon=False, fontsize=6.5)
    _grid(a, 'x')
    mnt = [r for r in rows if r['variant'].endswith('_mnt') and r['structure'] == 'data']
    names = [('aluno', 'HEAP'), ('aluno', 'HASH'), ('inscricao', 'HEAP'), ('inscricao', 'HASH')]
    for i, (phase, color) in enumerate((('before', '#9cc2ee'), ('after', '#2a78d6'))):
        got = [next(r for r in mnt if (r['table'], r['org']) == n and r['phase'] == phase) for n in names]
        b.bar([k + (i - 0.5) * 0.38 for k in range(len(names))], [int(r['overflow_blocks']) for r in got], 0.36,
              color=color, label='antes' if phase == 'before' else 'depois')
        for k, r in enumerate(got):
            extra = f"{r['blocks']} bl." if r['org'] == 'HEAP' else f"{r['overflow_blocks']} ovf"
            b.text(k + (i - 0.5) * 0.38, int(r['overflow_blocks']) + 2, extra, ha='center', fontsize=5.5, rotation=90,
                   va='bottom')
    b.set_xticks(range(len(names)), [f'{t}\n{o.lower()}' for t, o in names], fontsize=7)
    b.set_ylim(0, 140)
    b.set_ylabel('blocos de overflow')
    b.set_title('manutenção +10% / −10%', loc='left', fontsize=9, color=TEXT)
    b.legend(frameon=False, fontsize=7, loc='upper left')
    _grid(b)
    save(fig, 'ocupacao')


def main():
    setup()
    rows = _csv(RESULTS / 'summary.csv')
    fig_base()
    fig_joins(rows)
    fig_vencedores(rows)
    fig_lados(rows)
    fig_maior_heap(rows)
    fig_selecoes(rows)
    fig_estimado()
    fig_politica()
    fig_ocupacao()


if __name__ == '__main__':
    main()
