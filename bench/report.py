"""Relatório técnico: partes geradas e montagem do PDF (P6 §9). Camada 1, dono: P6.

O texto fica em `docs/relatorio/*.md`, escrito à mão. Tudo o que é número ou
lista que já existe em outro lugar é gerado aqui, para nunca ser redigitado:
- capa: nomes e DREs da tabela "Integrantes" do README (enunciado §7.3);
- decisões: índice dos cartões de `docs/decisoes/` com status e o item do
  capítulo 2 que justifica cada um (enunciado §7.2.2.a, issue #25);
- base: volumes, tamanho de registro, V(A), blocos e bfr estimados por tamanho
  de bloco e a conferência dos tamanhos dos joins, lidos de `base_stats.csv`;
- metodologia: composição da matriz contada a partir de `bench.matrix`;
- resultados (#26): tabelas de junções, seleções, fatores, política, ocupação e
  estimado × medido, lidas de `results/summary.csv`, `results/policy/choice.csv`,
  `results/occupancy.csv` e de `bench.compare_cost`.

Uso: `python -m bench.report [--stats results/base_stats.csv] [--pdf] [--capa]`.
Grava `docs/relatorio/gerado/*.md`; com `--pdf`, monta `relatorio.pdf` na raiz do repositório
com pandoc (motor tectonic ou xelatex). Não lê nem mede nada do SGBD.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import shutil
import subprocess

from bench.build import size_checks_for_block
from bench.matrix import areas_for_block, factor_experiments, join_experiments, select_experiments
from bench.workload import CR_RANGES, EQ_SAMPLES
from cbd.contracts import PageType

REPORT_DIR = Path('docs/relatorio')
DECISIONS_DIR = Path('docs/decisoes')
DESIGN_CHAPTER = '02_opcoes_de_projeto.md'
# Ordem dos capítulos no PDF; `gerado/` é escrito por este módulo. Figuras de dados:
# `python docs/relatorio/figuras.py`; esquemas: macros TikZ de `diagramas.tex`.
CHAPTERS = ('gerado/capa.md', '01_introducao.md', DESIGN_CHAPTER, '03_base.md',
            'gerado/base.md', '04_metodologia.md', '05_resultados.md', '06_conclusao.md')
# gerado/matriz.md, resultados.md e decisoes.md ficam fora do PDF (tabelas completas, no repositório).
RESULTS = dict(summary=Path('results/summary.csv'), policy=Path('results/policy/choice.csv'),
               occupancy=Path('results/occupancy.csv'))
# Cabeçalho de cartão (AGENTS.md §3.3): "### D-P3-04 — título" e, logo abaixo, "- **Status:** ...".
_CARD = re.compile(r'^### (D-P\d-\d\d) — (.+)\r?\n(?:\s*\n)*- \*\*Status:\*\* (.+)$', re.M)
# Qualquer título que pareça um cartão, para nenhum fora do formato sumir em silêncio.
_CARD_LIKE = re.compile(r'^#+\s+\**D-P\d', re.M | re.I)
_STATUS = ('decidida', 'provisória', 'revista')
_CARD_FORMAT = '"### D-Px-NN — título" seguido de "- **Status:** decidida|provisória|revista ..."'


def members(readme):
    """(nome, DRE, parte) da tabela "Integrantes" do README, ordenados pela parte."""
    rows = re.findall(r'^\|\s*\*\*(.+?)\*\*\s*\|\s*`(\d+)`\s*\|\s*\*?(P\d)\*?\s*\|', Path(readme).read_text(), re.M)
    if not rows:
        raise ValueError(f'{readme}: tabela de integrantes não encontrada')
    return sorted(rows, key=lambda r: r[2])


def cover(readme):
    """Folha de rosto (enunciado §7.3). Os integrantes vão no `author` do pandoc para
    sair na página de título, ANTES do sumário (com `--toc` o corpo vem depois dele)."""
    lines = ['---',
             'title: "Avaliação 2 — Indexação e Processamento de Consultas"',
             'subtitle: "COS480 Construção de Banco de Dados — Grupo 3 — UFRJ, 2026.2"',
             'author:']
    lines += [f'  - "{name} — DRE {dre} ({part})"' for name, dre, part in members(readme)]
    lines += ['lang: pt-BR', '---', '']
    return '\n'.join(lines) + '\n'


def read_stats(path):
    """base_stats.csv -> {block_size: {tabela: linha}} com números convertidos."""
    out = {}
    with Path(path).open(newline='') as handle:
        for row in csv.DictReader(handle):
            row['n'], row['block_size'] = int(row['n']), int(row['block_size'])
            row['estimated_blocks'] = int(row['estimated_blocks'])
            row['estimated_bfr'] = float(row['estimated_bfr'])
            row['record_size'] = float(row['record_size'])
            row['distinct'] = json.loads(row['distinct'] or '{}')
            out.setdefault(row['block_size'], {})[row['table']] = row
    return out


def _table(header, rows, numeric=()):
    """Tabela Markdown; colunas em `numeric` (índices) alinhadas à direita."""
    align = ['---:' if i in numeric else ':---' for i in range(len(header))]
    out = ['| ' + ' | '.join(header) + ' |', '| ' + ' | '.join(align) + ' |']
    out += ['| ' + ' | '.join(str(c) for c in row) + ' |' for row in rows]
    return '\n'.join(out)


def _int(n):
    return f'{n:,}'.replace(',', '.')        # milhar com ponto (pt-BR)


def _dec(x, digits=1):
    return f'{x:.{digits}f}'.replace('.', ',')  # decimal com vírgula (pt-BR)


def base_section(stats_path):
    by_block = read_stats(stats_path)
    sizes = sorted(by_block)
    any_block = by_block[sizes[0]]
    tables = list(any_block)
    parts = ['## Volumes e cardinalidades\n',
             'Gerado de `results/base_stats.csv`. Tamanho médio do registro em bytes, no formato do P2. '
             'V(A) só nas colunas usadas em junções e seleções, sem contar nulos.\n']
    parts.append(_table(
        ['Tabela', 'n', 'Registro (B)', 'V(A)'],
        [(t, _int(any_block[t]['n']), _dec(any_block[t]['record_size']),
          ', '.join(f'{c} = {_int(v)}' for c, v in sorted(any_block[t]['distinct'].items())) or '—')
         for t in tables], numeric=(1, 2)))
    parts.append('\n## Blocos e fator de blocagem\n')
    parts.append('Empacotamento heap calculado com o codec do P2 e a slotted page (cabeçalho de 10 bytes e slot de 4 bytes), '
                 'enchendo cada bloco na ordem de carga, como o `HeapFile.bulk_load`. Nas tabelas carregadas pela pilha '
                 'real (curso, disciplina, aluno e inscricao), o número coincide com os blocos de dados medidos depois da '
                 'carga (coluna `b` de `base_stats.csv`); turma e detalhes não são carregadas e ficam só com o cálculo.\n')
    parts.append(_table(
        ['Tabela'] + [f'b (B = {b})' for b in sizes] + [f'bfr (B = {b})' for b in sizes],
        [(t, *(_int(by_block[b][t]['estimated_blocks']) for b in sizes),
          *(_dec(by_block[b][t]['estimated_bfr']) for b in sizes)) for t in tables],
        numeric=range(1, 1 + 2 * len(sizes))))
    parts.append('\n## Adequação das combinações de tamanho\n\n'
                 'Critério (P6 §2.3): a tabela menor cabe em M − 2 blocos e a maior tem pelo menos '
                 '10 × DATA blocos, com as áreas padrão do buffer em B = 4096 (D-P1-01, D-P1-06):\n')
    parts.append(_table(['B', 'WORK = M', 'DATA', 'menor ≤', 'maior ≥'],
                        [(b, a[PageType.WORK], a[PageType.DATA], a[PageType.WORK] - 2,
                          _int(10 * a[PageType.DATA])) for b, a in ((b, areas_for_block(b)) for b in sizes)],
                        numeric=range(5)))
    rows = []
    for b in sizes:
        for check in size_checks_for_block(by_block[b], b):
            rows.append((check['size_combo'], b, 'ok' if not check['problems'] else '; '.join(check['problems'])))
    parts.append('\n' + _table(['Combinação', 'B', 'Situação'], rows, numeric=(1,)))
    return '\n'.join(parts) + '\n'


def _schematic_workload():
    """Consultas de seleção só com a estrutura (ids e tipos): a contagem de linhas da
    matriz não depende dos valores sorteados, então não precisa de base preparada."""
    out = [dict(id=f'eq_dre_{i:02d}', kind='select', sel_type='eq_unique', column='dre',
                operator='=', value=0, selectivity=0) for i in range(EQ_SAMPLES)]
    out += [dict(id=f'range_cr_{sel:g}', kind='select', sel_type='range_nonunique', column='cr',
                 operator=op, value=0, selectivity=sel) for sel, op in CR_RANGES]
    return out


def matrix_section():
    joins = join_experiments()
    regular = [e for e in joins if 'outer' not in e.args and 'build' not in e.args]
    by_config = Counter(e.config for e in regular)
    parts = ['## Composição da matriz\n', 'Contada a partir de `bench/matrix.py`.\n',
             _table(['Configuração', 'Linhas de junção'], sorted(by_config.items()), numeric=(1,)),
             f'\nTotal: {len(regular)} linhas de junção (3 combinações de tamanho × 3 famílias de operadores × '
             f'{len(regular) // 9} configurações físicas), mais {len(joins) - len(regular)} com o lado '
             f'externo ou construtor forçado.']
    selects = select_experiments(_schematic_workload())
    by_type = Counter((e.sel_type, e.config) for e in selects)
    parts += ['\n', _table(['Seleção', 'Configuração', 'Linhas'],
                           [(t, c, n) for (t, c), n in sorted(by_type.items())], numeric=(2,)),
              f'\nTotal: {len(selects)} linhas de seleção ({EQ_SAMPLES} igualdades em `dre` e '
              f'{len(CR_RANGES)} faixas em `cr`).']
    factors = Counter(e.exp_id.split('.')[1].rsplit('_', 1)[0] for e in factor_experiments(_schematic_workload()))
    names = {'toss': 'toss-immediate', 'prefetch': 'prefetch', 'work': 'memória WORK'}
    parts += ['\n', _table(['Fator único', 'Linhas'], [(names[f], n) for f, n in factors.items()], numeric=(1,)),
              f'\nTotal: {sum(factors.values())} linhas de fator único, cada uma igual a uma linha da '
              'matriz principal com um só fator mudado.']
    return '\n'.join(parts) + '\n'


def decision_cards(folder=DECISIONS_DIR):
    """Cartões de `docs/decisoes/P*.md`: lista de (id, título, status), na ordem dos arquivos.

    Status resumido: a primeira palavra do campo, sem negrito, itálico ou crase
    (decidida, provisória ou revista), mais "(revista)" quando o campo diz "revista
    em". Levanta ValueError, com o nome do arquivo, se um título parecido com cartão
    estiver fora do formato, se o status não for do vocabulário ou se o id se
    repetir ou for de outra parte: um cartão fora do formato sumiria do índice em
    silêncio, e o relatório diria que tudo está justificado.
    """
    cards, seen = [], set()
    paths = sorted(p for p in Path(folder).glob('*.md') if re.fullmatch(r'p\d\.md', p.name, re.I))
    for path in sorted(paths, key=lambda p: p.name.upper()):
        text = path.read_text()
        found = _CARD.findall(text)
        if len(found) != len(_CARD_LIKE.findall(text)):
            raise ValueError(f'{path}: cartão fora do formato; esperado {_CARD_FORMAT}')
        for card_id, title, status in found:
            word = re.match(r'[^\W\d_]+', status.strip('*_` ').lower())
            if word is None or word.group(0) not in _STATUS:
                raise ValueError(f'{path}: {card_id} com status {status!r}; esperado um de {_STATUS}')
            word = word.group(0)
            if word != 'revista' and re.search(r'\brevista em\b', status.lower()):
                word += ' (revista)'
            if card_id in seen or card_id[2:4].upper() != path.stem.upper():
                raise ValueError(f'{path}: {card_id} repetido ou de outra parte')
            seen.add(card_id)
            cards.append((card_id, title.strip(), word))
    return cards


def decisions_section(folder=DECISIONS_DIR, chapter=REPORT_DIR / DESIGN_CHAPTER):
    """Índice de todos os cartões com status e o item do capítulo 2 que cita cada um.

    Só conta citação dentro de uma seção "## " e fora de nota: uma linha que começa
    com ">" (ex.: "os cartões do P4 entram depois") não justifica decisão nenhuma.
    """
    sections, current = {}, None
    for line in Path(chapter).read_text().splitlines():
        if line.startswith('## '):
            current = line[3:].strip()
        elif current and not line.lstrip().startswith('>'):
            for card_id in re.findall(r'D-P\d-\d\d', line):
                sections.setdefault(card_id, [])
                if current not in sections[card_id]:
                    sections[card_id].append(current)
    cards = decision_cards(folder)
    rows = [(card_id, title.replace('|', '\\|'), status, '; '.join(sections.get(card_id, ['—'])))
            for card_id, title, status in cards]
    pending = sum(status.startswith('provisória') for _, _, status in cards)
    return '\n'.join([
        '## Índice dos cartões de decisão\n',
        f'Gerado de `docs/decisoes/`: {len(cards)} {"cartão" if len(cards) == 1 else "cartões"}, '
        f'{pending} {"provisório" if pending == 1 else "provisórios"}. '
        'A última coluna diz em que item da seção anterior o cartão é justificado.\n',
        _table(['Cartão', 'Decisão', 'Status', 'Item'], rows)]) + '\n'


def generate(stats, readme='README.md', out_dir=REPORT_DIR, results=None):
    target = Path(out_dir) / 'gerado'
    target.mkdir(parents=True, exist_ok=True)
    (target / 'capa.md').write_text(cover(readme))
    (target / 'decisoes.md').write_text(decisions_section())
    (target / 'base.md').write_text(base_section(stats))
    (target / 'matriz.md').write_text(matrix_section())
    (target / 'resultados.md').write_text(results_section(**(results or RESULTS)))
    return target


def _rows(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline='') as handle:
        return list(csv.DictReader(handle))


def _f(row, col):
    value = row.get(col, '')
    return None if value in ('', None) else float(value)


def _blocks(row, prefix='io'):
    reads = _f(row, f'{prefix}.reads')
    return None if reads is None else reads + (_f(row, f'{prefix}.writes') or 0)


def _cell(measured, estimated=None, bold=False):
    """'medido (est. x)'; em negrito o vencedor."""
    if measured is None:
        return '—'
    text = _int(round(measured))
    if bold:
        text = f'**{text}**'
    return text if estimated is None else f'{text} ({_int(round(estimated))})'


def _status(row):
    if row is None:
        return 'falta'
    if row.get('status') != 'ok':
        return row.get('status') or '—'
    if str(row.get('valid')).lower() == 'false':
        return 'INVÁLIDO'
    return None


JOIN_LABELS = {'small_small': 'curso $\\bowtie$ disciplina (menor $\\bowtie$ menor)',
               'small_large': 'curso $\\bowtie$ aluno (menor $\\bowtie$ maior)',
               'large_large': 'aluno $\\bowtie$ inscricao (maior $\\bowtie$ maior)'}
ALG_NAMES = {'nl_join': 'nested-loop', 'sort_merge_join': 'sort-merge', 'hash_join': 'hash join'}


def join_tables(rows):
    """Uma tabela por combinação: configuração × algoritmo, medido (estimado), vencedor em negrito."""
    by_id = {r['exp_id']: r for r in rows}
    parts = []
    winners = []
    labels = [label for label, *_ in __import__('bench.matrix', fromlist=['join_configs']).join_configs(
        'x', 'r', 'rc', 's', 'sc')]
    for combo, title in JOIN_LABELS.items():
        lines = []
        for label in labels:
            cells = {alg: by_id.get(f'join.{combo}.{label}.{alg}') for alg in ALG_NAMES}
            good = {a: _blocks(r) for a, r in cells.items() if _status(r) is None}
            low = min(good.values()) if good else None
            best = [a for a, v in good.items() if v == low]      # empate: todos em negrito
            out = [f'`{label}`']
            for alg, r in cells.items():
                bad = _status(r)
                if bad:
                    out.append(bad)
                else:
                    variant = f" *{r['variant']}*" if r.get('variant') else ''
                    out.append(_cell(_blocks(r), _blocks(r, 'est'), alg in best) + variant)
            lines.append(out)
            name = ' = '.join(ALG_NAMES[a] for a in best) if best else '—'
            winners.append((combo, label, name if len(best) < 2 else f'empate: {name}',
                            _int(round(low)) if best else '—'))
        parts += [f'\n### {title}\n',
                  _table(['Config.'] + list(ALG_NAMES.values()), lines)]
    return '\n'.join(parts), winners


def forced_side_table(rows):
    """Linhas de lado forçado (enunciado §5.1.3) ao lado da escolha automática."""
    lines = []
    for alg, param in (('nl_join', 'outer'), ('hash_join', 'build')):
        auto = next((r for r in rows if r['exp_id'] == f'join.small_large.a.{alg}'), None)
        for side, row in [('auto', auto)] + [
                (side, next((r for r in rows if r['exp_id'] == f'join.small_large.a.{alg}.{param}_{side}'), None))
                for side in ('r', 's')]:
            if row is None:
                continue
            info = json.loads(row.get('info_json') or '{}')
            chosen = info.get(param, '')
            lines.append((ALG_NAMES[alg], f'{param} = {side}', chosen or '—', _status(row) or
                          _cell(_blocks(row), _blocks(row, 'est'))))
    return _table(['Algoritmo', 'Pedido', 'Lado usado', 'Blocos medidos (estimados)'], lines)


def select_tables(rows):
    eq, rng = {}, {}
    for r in rows:
        if not r['exp_id'].startswith('select.'):
            continue
        query, path = r['exp_id'].removeprefix('select.').rsplit('.', 1)
        if r['sel_type'] == 'eq_unique':
            eq.setdefault(path, []).append(r)
        else:
            rng.setdefault(path, {})[query.removeprefix('range_cr_')] = r
    eq_lines = []
    for path, group in eq.items():
        bad = next((_status(r) for r in group if _status(r)), None)
        if bad:
            eq_lines.append((f'`{path}`', bad, '', ''))
            continue
        mean = lambda col: sum(_f(r, col) or 0 for r in group) / len(group)  # noqa: E731
        eq_lines.append((f'`{path}`', _dec(mean('io.reads')), _dec(mean('io.seeks')),
                         _dec(mean('est.reads'))))
    rng_lines = []
    sels = sorted({s for v in rng.values() for s in v}, key=float)
    for path, by_sel in rng.items():
        line = [f'`{path}`']
        for sel in sels:
            r = by_sel.get(sel)
            bad = _status(r)
            line.append(bad or f"{_cell(_f(r, 'io.reads'), _f(r, 'est.reads'))}; {_int(int(_f(r, 'io.seeks')))} seeks")
        rng_lines.append(line)
    return (_table(['Caminho', 'Leituras (média)', 'Seeks (média)', 'Estimado (média)'], eq_lines,
                   numeric=(1, 2, 3)),
            _table(['Caminho'] + [f'{float(s):.0%} das linhas' for s in sels], rng_lines))


def factor_tables(rows):
    out = {}
    for r in rows:
        parts = r['exp_id'].split('.', 2)
        if parts[0] != 'factor':
            continue
        name, level = parts[1].rsplit('_', 1)
        out.setdefault(name, {}).setdefault(parts[2], {})[level] = r
    tables = {}
    for name, by_origin in out.items():
        order = {'off': 0, 'on': 1}                   # toss: o nível-base (off) primeiro
        levels = sorted({lv for v in by_origin.values() for lv in v},
                        key=lambda lv: (not lv[0].isdigit(), order.get(lv, 2), lv.zfill(8)))
        lines = []
        for origin, by_level in by_origin.items():
            line = [f'`{origin}`']
            for lv in levels:
                r = by_level.get(lv)
                bad = _status(r)
                if bad:
                    line.append(bad)
                    continue
                info = json.loads(r.get('info_json') or '{}')
                extra = [f"{k} = {info[k]}" for k in ('passes', 'partitions', 'depth') if k in info]
                line.append(f"{_int(int(_f(r, 'io.reads')))} L / {_int(int(_f(r, 'io.writes') or 0))} G / "
                            f"{_int(int(_f(r, 'io.seeks')))} seeks" + (f" ({', '.join(extra)})" if extra else ''))
            lines.append(line)
        tables[name] = _table(['Linha da matriz'] + [f'{name} = {lv}' for lv in levels], lines)
    return tables


def _hits(row, policy):
    """'DATA/INDEX/WORK' hits de uma política (vazio em choice.csv antigo)."""
    values = [row.get(f'{policy}.{area}.hits', '') for area in ('DATA', 'INDEX', 'WORK')]
    return '/'.join(_int(int(v)) for v in values) if all(v not in ('', None) for v in values) else '—'


def policy_table(rows):
    lines = [(r['key'], f"`{r['exp_id']}`", r['area_data'], _int(int(r['LRU.reads'])), _int(int(r['MRU.reads'])),
              _hits(r, 'LRU'), _hits(r, 'MRU'), r['chosen'] or '(demonstração)')
             for r in rows]
    return _table(['Operação', 'Linha', 'DATA', 'Leituras LRU', 'Leituras MRU', 'Hits LRU (D/I/W)',
                   'Hits MRU (D/I/W)', 'Escolhida'], lines, numeric=(2, 3, 4))


def occupancy_table(rows):
    lines = []
    for r in rows:
        if r['phase'] == 'bulk_only':
            continue
        lines.append((f"`{r['variant']}`", r['structure'], r['phase'], _int(int(r['blocks'])),
                      _int(int(r['records'])), r['overflow_blocks'] or '0', r['deleted'] or '—',
                      r['avg_chain_x1000'] or '—'))
    btree = [(f"`{r['variant']}`", r['structure'], _int(int(r['blocks'])), r['levels'], r['leaf_blocks'],
              r['internal_blocks'] or '—') for r in rows if r['phase'] == 'bulk_only']
    return (_table(['Cópia', 'Estrutura', 'Fase', 'Blocos', 'Registros', 'Overflow', 'Slots livres',
                    'Cadeia média ×1000'], lines, numeric=(3, 4, 5, 6, 7)),
            _table(['Variante', 'Estrutura', 'Blocos', 'Níveis', 'Folhas', 'Internos'], btree,
                   numeric=(2, 3, 4, 5)))


def compare_tables(rows):
    from bench.compare_cost import compare
    lines, pending = compare(rows)
    kinds = Counter((line['kind'], bool(line['within_tolerance']), bool(line['explained'])) for line in lines)
    summary = []
    for kind in ('join', 'select'):
        total = sum(n for (k, _, _), n in kinds.items() if k == kind)
        if not total:
            continue
        inside = sum(n for (k, w, _), n in kinds.items() if k == kind and w)
        explained = sum(n for (k, w, e), n in kinds.items() if k == kind and not w and e)
        summary.append((kind, total, inside, explained, total - inside - explained))
    reasons = Counter(why for line in lines if line['reason'] for why in line['reason'].split('; '))
    reason_lines = [(why, n) for why, n in reasons.most_common()]
    pending_lines = [(f"`{p['exp_id']}`", p['variant'] or '—', _int(int(float(p['io.reads']))),
                      _int(int(float(p['est.reads']))), _dec(p['ratio_reads'] or 0, 2), p['reason'] or 'sem motivo')
                     for p in pending]
    return (_table(['Tipo', 'Comparados', 'Dentro da tolerância', 'Fora, com rótulo', 'Fora, sem rótulo'],
                   summary, numeric=(1, 2, 3, 4)),
            _table(['Motivo', 'Linhas'], reason_lines, numeric=(1,)) if reason_lines else '(nenhum)',
            _table(['Linha', 'Variante', 'Leituras', 'Estimadas', 'Razão', 'Motivo'], pending_lines,
                   numeric=(2, 3, 4)) if pending_lines else 'Todas as diferenças fora da tolerância receberam rótulos automáticos.')


def results_section(summary, policy, occupancy):
    """Tabelas do capítulo de resultados. Sem summary.csv, só um aviso (antes da rodada final)."""
    rows = _rows(summary)
    if not rows:
        return '## Tabelas de resultados\n\n(sem `results/summary.csv`: rode a rodada final, #21)\n'
    datasets = sorted({r['dataset'] for r in rows})
    joins, winners = join_tables(rows)
    eq, rng = select_tables(rows)
    factors = factor_tables(rows)
    occ, btree = occupancy_table(_rows(occupancy))
    cmp_summary, cmp_reasons, cmp_pending = compare_tables(rows)
    parts = ['## Tabelas de resultados\n',
             f'Gerado de `results/summary.csv` (base `{", ".join(datasets)}`, mediana das repetições), '
             '`results/policy/choice.csv` e `results/occupancy.csv`. Blocos transferidos = leituras + '
             'gravações; entre parênteses, o estimado pela função de custo de P4/P5.\n',
             '### Junções: blocos por configuração e algoritmo\n',
             'Vencedor de cada configuração em negrito; em itálico, a variante que o algoritmo usou.',
             joins,
             '\n### Vencedor por configuração\n',
             _table(['Combinação', 'Config.', 'Algoritmo vencedor', 'Blocos'],
                    [(c, f'`{label}`', alg, n) for c, label, alg, n in winners], numeric=(3,)),
             '\n### Tabela interna e externa (§5.1.3)\n',
             'curso $\\bowtie$ aluno em heap (config. a), com o lado externo do nested-loop e o construtor '
             'do hash join escolhidos automaticamente e forçados nos dois sentidos.\n',
             forced_side_table(rows),
             '\n### Seleção por igualdade em `aluno.dre` (UNIQUE), média de 20 valores\n', eq,
             '\n### Seleção por faixa em `aluno.cr` (NOT UNIQUE)\n',
             'Leituras medidas (estimadas) e seeks.\n', rng]
    names = {'toss': 'toss-immediate', 'prefetch': 'prefetch (leitura antecipada)', 'work': 'memória WORK'}
    for name, table in factors.items():
        parts += [f'\n### Fator: {names.get(name, name)}\n', 'L = leituras, G = gravações.\n', table]
    policy_rows = _rows(policy)
    if policy_rows:
        parts += ['\n### Escolha da política de substituição (D-P6-15)\n',
                  'Cada operação com LRU e com MRU (toss desligado). A política da matriz é a de menos '
                  'leituras somadas por operação; empate em leituras decide por seeks e, depois, LRU. '
                  'A linha `flood` usa DATA logo abaixo do tamanho da relação interna, só para mostrar o '
                  'caso de livro, e não entra na escolha. Hits por área do buffer (D = DATA, I = INDEX, '
                  'W = WORK): cada área tem a própria política, e as colunas mostram onde ela fez '
                  'diferença.\n', policy_table(policy_rows)]
    if occ:
        parts += ['\n### Ocupação antes e depois da manutenção +10%/−10% (§6.1.1, D-P6-12)\n', occ,
                  '\n### Ocupação das B+ depois da carga em massa (só leitura, D-P3-01)\n', btree]
    parts += ['\n### Estimado × medido\n',
              'Tolerância: 10% ou 1 bloco, o que for maior (`bench/compare_cost.py`).\n', cmp_summary,
              '\n**Classificação automática das diferenças:**\n', cmp_reasons,
              '\n**Diferenças sem rótulo:**\n', cmp_pending]
    return '\n'.join(parts) + '\n'


def build_pdf(out_dir=REPORT_DIR, output='relatorio.pdf', cover_only=False):
    """pandoc + motor LaTeX. LIMITAÇÃO: precisa de pandoc e tectonic (ou xelatex) instalados.

    `cover_only`: só a folha de rosto (`capa.pdf`), que os demais integrantes postam
    no lugar do relatório (enunciado §7.3).
    """
    engine = next((e for e in ('tectonic', 'xelatex') if shutil.which(e)), None)
    if not shutil.which('pandoc') or engine is None:
        raise RuntimeError('instale pandoc e tectonic (ou xelatex) para gerar o PDF')
    out_dir = Path(out_dir)
    sources = [CHAPTERS[0]] if cover_only else [*CHAPTERS, '--toc', '--number-sections']
    # unicode.tex: ≤, ≥, ≈, ⋈ e → que a fonte padrão não tem (sumiam do PDF em silêncio).
    subprocess.run(['pandoc', *sources, '-o', output, f'--pdf-engine={engine}',
                    '-V', 'geometry:margin=2.5cm', '-V', 'classoption=titlepage',
                    '-V', 'fontsize=11pt', '-V', 'toc-depth=2', '-V', 'colorlinks=true', '-V', 'linkcolor=black',
                    '--include-in-header=unicode.tex', '--include-in-header=diagramas.tex'],
                   cwd=out_dir, check=True)
    return out_dir / output


def main():
    parser = argparse.ArgumentParser(description='Gera as partes automáticas do relatório e, opcionalmente, o PDF.')
    parser.add_argument('--stats', type=Path, default=Path('results/base_stats.csv'))
    parser.add_argument('--pdf', action='store_true', help='monta relatorio.pdf na raiz do repositório com pandoc')
    parser.add_argument('--capa', action='store_true', help='monta só a folha de rosto em docs/relatorio/capa.pdf')
    args = parser.parse_args()
    print('partes geradas em', generate(args.stats))
    if args.pdf:
        # na raiz, onde o professor abre o repositório; pandoc roda em docs/relatorio, daí o caminho absoluto
        print('PDF em', build_pdf(output=Path('relatorio.pdf').resolve()))
    if args.capa:
        print('folha de rosto em', build_pdf(output='capa.pdf', cover_only=True))


if __name__ == '__main__':
    main()
