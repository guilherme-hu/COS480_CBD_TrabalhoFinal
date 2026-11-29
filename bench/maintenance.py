"""Carga de manutenção e ocupação (indicador §6.1.1, issue #17). Camada 1, dono: P6.

Para cada cópia de manutenção (`MAINTENANCE_VARIANTS`, D-P6-12): `stats()` do arquivo de
dados e de cada índice, aplica +10% de inserções e −10% de remoções aleatórias via `Table`
(intercaladas, `random.Random(seed)`) e lê `stats()` de novo. As B+ entram só com a ocupação
depois da carga em massa: são só leitura (D-P3-01, #116). Grava `results/occupancy.csv`.

Usa: Engine, Catalog/Table (P1–P3). Não lê nem grava bytes de disco por fora do buffer.
A base de medição nunca é alterada: a manutenção roda numa cópia temporária de `db_4k/`
(assim a matriz e uma nova execução deste script veem sempre a base recém-carregada).
LIMITAÇÃO: os Ptrs a remover são sorteados de uma lista em memória com todos os Ptrs da
cópia (até 500 000 RIDs). É preparação, fora de qualquer medição e da área WORK; um operador
não poderia fazer isso (AGENTS §0.6).
"""
import argparse
import csv
import json
from pathlib import Path
import random
import shutil
import tempfile

from bench.build import MAINTENANCE_VARIANTS
from bench.matrix import BASE_AREAS, BASE_BLOCK_SIZE
from bench.schema import SCHEMAS
from cbd.contracts import BufferConfig, StorageConfig

SEED = 6017                    # random.Random(seed) explícita (AGENTS §0.8)
FRACTION = .10                 # enunciado §6.1.1: +10% e −10%
STAT_COLUMNS = ('blocks', 'records', 'overflow_blocks', 'levels', 'leaf_blocks', 'internal_blocks',
                'buckets', 'meta_blocks', 'deleted', 'load_x1000', 'max_chain', 'avg_chain_x1000')
COLUMNS = ('table', 'variant', 'org', 'structure', 'phase', *STAT_COLUMNS,
           'inserts', 'deletes', 'io.reads', 'io.writes', 'note')
BTREE_NOTE = 'B+ só leitura depois da carga em massa (D-P3-01, #116): só a ocupação depois da carga'


def new_records(table, existing, count, rng):
    """`count` registros novos para `table`, com chaves que não colidem com as da base.

    aluno: cópia de um aluno sorteado com dre e cpf novos (depois do maior da base), para o
    hash UNIQUE em dre aceitar. inscricao: cópia de uma inscrição sorteada com o mesmo dre e
    outra turma, sorteada até a PK (dre, turma) não existir na base nem entre as novas
    (revisão #18: sem essa conferência, ~50 PKs repetidas em escala 1 e metade em 0,002).
    """
    schema = SCHEMAS[table]
    if table == 'aluno':
        dre, cpf = schema.idx('dre'), schema.idx('cpf')
        top = max(r[dre] for r in existing)
        out = []
        for i in range(count):
            rec = list(rng.choice(existing))
            rec[dre] = top + 1 + i
            rec[cpf] = f'{90_000_000_000 + i:011d}'
            out.append(tuple(rec))
        return out
    if table == 'inscricao':
        dre, turma = schema.idx('dre'), schema.idx('turma')
        turmas = sorted({r[turma] for r in existing})
        used = {(r[dre], r[turma]) for r in existing}
        out = []
        while len(out) < count:
            rec = list(rng.choice(existing))
            # Até 100 sorteios de turma por aluno; se todos repetem a PK, sorteia outro aluno.
            for _ in range(100):
                rec[turma] = rng.choice(turmas)
                if (rec[dre], rec[turma]) not in used:
                    used.add((rec[dre], rec[turma]))
                    out.append(tuple(rec))
                    break
        return out
    raise ValueError(f'sem gerador de manutenção para {table}')


def structure_stats(table):
    """[(estrutura, stats)] do arquivo de dados e de cada índice da tabela."""
    out = [('data', table.data.stats())]
    out += [(f'index:{col}', idx.stats()) for col, idx in sorted(table.indexes.items())]
    return out


