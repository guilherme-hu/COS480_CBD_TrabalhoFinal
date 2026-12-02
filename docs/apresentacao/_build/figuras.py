"""Figuras e tabelas do deck (docs/apresentacao/figuras/). Nenhum número digitado à mão.

Dados que já existem:
  - aluno.curso e aluno.cr: gerados por bench.generator (escala 1, as mesmas seeds da base);
  - volumes e blocos: results/base_stats.csv (B = 4096);
  - política de buffer: results/policy/choice.csv; ocupação: results/occupancy.csv.
Resultados: results/summary.csv, lido com os helpers de bench/plots.py (join_series,
select_series, factor_series, blocks). Sem o summary.csv, cada gráfico sai como placeholder
(eixos, categorias e legenda, com "aguardando a rodada"). Depois da rodada do P6: rodar de
novo e recompilar.

Uso (da raiz do repositório): python docs/apresentacao/_build/figuras.py [--summary CSV]
"""
import argparse
import csv
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from bench.plots import join_series, select_series, factor_series, blocks, status_label  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / 'figuras'
FONT = Path(os.path.expandvars('%APPDATA%')) / 'TinyTeX/texmf-dist/fonts/opentype/ibm/plex/IBMPlexSans-Regular.otf'
TEXT, MUTED, GRID, ACCENT = '#14181F', '#6A717C', '#D9DDE3', '#1F5FBF'
# cor segue o algoritmo (bench/plots.py), nunca a posição
ALG = {'nl_join': ('nested-loop', '#2a78d6'), 'sort_merge_join': ('sort-merge', '#eb6834'),
       'hash_join': ('hash join', '#1baf7a')}
LEVEL_COLORS = ('#2a78d6', '#eb6834', '#1baf7a')          # níveis de um fator, na ordem
CONFIGS = [('a', 'a', 'heap\nheap'),
           ('b_r_btree', 'b', 'B+\nheap'), ('b_r_hash', 'b', 'hash\nheap'),
           ('b_s_btree', 'b', 'heap\nB+'), ('b_s_hash', 'b', 'heap\nhash'),
           ('c_btree', 'c', 'B+\nB+'), ('c_hash', 'c', 'hash\nhash'), ('c_hash_eq', 'c', 'hash=\nhash='),
           ('d_r_btree', 'd', 'B+\níndice'), ('d_r_hash', 'd', 'hash\níndice'),
           ('d_s_btree', 'd', 'índice\nB+'), ('d_s_hash', 'd', 'índice\nhash'),
           ('e', 'e', 'índice\níndice')]
J = r'$\bowtie$'                                           # ⋈ (a Plex não tem o glifo)
COMBOS = {'small_small': f'curso {J} disciplina', 'small_large': f'curso {J} aluno',
          'large_large': f'aluno {J} inscricao'}
EQ_PATHS = [('a_scan', 'heap\n(scan)'), ('b_btree', 'B+\nprimária'), ('b_hash', 'hash\nprimário'),
            ('c_secondary_unsorted', 'índice hash\nsobre heap')]
RANGE_PATHS = [('a_scan', 'heap\n(scan)'), ('b_btree', 'B+\nprimária'), ('b_hash', 'hash\nprimário'),
               ('c_secondary_unsorted', 'B+ sec.\nheap'), ('c_secondary_sorted', 'B+ sec. heap\nRIDs ord.'),
               ('c_secondary_on_btree_unsorted', 'B+ sec.\nsobre B+'),
               ('c_secondary_on_btree_sorted', 'B+ sec. B+\nRIDs ord.'),
               ('c_secondary_on_hash_unsorted', 'B+ sec.\nsobre hash'),
               ('c_secondary_on_hash_sorted', 'B+ sec. hash\nRIDs ord.')]
WAITING = 'aguardando a rodada da bancada'


def setup():
    fm.fontManager.addfont(str(FONT))
    plt.rcParams.update({'font.family': fm.FontProperties(fname=str(FONT)).get_name(),
                         'font.size': 10, 'axes.edgecolor': GRID, 'axes.labelcolor': MUTED,
                         'xtick.color': TEXT, 'ytick.color': MUTED, 'axes.spines.top': False,
                         'axes.spines.right': False, 'xtick.major.size': 0, 'ytick.major.size': 0})
    OUT.mkdir(parents=True, exist_ok=True)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f'{name}.pdf', transparent=True)
    plt.close(fig)
    print('figura', name)


