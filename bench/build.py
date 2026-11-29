"""Preparação da base e plano de carga física. CLI: python -m bench.build --help."""
import argparse
from dataclasses import asdict
import csv
import json
import math
from pathlib import Path
import tempfile

from bench.generator import Dataset, BASE_COUNTS, SEEDS
from bench.schema import SCHEMAS, ACCESS_COLUMNS, PHYSICAL_TABLES
from bench.sqlite_ref import SQLiteReference
from bench.workload import JOINS, prepare_workload
from bench.matrix import BASE_BLOCK_SIZE, areas_for_block
from cbd.contracts import Schema, Org, OrgSpec, IndexKind, IndexSpec, PageType


def _default_buckets(stat, load=.8):
    """N padrão do P2 §6.1 a partir da blocagem estimada: ceil(n / (bfr · load))."""
    return max(1, math.ceil(stat['n'] / (max(1, stat['estimated_bfr']) * load)))


def _hash_params(table, column, stat, **extra):
    params = {'expected_records': stat['n'], **extra}
    if not SCHEMAS[table].get(column).unique:
        # P2 §6.1: em NOT UNIQUE o HashFile limita N a V(A) para evitar buckets vazios.
        params['distinct'] = stat['distinct'][column]
    return params


# D-P6-12: tabelas e coluna do hash primário das cópias de manutenção (#17).
MAINTENANCE_SOURCES = (('aluno', 'dre'), ('inscricao', 'dre'))
MAINTENANCE_VARIANTS = tuple(name for table, column in MAINTENANCE_SOURCES
                             for name in (f'{table}__heap_mnt', f'{table}__hs_{column}_mnt'))


def physical_plan(stats):
    """Variantes físicas do escopo (P6 §3). Só produz especificações; não depende de P1/P2/P3.

    Por tabela de PHYSICAL_TABLES: `<t>__heap` (índice secundário em cada coluna de
    ACCESS_COLUMNS: UNIQUE -> HASH, NOT UNIQUE -> B+), `<t>__bt_<col>` e `<t>__hs_<col>`
    (índices B+ NOT UNIQUE nas outras colunas NOT UNIQUE), um par hash por join com N e
    seed iguais (bucket-join) e as cópias de manutenção de MAINTENANCE_VARIANTS (D-P6-12).
    Tudo com carga em massa: a B+ só é montada assim (D-P3-01).
    """
    plan = []

    def add(table, name, org, column=None, params=None, btree_indexes=True):
        schema = SCHEMAS[table]
        spec = OrgSpec(org, column, schema.get(column).unique if column else False, params or {})
        indexes = []
        for col in ACCESS_COLUMNS[table]:
            field = schema.get(col)
            # Arquitetura §5.3: sobre B+/hash primário só há secundário B+ NOT UNIQUE.
            if org == Org.HEAP or (col != column and not field.unique):
                kind = IndexKind.HASH if field.unique else IndexKind.BTREE
                if kind == IndexKind.BTREE and not btree_indexes:
                    continue
                indexes.append(asdict(IndexSpec(name, col, kind, field.unique)))
        plan.append(dict(source=table, name=name, org=asdict(spec), indexes=indexes, bulk=True))

    for table in PHYSICAL_TABLES:
        seed = SEEDS[table]  # seeds distintas entre tabelas: caso "sem bucket-join"
        add(table, f'{table}__heap', Org.HEAP)
        for col in ACCESS_COLUMNS[table]:
            # Sem parâmetro de ocupação: a B+ da P3 faz carga densa (D-P3-11, folga de 90%
            # preterida) e ignoraria um `fill` (#114).
            add(table, f'{table}__bt_{col}', Org.BTREE, col)
            add(table, f'{table}__hs_{col}', Org.HASH, col,
                _hash_params(table, col, stats[table], seed=seed, load=.8))
    # D-P6-12: cópias só para a manutenção +10%/−10% da #17, sem índice B+ (uma tabela com
    # B+ recusa alteração, D-P3-01 e #116). A matriz não as lê, então continua intacta.
    for table, column in MAINTENANCE_SOURCES:
        add(table, f'{table}__heap_mnt', Org.HEAP, btree_indexes=False)
        add(table, f'{table}__hs_{column}_mnt', Org.HASH, column,
            _hash_params(table, column, stats[table], seed=SEEDS[table], load=.8), btree_indexes=False)
    for combo, r, rc, s, sc in JOINS:
        # D-P6-01: N comum = menor N padrão do par, limitado por V(A)
        # do lado NOT UNIQUE. O lado pequeno não ganha buckets vazios; o grande
        # ganha cadeias de overflow com blocos cheios (ver docs/decisoes/P6.md).
        buckets = min(_default_buckets(stats[r]), _default_buckets(stats[s]))
        for table, col in ((r, rc), (s, sc)):
            if not SCHEMAS[table].get(col).unique:
                buckets = min(buckets, stats[table]['distinct'][col])
        for table, col in ((r, rc), (s, sc)):
            add(table, f'{table}__hs_{col}_eq_{combo}', Org.HASH, col,
                _hash_params(table, col, stats[table], buckets=buckets, seed=480))
    return plan