def _row(source, variant, org, structure, phase, stats, **extra):
    row = dict(table=source, variant=variant, org=org, structure=structure, phase=phase)
    row.update({c: stats.get(c, '') for c in STAT_COLUMNS})
    row.update(extra)
    return row


def maintain(eng, variant, rng, fraction=FRACTION):
    """Aplica a carga de manutenção em `variant` e devolve as linhas antes/depois do CSV."""
    table = eng.catalog.table(variant)
    source = variant.split('__')[0]
    org = table.data.spec.org.value
    before = structure_stats(table)
    existing = list(table.data.scan())                 # [(Ptr, registro)]
    n = len(existing)
    k = round(n * fraction)
    victims = [ptr for ptr, _ in rng.sample(existing, k)]
    fresh = new_records(source, [rec for _, rec in existing], k, rng)
    del existing
    ops = [('del', p) for p in victims] + [('ins', r) for r in fresh]
    rng.shuffle(ops)                                   # inserções e remoções intercaladas
    eng.cold()
    for kind, value in ops:
        if kind == 'del':
            table.delete(value)
        else:
            table.insert(value)
    eng.bp.flush_all()
    io = eng.snapshot()
    rows = [_row(source, variant, org, s, 'before', st) for s, st in before]
    # O I/O é da carga inteira (arquivo + índices): vai só na linha 'data', para uma soma
    # da coluna não contar a mesma carga uma vez por estrutura.
    load_io = {'io.reads': io['io.reads'], 'io.writes': io['io.writes']}
    rows += [_row(source, variant, org, s, 'after', st, inserts=k, deletes=k,
                  **(load_io if s == 'data' else {}))
             for s, st in structure_stats(table)]
    return rows


def btree_rows(physical_stats, tables=('aluno', 'inscricao')):
    """Ocupação das B+ (primárias e índices) depois da carga em massa, do physical_stats."""
    rows = []
    for item in physical_stats:
        if item['table'] not in tables or item['variant'].endswith('_mnt'):
            continue
        if item['org'] == 'BTREE':
            rows.append(_row(item['table'], item['variant'], 'BTREE', 'data', 'bulk_only',
                             item['data'], note=BTREE_NOTE))
        if item['org'] != 'HEAP':
            continue        # o mesmo índice B+ sobre B+/hash tem a ocupação do índice sobre o heap
        for col, stats in sorted(item['indexes'].items()):
            if stats.get('leaf_blocks'):                # só os índices B+ (o hash não tem folhas)
                rows.append(_row(item['table'], item['variant'], item['org'], f'index:{col}',
                                 'bulk_only', stats, note=BTREE_NOTE))
    return rows


def run(data, output, seed=SEED, fraction=FRACTION):
    """Roda a manutenção numa cópia de `data/db_4k` e grava `output`. Devolve as linhas."""
    from cbd.engine import Engine
    rng = random.Random(seed)
    physical = json.loads((data / f'physical_stats_{BASE_BLOCK_SIZE}.json').read_text())
    rows = []
    with tempfile.TemporaryDirectory(prefix='cbd_mnt_') as tmp:
        copy = Path(tmp) / 'db_4k'
        shutil.copytree(data / f'db_{BASE_BLOCK_SIZE // 1024}k', copy)
        with Engine(StorageConfig(str(copy), BASE_BLOCK_SIZE), BufferConfig(areas=dict(BASE_AREAS))) as eng:
            for variant in MAINTENANCE_VARIANTS:
                rows += maintain(eng, variant, rng, fraction)
    rows += btree_rows(physical)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows({c: r.get(c, '') for c in COLUMNS} for r in rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--data', type=Path, default=Path('data/prepared'))
    parser.add_argument('--output', type=Path, default=Path('results/occupancy.csv'))
    parser.add_argument('--seed', type=int, default=SEED)
    args = parser.parse_args()
    rows = run(args.data, args.output, args.seed)
    for r in rows:
        if r['structure'] == 'data' and r['phase'] != 'bulk_only':
            print(f"{r['variant']:24} {r['phase']:7} blocos={r['blocks']} registros={r['records']} "
                  f"overflow={r['overflow_blocks']}")
    print(f'{len(rows)} linhas em {args.output}')


if __name__ == '__main__':
    main()