def waiting(ax):
    ax.set_yticks([])
    ax.text(0.5, 0.5, WAITING, transform=ax.transAxes, ha='center', va='center', color=MUTED, fontsize=11)


def format_blocks(value):
    """Valor medido em notação brasileira, sem arredondar os dados do gráfico."""
    if value == int(value):
        return f'{value:,.0f}'.replace(',', '.')
    return f'{value:,.1f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def grouped(ax, labels, series, cells, ylabel, log=False, measured_labels=False):
    """Barras agrupadas. series = [(chave, rótulo, cor)]; cells[label][chave] = (medido, estimado)
    ou rótulo de status. Estimado = traço escuro sobre a barra. cells vazio = placeholder.
    log=True: eixo logarítmico, para valores de ordens de grandeza diferentes no mesmo gráfico."""
    n = len(series)
    width = 0.8 / n
    ax.set_xlim(-0.6, len(labels) - 0.4)
    ax.set_xticks(range(len(labels)), [lab for _, lab in labels], fontsize=8)
    ax.set_ylabel(ylabel + (' (escala log)' if log and cells else ''))
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    if log and cells:
        ax.set_yscale('log')
    if not cells:
        waiting(ax)
    for i, (key, _, color) in enumerate(series):
        for k, (label, _) in enumerate(labels):
            cell = cells.get(label, {}).get(key)
            x = k + (i - (n - 1) / 2) * width
            if isinstance(cell, str):
                ax.text(x, 0.02, cell, rotation=90, ha='center', va='bottom', fontsize=6, color=MUTED,
                        transform=ax.get_xaxis_transform())
            elif cell and cell[0] is not None:
                ax.bar(x, cell[0], width * 0.9, color=color, edgecolor='white', lw=0.5)
                if cell[1] is not None:
                    ax.plot([x - width * 0.45, x + width * 0.45], [cell[1]] * 2, color=TEXT, lw=1.2)
                if measured_labels:
                    # O número é sempre o medido. O traço continua indicando a estimativa.
                    ax.annotate(format_blocks(cell[0]), (x, cell[0]), xytext=(0, 4),
                                textcoords='offset points', ha='center', va='bottom',
                                rotation=90 if n > 1 else 0, fontsize=8, color=TEXT,
                                bbox={'facecolor': 'white', 'edgecolor': 'none', 'pad': 0.3})
    vals = [v for c in cells.values() for cell in c.values() if not isinstance(cell, str)
            for v in cell if v]
    if log and vals:
        ax.set_ylim(min(vals) / 2.5, max(vals) * 2.5)
    handles = [Patch(color=c, label=l) for _, l, c in series]
    if cells:
        handles.append(Line2D([], [], color=TEXT, lw=1.2, label='estimado'))
    ax.legend(handles=handles, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=len(handles),
              frameon=False, fontsize=8)


def config_bands(ax):
    start = 0
    for letter in 'abcde':
        n = sum(1 for _, c, _ in CONFIGS if c == letter)
        ax.text(start + (n - 1) / 2, 1.02, letter, ha='center', va='bottom', fontsize=11, color=TEXT,
                transform=ax.get_xaxis_transform())
        if start:
            ax.axvline(start - 0.5, color=GRID, lw=0.8)
        start += n