def load_physical(eng, ref, plan):
    """Carga só via Catalog; falha antes de alterar se já existir uma variante.

    Preparação: fora da medição. Não acessa bytes de arquivos físicos.
    """
    existing = set(eng.catalog.tables())
    conflicts = existing.intersection(item['name'] for item in plan)
    if conflicts:
        raise ValueError(f'Variantes já existentes: {sorted(conflicts)}')
    # D-P6-12 / #114: a B+ só é montada em massa (D-P3-01). Uma variante com B+ (primária ou
    # índice) e bulk = False iria para Table.insert e pararia no meio da carga com NotApplicable;
    # aqui o plano inteiro é recusado antes de criar qualquer arquivo.
    incremental_btree = [item['name'] for item in plan if not item['bulk'] and (
        item['org']['org'] == Org.BTREE or any(i['kind'] == IndexKind.BTREE for i in item['indexes']))]
    if incremental_btree:
        raise ValueError(f'B+ só aceita carga em massa (D-P3-01): {incremental_btree}')
    rows = []
    for item in plan:
        source, name = item['source'], item['name']
        cfg = item['org']
        spec = OrgSpec(Org(cfg['org']), cfg['key'], cfg['unique'], cfg['params'])
        eng.catalog.create_table(Schema(name, SCHEMAS[source].fields), spec)
        eng.catalog.load_table(name, ref.records(source), bulk=item['bulk'])
        for index in item['indexes']:
            eng.catalog.create_index(IndexSpec(name, index['column'], IndexKind(index['kind']),
                                                index['unique'], index['params']))
        table = eng.catalog.table(name)
        stats = table.stats()
        rows.append(dict(table=source, variant=name, org=spec.org.value,
                         n=stats.n_records, b=stats.n_blocks, bfr=stats.bfr,
                         distinct=stats.distinct, data=table.data.stats(),
                         indexes={col: idx.stats() for col, idx in table.indexes.items()}))
    return rows


def size_checks(stats, work_pages=64, data_pages=128, physical=False):
    """Exibe a adequação dos pares; não reclassifica silenciosamente um join."""
    output = []
    for combo, r, _, s, _ in JOINS:
        roles = combo.split('_')
        problems = []
        for table, role in zip((r, s), roles):
            b = stats[table]['b' if physical else 'estimated_blocks']
            limit = work_pages - 2 if role == 'small' else 10 * data_pages
            if (role == 'small' and b > limit) or (role == 'large' and b < limit):
                problems.append(f'{table}: {b} blocos, esperado {"<=" if role == "small" else ">="} {limit}')
        output.append(dict(size_combo=combo, problems=problems,
                           status='inadequate' if problems else 'ok',
                           basis='physical' if physical else 'estimate'))
    return output


