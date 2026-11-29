"""Placeholder do gráfico de join maior ⋈ maior, nas fontes dos três protótipos.

Só eixos, rótulos e legenda: nenhum número. Os dados reais virão de results/summary.csv
(_build/figuras.py do deck final). Uso: python figura_join.py
"""
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Patch

OTF = Path(os.path.expandvars('%APPDATA%')) / 'TinyTeX/texmf-dist/fonts/opentype'
FONTS = {'A': OTF / 'ibm/plex/IBMPlexSans-Regular.otf',
         'B': OTF / 'ibm/plex/IBMPlexSansCondensed-Regular.otf',
         'C': OTF / 'public/fira/FiraSans-Regular.otf'}
ALG = (('nested-loop', '#2a78d6'), ('sort-merge', '#eb6834'), ('hash join', '#1baf7a'))  # bench/plots.py
TEXT, MUTED, GRID = '#1b1b1f', '#6a717c', '#dcdfe4'
# 13 configurações da matriz (bench/matrix.py join_configs), lado r / lado s
CONFIGS = [('a', 'heap\nheap'),
           ('b', 'B+\nheap'), ('b', 'hash\nheap'), ('b', 'heap\nB+'), ('b', 'heap\nhash'),
           ('c', 'B+\nB+'), ('c', 'hash\nhash'), ('c', 'hash=\nhash='),
           ('d', 'B+\níndice'), ('d', 'hash\níndice'), ('d', 'índice\nB+'), ('d', 'índice\nhash'),
           ('e', 'índice\níndice')]

for variant, font in FONTS.items():
    fm.fontManager.addfont(str(font))
    plt.rcParams['font.family'] = fm.FontProperties(fname=str(font)).get_name()
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    x = range(len(CONFIGS))
    ax.set_xlim(-0.6, len(CONFIGS) - 0.4)
    ax.set_ylim(0, 1)
    ax.set_xticks(list(x), [lab for _, lab in CONFIGS], fontsize=8, color=TEXT)
    ax.set_yticks([])
    ax.set_ylabel('blocos transferidos\n(leituras + gravações)', color=MUTED, fontsize=9)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    for s in ('left', 'bottom'):
        ax.spines[s].set_color(GRID)
    ax.tick_params(length=0)
    # faixas das configurações a–e
    start = 0
    for letter in 'abcde':
        n = sum(1 for c, _ in CONFIGS if c == letter)
        ax.text(start + (n - 1) / 2, 1.04, letter, ha='center', va='bottom', fontsize=11,
                color=TEXT, transform=ax.get_xaxis_transform())
        if start:
            ax.axvline(start - 0.5, color=GRID, lw=0.8)
        start += n
    ax.text(len(CONFIGS) / 2 - 0.5, 0.5, 'aguardando a rodada do P6', ha='center', va='center',
            fontsize=12, color=MUTED)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in ALG], loc='upper center',
              bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(f'join_{variant}.pdf', transparent=True)
    plt.close(fig)
    print('ok', variant)