# ------------------------------------------------------------------ dados que já existem
def fig_base():
    """aluno.curso (Zipf) e aluno.cr (Normal), da base real (escala 1)."""
    from bench.generator import Dataset
    from bench.schema import SCHEMAS
    s = SCHEMAS['aluno']
    i_curso, i_cr = s.idx('curso'), s.idx('cr')
    cursos, crs = Counter(), []
    for r in Dataset().records('aluno'):
        cursos[r[i_curso]] += 1
        crs.append(r[i_cr])
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 2.5))
    ks = sorted(cursos)
    a.bar(ks, [cursos[k] for k in ks], color=ACCENT, width=0.8)
    a.set_xlabel('curso (código)')
    a.set_ylabel('alunos')
    a.set_title('aluno.curso: Zipf', loc='left', fontsize=10, color=TEXT)
    b.hist(crs, bins=50, color=ACCENT, edgecolor='white', lw=0.4)
    crs.sort()
    p50, p99 = crs[len(crs) // 2], crs[int(len(crs) * 0.99)]
    for q, lab in ((p50, '50%'), (p99, '1%')):
        b.axvline(q, color=TEXT, lw=1, ls='--')
        # rótulo acima da área do gráfico, para não cobrir as barras
        b.text(q, 1.02, lab, transform=b.get_xaxis_transform(), color=TEXT, fontsize=8,
               ha='center', va='bottom')
    b.set_xlabel('cr')
    b.set_ylabel('alunos')
    b.set_title('aluno.cr: Normal truncada em [0, 10]', loc='left', fontsize=10, color=TEXT, pad=16)
    a.set_title(a.get_title(loc='left'), loc='left', fontsize=10, color=TEXT, pad=16)
    for ax in (a, b):
        ax.yaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
    save(fig, 'base_distribuicoes')
    print(f'  curso: max {max(cursos.values())} min {min(cursos.values())}; cr p50={p50} p99={p99}')


def tab_base():
    """Linhas LaTeX da tabela de volumes (B = 4096) a partir de results/base_stats.csv."""
    rows = {r['table']: r for r in csv.DictReader((ROOT / 'results/base_stats.csv').open(encoding='utf-8'))
            if r['block_size'] == '4096'}
    lines = []
    for t in ('curso', 'disciplina', 'aluno', 'inscricao'):
        r = rows[t]
        n, b = int(r['n']), int(r['estimated_blocks'])
        lado = 'menor' if b <= 62 else 'maior'
        lines.append(f'\\texttt{{{t}}} & {n:,} & {b:,} & {float(r["estimated_bfr"]):.0f} & {lado} \\\\'
                     .replace(',', '.'))
    (OUT / 'tab_base.tex').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('tabela tab_base')


POLICY_CASES = [  # (chave, exp_id em choice.csv, rótulo)
    ('flood', 'join.large_large.a.nl_join', 'nested-loop em blocos\nDATA quase do tamanho do interno'),
    ('nl_join.block', 'join.large_large.a.nl_join', 'nested-loop em blocos'),
    ('nl_join.indexed', 'join.large_large.b_s_btree.nl_join', 'nested-loop indexado'),
    ('sort_merge_join', 'join.large_large.a.sort_merge_join', 'sort-merge'),
    ('hash_join', 'join.large_large.a.hash_join', 'hash join'),
    ('select.index', 'select.range_cr_0.5.c_secondary_unsorted', 'faixa 50% por índice secundário'),
    ('select.scan', 'select.range_cr_0.5.a_scan', 'faixa 50% por scan')]


def fig_politica():
    """LRU × MRU por operação: leituras com MRU / leituras com LRU (results/policy/choice.csv).
    < 1: o MRU lê menos. A política escolhida (menor contagem, D-P6-15) vai ao lado da barra."""
    rows = {(r['key'], r['exp_id']): r for r in
            csv.DictReader((ROOT / 'results/policy/choice.csv').open(encoding='utf-8'))}
    cases = [(lab, rows[(k, e)]) for k, e, lab in POLICY_CASES if (k, e) in rows]
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ys = range(len(cases))
    ratios = [int(r['MRU.reads']) / int(r['LRU.reads']) for _, r in cases]
    ax.barh(list(ys), ratios, color=ACCENT, height=0.6)
    ax.axvline(1, color=TEXT, lw=0.8)
    for y, (_, r), q in zip(ys, cases, ratios):
        escolha = r['chosen'] or 'MRU'          # flood não entra na escolha: é a demonstração do SKS
        ax.text(max(q, 1) + 0.02, y, f"{escolha}   ({int(r['LRU.reads']):,} / {int(r['MRU.reads']):,})"
                .replace(',', '.'), va='center', fontsize=7, color=TEXT)
    ax.set_yticks(list(ys), [lab for lab, _ in cases], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.6)
    ax.set_xlabel('leituras com MRU / leituras com LRU')
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.text(1.02, -0.9, 'escolhida   (LRU / MRU)', fontsize=7, color=MUTED)
    save(fig, 'politica')


# ------------------------------------------------------------------ resultados (summary.csv)
def fig_joins(rows):
    series = [(k, l, c) for k, (l, c) in ALG.items()]
    labels = [(key, lab) for key, _, lab in CONFIGS]
    for combo in COMBOS:
        cells = join_series(rows, combo) if rows else {}
        fig, ax = plt.subplots(figsize=(6.2, 3.1))
        grouped(ax, labels, series, cells, 'blocos transferidos', log=True)
        config_bands(ax)
        save(fig, f'join_{combo}')


def fig_vencedores(rows):
    """Para cada configuração e tamanho, o algoritmo com menos blocos medidos."""
    fig, ax = plt.subplots(figsize=(6.2, 2.3))
    ax.set_xlim(-0.5, len(CONFIGS) - 0.5)
    ax.set_ylim(-0.5, len(COMBOS) - 0.5)
    ax.set_xticks(range(len(CONFIGS)), [lab for _, _, lab in CONFIGS], fontsize=7)
    ax.set_yticks(range(len(COMBOS)), list(COMBOS.values()), fontsize=8)
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    for j, combo in enumerate(COMBOS):
        cells = join_series(rows, combo) if rows else {}
        for i, (key, _, _) in enumerate(CONFIGS):
            good = {a: v[0] for a, v in cells.get(key, {}).items() if not isinstance(v, str) and v[0] is not None}
            if good:
                # empate: a célula é dividida entre os algoritmos empatados, na ordem da legenda
                low = min(good.values())
                best = [a for a in ALG if good.get(a) == low]
                w = 0.94 / len(best)
                for k, alg in enumerate(best):
                    ax.add_patch(plt.Rectangle((i - 0.47 + k * w, j - 0.45), w, 0.9, color=ALG[alg][1]))
            else:
                ax.add_patch(plt.Rectangle((i - 0.47, j - 0.45), 0.94, 0.9, fill=False, ec=GRID))
    if not rows:
        waiting(ax)
        ax.set_yticks(range(len(COMBOS)), list(COMBOS.values()), fontsize=8)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in ALG.values()], loc='upper center',
              bbox_to_anchor=(0.5, -0.3), ncol=3, frameon=False, fontsize=8)
    save(fig, 'vencedores')