def size_checks_for_block(stats, block_size, work_pages=None, physical=False):
    """size_checks com as áreas do próprio bloco (D-P6-02: memória constante em bytes)."""
    areas = areas_for_block(block_size, work_pages)
    return size_checks(stats, areas[PageType.WORK], areas[PageType.DATA], physical)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def prepare(output, dataset, block_sizes=(BASE_BLOCK_SIZE,), work_pages=64, force=False):
    """Gera a referência SQLite, a carga de trabalho e o plano físico de cada B.

    D-P6-02 (revista, #115): a bancada oficial só usa B = 4096 (D-P1-01). Os outros B
    continuam aceitos aqui para testes de corretude que montam a pilha com outro bloco.
    """
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'ref.sqlite'
    if target.exists() and not force:
        raise FileExistsError(f'{target} já existe; use --force para recriar')
    if work_pages < 3 or not block_sizes or any(b not in (2048, 4096, 8192) for b in block_sizes):
        raise ValueError('Blocos: 2048/4096/8192; WORK >= 3')
    # Publicação da referência somente depois de carga e validação bem-sucedidas.
    with tempfile.TemporaryDirectory(prefix='.prepare-', dir=output) as staging:
        staged = Path(staging) / 'ref.sqlite'
        with SQLiteReference(staged) as ref:
            with ref.conn:
                ref.create_schema()
                for table in BASE_COUNTS:
                    print(f'Carregando {table}: {dataset.counts[table]} registros', flush=True)
                    ref.load(table, dataset.records(table))
                ref.add_reference_indexes()
            if list(ref.conn.execute('PRAGMA foreign_key_check')):
                raise ValueError('Falha de integridade referencial')
            if ref.conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Falha de integridade SQLite')
            print('Calculando consultas e assinaturas de referência...', flush=True)
            workload = prepare_workload(ref)
            reports = {}
            plans = {}
            for block_size in block_sizes:
                reports[block_size] = {table: ref.stats(table, block_size) for table in SCHEMAS}
                plans[block_size] = physical_plan(reports[block_size])
            schema = {name: asdict(value) for name, value in SCHEMAS.items()}
            metadata = dict(format_version=2, scale=dataset.scale, rows=dataset.counts, seeds=SEEDS,
                            overrides=dict(dataset.row_overrides), work_pages=work_pages, schema=schema,
                            sizes={b: size_checks_for_block(s, b, work_pages) for b, s in reports.items()})
            ref.conn.execute('CREATE TABLE _preparation (metadata TEXT NOT NULL)')
            ref.conn.execute('INSERT INTO _preparation VALUES (?)', (json.dumps(metadata),))
            ref.conn.commit()
        write_json(Path(staging) / 'manifest.json', metadata)
        write_json(Path(staging) / 'workload.json', workload)
        for block_size, plan in plans.items():
            write_json(Path(staging) / f'physical_plan_{block_size}.json', plan)
        with (Path(staging) / 'base_stats.csv').open('w', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=('table', 'block_size', 'n', 'b', 'bfr',
                                                        'estimated_blocks', 'estimated_bfr',
                                                        'record_size', 'distinct', 'sha256', 'basis'))
            writer.writeheader()
            for block_size, stats in reports.items():
                for table, row in stats.items():
                    writer.writerow(dict(row, table=table, block_size=block_size,
                                         distinct=json.dumps(row['distinct'], sort_keys=True), basis='estimate'))
                    print(f"{table:12s} B={block_size} n={row['n']:7d} "
                          f"blocos_estimados={row['estimated_blocks']:5d} V(A)={row['distinct']}", flush=True)
        # O banco e os arquivos auxiliares só substituem a preparação anterior após sucesso.
        for path in Path(staging).iterdir():
            path.replace(output / path.name)
    return metadata