def fig_selecoes(rows):
    eq, rng = select_series(rows) if rows else ({}, {})
    fig, ax = plt.subplots(figsize=(4.2, 2.9))
    cells = {p: {'m': eq[p]} for p in eq}
    grouped(ax, EQ_PATHS, [('m', 'média de 20 DREs', ACCENT)], cells, 'blocos transferidos',
            log=True, measured_labels=True)
    save(fig, 'sel_igualdade')
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    cells = {p: v for p, v in rng.items()}
    grouped(ax, RANGE_PATHS, [('0.01', 'seletividade 1%', '#2a78d6'), ('0.5', 'seletividade 50%', '#eb6834')],
            cells, 'blocos transferidos', log=True, measured_labels=True)
    save(fig, 'sel_faixa')


def fig_lados(rows):
    """curso ⋈ aluno, config a: lado externo do nested-loop e construtor do hash join."""
    want = [('nl_join.outer_r', 'externo:\ncurso'), ('nl_join.outer_s', 'externo:\naluno'),
            ('hash_join.build_r', 'construtor:\ncurso'), ('hash_join.build_s', 'construtor:\naluno')]
    cells = {}
    for row in rows:
        for key, _ in want:
            if row['exp_id'] == f'join.small_large.a.{key}':
                cells[key] = {'m': status_label(row) or (blocks(row), blocks(row, 'est'))}
    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    grouped(ax, want, [('m', 'blocos medidos', ACCENT)], cells if rows else {}, 'blocos transferidos')
    save(fig, 'lados')


def fig_estimado(rows):
    pts = []
    for row in rows:
        if status_label(row) is None and blocks(row, 'est') is not None:
            pts.append((blocks(row, 'est'), blocks(row), row.get('kind', '')))
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    ax.set_xlabel('estimado (blocos)')
    ax.set_ylabel('medido (blocos)')
    if pts:
        ax.set_xscale('log')
        ax.set_yscale('log')
        lo = max(1, min(min(p[0], p[1]) for p in pts))
        hi = max(max(p[0], p[1]) for p in pts)
        xs = [lo, hi]
        ax.fill_between(xs, [x * 0.9 for x in xs], [x * 1.1 for x in xs], color=GRID, lw=0)
        ax.plot(xs, xs, color=TEXT, lw=0.8)
        for kind, color in (('join', '#2a78d6'), ('select', '#eb6834')):
            sel = [p for p in pts if p[2] == kind]
            ax.scatter([p[0] for p in sel], [p[1] for p in sel], s=14, color=color, label=kind,
                       edgecolor='white', lw=0.4)
        ax.legend(frameon=False, fontsize=8)
    else:
        ax.set_xticks([])
        waiting(ax)
    save(fig, 'estimado_medido')