def physical_base_stats(csv_path, measured):
    """Preenche `b` e `bfr` medidos no base_stats.csv e marca `basis = physical` (#14).

    `measured` = {block_size: linhas de load_physical}. O medido de cada tabela é o da
    variante `<tabela>__heap` (blocos de dados do `stats()` real); tabelas fora da carga
    física (as que nenhum experimento usa) continuam com `basis = estimate`.
    """
    heap = {(block_size, row['table']): row for block_size, rows in measured.items()
            for row in rows if row['variant'] == f"{row['table']}__heap"}
    with Path(csv_path).open(newline='') as handle:
        reader = csv.DictReader(handle)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        found = heap.get((int(row['block_size']), row['table']))
        if found:
            row.update(b=found['b'], bfr=found['bfr'], basis='physical')
    with Path(csv_path).open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load_physical_folder(output, block_sizes, work_pages, force=False):
    """Carrega as variantes do plano físico a partir do `ref.sqlite` existente.

    Não gera dados (#14): lê a referência já preparada. Uma pasta `db_<B>k` que já existe é
    de uma carga anterior; com `force` ela é apagada (a referência foi recriada e a carga
    velha não vale mais), sem `force` a carga para antes de tocar em qualquer arquivo.
    Grava `physical_stats_<B>.json` e `physical_sizes_<B>.json` e devolve {B: linhas}.
    """
    import shutil
    from cbd.engine import Engine
    from cbd.contracts import StorageConfig, BufferConfig
    output = Path(output)
    folders = {b: output / f'db_{b // 1024}k' for b in block_sizes}
    stale = [str(f) for f in folders.values() if f.exists()]
    if stale and not force:
        raise FileExistsError(f'Carga física já existe em {stale}; apague a pasta ou use --force')
    measured = {}
    with SQLiteReference(output / 'ref.sqlite') as ref:
        for block_size, folder in folders.items():
            if folder.exists():
                shutil.rmtree(folder)
            # O plano é recalculado da referência: um physical_plan_<B>.json gravado por uma
            # versão anterior do código (ex.: com a variante incremental, antes da D-P6-12)
            # carregaria variantes que não existem mais.
            plan = physical_plan({table: ref.stats(table, block_size) for table in SCHEMAS})
            write_json(output / f'physical_plan_{block_size}.json', plan)
            cfg = BufferConfig(areas=areas_for_block(block_size, work_pages))
            with Engine(StorageConfig(str(folder), block_size), cfg) as eng:
                rows = load_physical(eng, ref, plan)
            write_json(output / f'physical_stats_{block_size}.json', rows)
            # Só a variante heap de cada tabela: as cópias *_mnt (D-P6-12) têm os mesmos dados.
            by_table = {row['table']: row for row in rows if row['variant'] == f"{row['table']}__heap"}
            write_json(output / f'physical_sizes_{block_size}.json',
                       size_checks_for_block(by_table, block_size, work_pages, physical=True))
            measured[block_size] = rows
    physical_base_stats(output / 'base_stats.csv', measured)
    return measured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scale', type=float, default=None,
                        help='Escala da base (padrão 0,1). Com --physical sobre uma preparação existente, '
                             'se dada, tem de ser a mesma do manifest.json')
    parser.add_argument('--output', type=Path, default=Path('data/prepared'))
    parser.add_argument('--results', type=Path, default=Path('results'),
                        help='Diretório do CSV de estatísticas versionável')
    parser.add_argument('--work-pages', type=int, default=64,
                        help='Páginas WORK (M), em blocos de 4096 B (D-P1-01). '
                             'Confere se a tabela menor cabe em M-2')
    parser.add_argument('--rows', action='append', default=[], metavar='TABLE=N',
                        help='Ajusta um volume; detalhes sempre acompanha aluno')
    parser.add_argument('--force', action='store_true', help='Recria a preparação lógica existente')
    parser.add_argument('--physical', action='store_true',
                        help='Carrega via Engine P1–P3. Sem --force, reaproveita o ref.sqlite existente '
                             '(não gera os dados de novo, #14)')
    args = parser.parse_args()
    reuse = args.physical and not args.force and (args.output / 'ref.sqlite').exists()
    try:
        if reuse:
            # #14: a carga física parte da preparação existente, sem gerar os dados de novo.
            metadata = json.loads((args.output / 'manifest.json').read_text())
            if args.scale is not None and args.scale != metadata['scale']:
                raise ValueError(f"{args.output} foi preparada com escala {metadata['scale']}, "
                                 f"não {args.scale}; use --force para recriar")
            if args.rows:
                raise ValueError('--rows só vale ao preparar a base; use --force para recriar')
            print(f"Reaproveitando a preparação de {args.output} (escala {metadata['scale']})", flush=True)
        else:
            overrides = tuple((name, int(count)) for name, count in (v.split('=') for v in args.rows))
            dataset = Dataset(.1 if args.scale is None else args.scale, overrides)
            metadata = prepare(args.output, dataset, (BASE_BLOCK_SIZE,), args.work_pages, args.force)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    for block_size, checks in metadata['sizes'].items():
        for check in checks:
            for problem in check['problems']:
                print(f'Volume a calibrar (estimativa, B={block_size}): {problem}')
    if args.physical:
        try:
            measured = load_physical_folder(args.output, (BASE_BLOCK_SIZE,), args.work_pages, args.force)
        except ModuleNotFoundError as error:
            parser.exit(2, f'Base lógica pronta. Carga física depende das partes P1–P3 ausentes: {error.name}\n')
        except FileExistsError as error:
            parser.exit(2, f'{error}\n')
        for block_size in measured:
            sizes = json.loads((args.output / f'physical_sizes_{block_size}.json').read_text())
            for check in sizes:
                for problem in check['problems']:
                    print(f'Volume a calibrar (medido, B={block_size}): {problem}')
    import shutil
    args.results.mkdir(parents=True, exist_ok=True)
    # Depois da carga física, para o CSV versionado já sair com basis = physical.
    shutil.copyfile(args.output / 'base_stats.csv', args.results / 'base_stats.csv')
    print(f'Base e carga de trabalho prontas em {args.output}')


if __name__ == '__main__':
    main()