FACTOR_ORIGIN = {'select.range_cr_0.01.a_scan': 'faixa 1%\nscan', 'select.range_cr_0.5.a_scan': 'faixa 50%\nscan',
                 'range_cr_0.01.a_scan': 'faixa 1%\nscan', 'range_cr_0.5.a_scan': 'faixa 50%\nscan',
                 'large_large.a.nl_join': 'maior ⋈ maior\nem blocos', 'large_large.b_s_btree.nl_join': 'maior ⋈ maior\nindexado',
                 'large_large.a.sort_merge_join': 'maior ⋈ maior\nsort-merge', 'large_large.a.hash_join': 'maior ⋈ maior\nhash join'}


def _origem(o):
    return FACTOR_ORIGIN.get(o, o).replace('⋈', J)


def fig_fatores(rows):
    specs = {'work': ('16', '64', '256')}          # o fator bloco saiu da matriz (B = 4 KB fixo)
    names = {'work': 'WORK = {}'}
    for factor, levels in specs.items():
        series_data = factor_series(rows, factor) if rows else {}
        origins = list(series_data) or [f'aluno {J} inscricao\nsort-merge', f'aluno {J} inscricao\nhash join']
        labels = [(o, _origem(o)) for o in origins]
        series = [(lv, names[factor].format(lv), LEVEL_COLORS[i]) for i, lv in enumerate(levels)]
        fig, ax = plt.subplots(figsize=(5.0, 2.9))
        grouped(ax, labels, series, series_data, 'blocos transferidos')
        save(fig, f'fator_{factor}')
    for factor, levels, name, ylabel in (('prefetch', ('0', '8'), 'prefetch = {}', 'seeks'),
                                         ('toss', ('off', 'on'), 'toss {}', 'blocos transferidos')):
        series_data = factor_series(rows, factor) if rows else {}
        origins = list(series_data) or ['faixa cr 1%', 'faixa cr 50%', f'join maior {J} maior']
        labels = [(o, _origem(o)) for o in origins]
        series = [(lv, name.format(lv), LEVEL_COLORS[i]) for i, lv in enumerate(levels)]
        fig, ax = plt.subplots(figsize=(3.7, 2.8))
        grouped(ax, labels, series, series_data, ylabel, log=True)
        save(fig, f'fator_{factor}')


OCC_LABELS = {('HEAP', 'data'): 'heap', ('HASH', 'data'): 'hash', ('BTREE', 'data'): 'B+',
              ('HEAP', 'index:cr'): 'índice B+ (cr)', ('HEAP', 'index:curso'): 'índice B+ (curso)'}
OCC_INDEX_DRE = {'aluno': 'índice hash (dre)', 'inscricao': 'índice B+ (dre)'}   # aluno.dre é UNIQUE


def fig_ocupacao():
    """Blocos por estrutura (results/occupancy.csv): à esquerda depois da carga, por organização;
    à direita a manutenção (+10% inserções, -10% remoções) no heap e no hash."""
    rows = list(csv.DictReader((ROOT / 'results/occupancy.csv').open(encoding='utf-8')))
    carga = [r for r in rows if r['phase'] in ('before', 'bulk_only') and not r['variant'].endswith(('_curso', '_cr'))
             and r['structure'] != 'index:curso']
    fig, (a, b) = plt.subplots(1, 2, figsize=(8.4, 3.8), gridspec_kw={'width_ratios': (3.5, 2)})
    seen, bars = set(), []
    for r in carga:
        key = (r['table'], r['org'], r['structure'])
        if key in seen:
            continue
        seen.add(key)
        total, ovf = int(r['blocks']), int(r['overflow_blocks'] or 0)
        folhas = int(r['leaf_blocks'] or 0) or int(r['buckets'] or 0) or (total - ovf)
        if r['org'] == 'HEAP' and r['structure'] == 'data':
            folhas = total
        nome = (OCC_INDEX_DRE[r['table']] if r['structure'] == 'index:dre'
                else OCC_LABELS.get((r['org'], r['structure']), r['structure']))
        bars.append((f"{r['table']}: {nome}",
                     folhas, ovf, max(total - folhas - ovf, 0)))
    xs = range(len(bars))
    base = [0] * len(bars)
    for i, (nome, cor) in enumerate((('dados / folhas / buckets', '#2a78d6'),
                                     ('overflow / páginas de RIDs', '#eb6834'),
                                     ('nós internos e cabeçalho', '#1baf7a'))):
        vals = [bar[1 + i] for bar in bars]
        a.barh(list(xs), vals, 0.7, left=base, color=cor, label=nome, edgecolor='white', lw=0.4)
        base = [x + v for x, v in zip(base, vals)]
    # Uma coluna por componente evita esconder os valores de segmentos muito pequenos.
    # As cores e a ordem seguem as três partes da barra e a legenda.
    value_colors = ('#205fa9', '#b64b20', '#087b54')
    for y, bar in enumerate(bars):
        for i, (value, color) in enumerate(zip(bar[1:], value_colors)):
            a.text(1.02 + i * 0.115, y, format_blocks(value),
                   transform=a.get_yaxis_transform(), ha='left', va='center',
                   fontsize=7, color=color, clip_on=False)
    for i, (name, color) in enumerate(zip(('dados', 'aux.', 'meta'), value_colors)):
        a.text(1.02 + i * 0.115, 1.02, name, transform=a.transAxes,
               ha='left', va='bottom', fontsize=7, color=color)
    a.set_yticks(list(xs), [bar[0] for bar in bars], fontsize=7)
    a.invert_yaxis()
    a.set_xlabel('blocos')
    a.set_title('depois da carga', loc='left', fontsize=9, color=TEXT)
    a.legend(loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=1, frameon=False, fontsize=7)
    mnt = [r for r in rows if r['variant'].endswith('_mnt') and r['structure'] == 'data']
    nomes = sorted({(r['table'], r['org']) for r in mnt})
    for i, (fase, cor) in enumerate((('before', '#9cc2ee'), ('after', '#2a78d6'))):
        vals = [next(int(r['blocks']) for r in mnt if (r['table'], r['org']) == n and r['phase'] == fase)
                for n in nomes]
        positions = [k + (i - 0.5) * 0.38 for k in range(len(nomes))]
        b.bar(positions, vals, 0.36, color=cor, label='antes' if fase == 'before' else 'depois')
        for x, value in zip(positions, vals):
            b.annotate(format_blocks(value), (x, value), xytext=(0, 4),
                       textcoords='offset points', ha='center', va='bottom',
                       rotation=90, fontsize=8, color=TEXT)
    b.set_xticks(range(len(nomes)), [f'{t}\n{o.lower()}' for t, o in nomes], fontsize=7)
    b.set_title('manutenção: +10% e -10%', loc='left', fontsize=9, color=TEXT)
    b.legend(frameon=False, fontsize=7, loc='upper left')
    a.xaxis.grid(True, color=GRID, lw=0.6)
    b.yaxis.grid(True, color=GRID, lw=0.6)
    for ax in (a, b):
        ax.set_axisbelow(True)
    b.set_ylim(0, max(int(r['blocks']) for r in mnt) * 1.25)
    fig.tight_layout()
    fig.subplots_adjust(wspace=0.8)
    fig.savefig(OUT / 'ocupacao.pdf', transparent=True, bbox_inches='tight')
    plt.close(fig)
    print('figura ocupacao')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--summary', default=str(ROOT / 'results/summary.csv'))
    parser.add_argument('--so-resultados', action='store_true', help='não regera as figuras da base')
    parser.add_argument('--saida', help='pasta das figuras (padrão: docs/apresentacao/figuras)')
    args = parser.parse_args()
    global OUT
    if args.saida:
        OUT = Path(args.saida)
    setup()
    rows = []
    if Path(args.summary).exists():
        rows = list(csv.DictReader(open(args.summary, encoding='utf-8', newline='')))
        print(f'summary: {len(rows)} linhas')
    else:
        print('sem summary.csv: resultados saem como placeholder')
    if not args.so_resultados:
        fig_base()
        tab_base()
        fig_politica()
    fig_joins(rows)
    fig_vencedores(rows)
    fig_selecoes(rows)
    fig_lados(rows)
    fig_estimado(rows)
    fig_fatores(rows)
    fig_ocupacao()


if __name__ == '__main__':
    main()
