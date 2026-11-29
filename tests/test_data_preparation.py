import csv
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
from types import SimpleNamespace

import pytest

from bench.build import MAINTENANCE_VARIANTS, prepare, load_physical, physical_plan, size_checks
from bench.generator import Dataset, permutation, BASE_COUNTS
from bench.schema import SCHEMAS, PK, PHYSICAL_TABLES
from bench.sqlite_ref import SQLiteReference, to_sql, query_sql, output_signature, from_sql
from cbd.contracts import Org, IndexKind
from cbd.records.hashing import hash_value


@pytest.fixture(scope='module')
def prepared(tmp_path_factory):
    folder = tmp_path_factory.mktemp('prepared')
    prepare(folder, Dataset(.002))
    return folder


@pytest.mark.parametrize('n', [1, 2, 3, 4, 17, 100, 1025])
def test_permutation(n):
    values = list(permutation(n, random.Random(480)))
    assert sorted(values) == list(range(n))
    assert values == list(permutation(n, random.Random(480)))
    if n > 10:
        assert values != sorted(values)


@pytest.mark.parametrize('scale', [0, -1, float('nan'), float('inf')])
def test_invalid_scale(scale):
    with pytest.raises(ValueError):
        Dataset(scale)


def test_schema_is_architecture_contract():
    source = Path('docs/implementacao/00_ARQUITETURA_GERAL.md').read_text()
    code = source.split('### 8.3 Base de dados')[1].split('```python\n')[1].split('```')[0]
    namespace = {}
    exec(code, namespace)
    for table in BASE_COUNTS:
        assert namespace[table.upper()] == SCHEMAS[table]


def test_contracts_are_exact_copy():
    source = Path('docs/implementacao/00_ARQUITETURA_GERAL.md').read_text()
    expected = source.split('## 4. Tipos compartilhados')[1].split('```python\n')[1].split('```')[0]
    assert Path('cbd/contracts.py').read_text() == expected


def test_generator_types_uniqueness_and_determinism():
    dataset = Dataset(.002)
    for table in BASE_COUNTS:
        records = list(dataset.records(table))
        assert len(records) == dataset.counts[table]
        assert records == list(dataset.records(table))
        schema = SCHEMAS[table]
        keys = [tuple(row[schema.idx(c)] for c in PK[table]) for row in records]
        assert len(set(keys)) == len(keys)
        for row in records:
            assert from_sql(schema, to_sql(schema, row)) == row
    for scale in (.000001, .00002):
        tiny = Dataset(scale)
        assert len(list(tiny.records('inscricao'))) == tiny.counts['inscricao']


def test_generator_and_hash_stable_across_processes():
    script = '''import hashlib, json
from bench.generator import Dataset
from cbd.records.hashing import hash_value
print(hash_value("abc"))
print(hashlib.sha256(repr(list(Dataset(.002).records("aluno"))).encode()).hexdigest())
'''
    import os
    results = [subprocess.check_output([sys.executable, '-c', script],
               env=dict(os.environ, PYTHONHASHSEED=seed)) for seed in ('1', '99')]
    assert results[0] == results[1]
    assert hash_value(-0.0) == hash_value(0.0)
    assert hash_value('abc', 0) != hash_value('abc', 1)


def test_sqlite_integrity_without_subsets(prepared):
    with SQLiteReference(prepared / 'ref.sqlite') as ref:
        assert list(ref.conn.execute('PRAGMA foreign_key_check')) == []
        assert ref.conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        for table in BASE_COUNTS:
            assert list(ref.records(table)) == list(Dataset(.002).records(table))
        tables = {row[0] for row in ref.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE '\\_%' ESCAPE '\\'")}
        # Escopo novo (arquitetura §0): só as seis tabelas, sem aluno_p/detalhes_p/turma_p.
        assert tables == set(BASE_COUNTS)
        assert ref.conn.execute('SELECT COUNT(*) FROM aluno WHERE orientador IS NULL').fetchone()[0] > 0
        with pytest.raises(sqlite3.IntegrityError):
            ref.conn.execute('INSERT INTO inscricao VALUES (999999,1,100,NULL)')


def test_all_workload_results_against_python(prepared):
    workload = json.loads((prepared / 'workload.json').read_text())
    joins = [q for q in workload if q['kind'] == 'join']
    assert [(q['r_table'], q['s_table']) for q in joins] == [
        ('curso', 'disciplina'), ('curso', 'aluno'), ('aluno', 'inscricao')]
    assert len([q for q in workload if q.get('sel_type') == 'eq_unique']) == 20
    ranges = [q for q in workload if q.get('sel_type', '').startswith('range')]
    # Escopo novo: só faixa NOT UNIQUE em aluno.cr, metas de 1% e 50%.
    assert [(q['column'], q['operator'], q['target_selectivity']) for q in ranges] == [
        ('cr', '>=', .01), ('cr', '<=', .5)]
    assert all(q['sel_type'] == 'range_nonunique' for q in ranges)
    n_aluno = Dataset(.002).counts['aluno']
    for q in ranges:
        # Quantil empírico: nunca abaixo da meta; acima só por empates (até 10% + 1 registro).
        assert q['target_selectivity'] <= q['selectivity'] <= q['target_selectivity'] * 1.1 + 1 / n_aluno
    with SQLiteReference(prepared / 'ref.sqlite') as ref:
        for query in workload:
            r = query['r_table']
            if query['kind'] == 'join':
                s = query['s_table']
                ri, si = SCHEMAS[r].idx(query['r_column']), SCHEMAS[s].idx(query['s_column'])
                # Referência independente só em escala minúscula, nunca durante a medição.
                left, right = list(ref.records(r)), list(ref.records(s))
                output = [a + b for a in left for b in right if a[ri] is not None and a[ri] == b[si]]
            else:
                import operator
                compare = {'=': operator.eq, '<=': operator.le, '>=': operator.ge}[query['operator']]
                index = SCHEMAS[r].idx(query['column'])
                output = [row for row in ref.records(r) if compare(row[index], query['value'])]
                assert query['selectivity'] == len(output) / Dataset(.002).counts['aluno']
            expected = query['expected']
            assert output_signature(query, reversed(output)) == (expected['count'], expected['checksum'])
            sql, params = query_sql(query)
            assert ref.conn.execute('SELECT COUNT(*) FROM (' + sql + ')', params).fetchone()[0] == len(output)


def test_heap_order_is_not_key_order(prepared):
    # D-P6-04/D-P6-06: a ordem exportada do SQLite (que vira a ordem física do heap)
    # não pode ser agrupada pela chave, nem crescente nem decrescente; senão todo
    # índice secundário na chave vira clustering. Numa permutação aleatória, cerca de
    # metade dos pares vizinhos é crescente; ordenada dá ~1 (ou ~0 se decrescente).
    with SQLiteReference(prepared / 'ref.sqlite') as ref:
        for table, column in (('aluno', 'dre'), ('inscricao', 'dre')):
            keys = [row[SCHEMAS[table].idx(column)] for row in ref.records(table)]
            rising = sum(b > a for a, b in zip(keys, keys[1:])) / (len(keys) - 1)
            assert .35 < rising < .65, (table, rising)


def test_checksum_is_a_sum_so_it_sees_multiplicity(prepared):
    # D-P6-05: [r1, r1] e [r2, r2] têm a mesma contagem e o mesmo XOR (zero), mas
    # somas diferentes. O teste falha se o checksum virar XOR.
    workload = json.loads((prepared / 'workload.json').read_text())
    query = next(q for q in workload if q.get('sel_type') == 'range_nonunique')
    with SQLiteReference(prepared / 'ref.sqlite') as ref:
        r1, r2 = list(ref.records('aluno'))[:2]
    assert output_signature(query, [r1, r1]) != output_signature(query, [r2, r2])
    # Trocar uma tupla por outra também muda o checksum com a mesma contagem.
    assert output_signature(query, [r1, r2])[1] != output_signature(query, [r1, r1])[1]


def test_null_join_and_duplicate_multiplicity():
    with SQLiteReference(':memory:') as ref:
        ref.create_schema()
        course = next(Dataset(.002).records('curso'))
        ref.load('curso', [course])
        student = list(next(Dataset(.002).records('aluno')))
        student[0], student[1], student[7], student[9] = 1, '00000000001', course[0], 42
        ref.load('aluno', [tuple(student)])
        ref.load('disciplina', [(1, course[0], 'd', None, 60, ())])
        ref.load('turma', [(1, 1, '2026.2', 'SEG', 'S01', 42), (2, 1, '2026.2', 'SEG', 'S02', 42)])
        query = dict(kind='join', r_table='aluno', s_table='turma', r_column='orientador', s_column='professor')
        assert ref.result(query)[0] == 2
        ref.conn.execute('UPDATE aluno SET orientador=NULL')
        assert ref.result(query) == (0, 0)


def test_repeated_preparation_and_overwrite_guard(prepared, tmp_path):
    prepare(tmp_path, Dataset(.002))
    for name in ('workload.json', 'base_stats.csv', 'manifest.json', 'physical_plan_4096.json'):
        assert (tmp_path / name).read_bytes() == (prepared / name).read_bytes()
    with pytest.raises(FileExistsError):
        prepare(tmp_path, Dataset(.002))
    before = (tmp_path / 'ref.sqlite').read_bytes()
    # Recriação inválida preserva a base anterior.
    with pytest.raises(ValueError):
        prepare(tmp_path, Dataset(.002), work_pages=1, force=True)
    assert (tmp_path / 'ref.sqlite').read_bytes() == before


def test_plan_and_catalog_adapter(prepared):
    class FakeCatalog:
        def __init__(self):
            self.loaded, self.orgs, self.indexes = {}, {}, {}

        def tables(self):
            return list(self.loaded)

        def create_table(self, schema, org):
            self.orgs[schema.name] = org
            self.indexes[schema.name] = {}

        def load_table(self, name, records, bulk=True):
            self.loaded[name] = list(records)

        def create_index(self, spec):
            self.indexes[spec.table][spec.column] = SimpleNamespace(stats=lambda: {'blocks': 1})

        def table(self, name):
            return SimpleNamespace(stats=lambda: SimpleNamespace(n_records=len(self.loaded[name]),
                                   n_blocks=1, bfr=len(self.loaded[name]), distinct={}),
                                   data=SimpleNamespace(stats=lambda: {'blocks': 1}), indexes=self.indexes[name])

    with SQLiteReference(prepared / 'ref.sqlite') as ref:
        stats = {table: ref.stats(table) for table in SCHEMAS}
        plan = physical_plan(stats)
        assert len({v['name'] for v in plan}) == len(plan)
        # D-P6-12: a B+ é só carga em massa (D-P3-01), então nenhuma variante é incremental.
        assert all(item['bulk'] for item in plan)
        for item in plan:
            for index in item['indexes']:
                if item['org']['org'] == Org.HEAP:
                    assert index['kind'] == (IndexKind.HASH if index['unique'] else IndexKind.BTREE)
                else:
                    assert index['kind'] == IndexKind.BTREE and not index['unique']
                    assert index['column'] != item['org']['key']
        # P6 §3: só curso, disciplina, aluno e inscricao, nas colunas de join/seleção.
        assert {v['name'] for v in plan} == {
            'curso__heap', 'curso__bt_codigo', 'curso__hs_codigo',
            'disciplina__heap', 'disciplina__bt_curso', 'disciplina__hs_curso',
            'aluno__heap', 'aluno__bt_dre', 'aluno__hs_dre', 'aluno__bt_curso',
            'aluno__hs_curso', 'aluno__bt_cr', 'aluno__hs_cr',
            'inscricao__heap', 'inscricao__bt_dre', 'inscricao__hs_dre',
            'aluno__heap_mnt', 'aluno__hs_dre_mnt', 'inscricao__heap_mnt', 'inscricao__hs_dre_mnt',
            'curso__hs_codigo_eq_small_small', 'disciplina__hs_curso_eq_small_small',
            'curso__hs_codigo_eq_small_large', 'aluno__hs_curso_eq_small_large',
            'aluno__hs_dre_eq_large_large', 'inscricao__hs_dre_eq_large_large'}
        # D-P6-12: as cópias de manutenção não têm índice B+ (tabela com B+ recusa alteração, #116).
        maintenance = [item for item in plan if item['name'] in MAINTENANCE_VARIANTS]
        assert len(maintenance) == len(MAINTENANCE_VARIANTS) == 4
        for item in maintenance:
            assert item['org']['org'] != Org.BTREE
            assert all(index['kind'] != IndexKind.BTREE for index in item['indexes'])
        assert [i['column'] for i in next(m for m in maintenance if m['name'] == 'aluno__heap_mnt')['indexes']] == ['dre']
        for item in plan:
            org = item['org']
            if org['org'] == Org.HASH:
                assert org['params']['expected_records'] == stats[item['source']]['n']
                if not org['unique']:
                    assert org['params']['distinct'] == stats[item['source']]['distinct'][org['key']]
        paired = [item for item in plan if '_eq_' in item['name']]
        for r, s in zip(paired[::2], paired[1::2]):
            assert r['org']['params']['seed'] == s['org']['params']['seed']
            assert r['org']['params']['buckets'] == s['org']['params']['buckets']
            # N comum nunca passa do V(A) do lado NOT UNIQUE (D-P6-01).
            for side in (r, s):
                if not side['org']['unique']:
                    assert r['org']['params']['buckets'] <= side['org']['params']['distinct']
        plain_seeds = {item['source']: item['org']['params']['seed'] for item in plan
                       if '__hs_' in item['name'] and '_eq_' not in item['name']}
        assert len(set(plain_seeds.values())) == len(plain_seeds)
        eng = SimpleNamespace(catalog=FakeCatalog())
        rows = load_physical(eng, ref, plan)
        for item in plan:
            assert eng.catalog.loaded[item['name']] == list(ref.records(item['source']))
        assert len(rows) == len(plan)
        with pytest.raises(ValueError, match='existentes'):
            load_physical(eng, ref, plan)
        assert any(c['status'] == 'inadequate' for c in size_checks(stats))


def test_row_override():
    dataset = Dataset(1, (('turma', 100000), ('aluno', 100)))
    assert dataset.counts['turma'] == 100000
    assert dataset.counts['detalhes'] == dataset.counts['aluno'] == 100
    with pytest.raises(ValueError):
        Dataset(1, (('detalhes', 2),))


def test_size_checks_use_areas_of_each_block_size():
    # O critério acompanha as áreas do bloco (memória constante em bytes). Só a função:
    # a bancada oficial usa B = 4096 (D-P6-02 revista, #115).
    from bench.build import size_checks_for_block
    stats = {'curso': dict(estimated_blocks=1), 'disciplina': dict(estimated_blocks=14),
             'aluno': dict(estimated_blocks=968), 'inscricao': dict(estimated_blocks=2273)}
    assert all(c['status'] == 'ok' for c in size_checks_for_block(stats, 8192))
    # Com as áreas fixas em páginas (DATA = 128) o mesmo aluno seria "pequeno demais".
    assert any(c['status'] == 'inadequate' for c in size_checks(stats))
    # O lado "menor" usa o WORK do próprio bloco: disciplina com 40 blocos cabe em
    # M − 2 = 126 (B = 2048), mas não em M − 2 = 30 (B = 8192).
    big = dict(stats, disciplina=dict(estimated_blocks=40), aluno=dict(estimated_blocks=4037),
               inscricao=dict(estimated_blocks=9260))
    small_small = lambda b: next(c for c in size_checks_for_block(big, b) if c['size_combo'] == 'small_small')
    assert small_small(2048)['status'] == 'ok'
    assert small_small(8192)['problems'] == ['disciplina: 40 blocos, esperado <= 30']


@pytest.mark.parametrize('block_size', [2048, 4096, 8192])
def test_estimated_blocks_match_real_heap_bulk_load(prepared, tmp_path, block_size):
    # #90/#94: a estimativa do base_stats.csv usa o RecordCodec e o SlottedPage.HEADER reais.
    # Prova: carregar cada tabela num HeapFile pela pilha real (bulk_load, na ordem do
    # ref.sqlite) dá exatamente estimated_blocks blocos de dados. O arquivo tem ainda
    # meta_blocks blocos (meta + mapa de espaço livre), que a estimativa não conta.
    from cbd.contracts import BufferConfig, OrgSpec, StorageConfig
    from cbd.files.heap import HeapFile
    from cbd.storage.buffer_pool import BufferPool
    from cbd.storage.file_manager import FileManager

    fm = FileManager(StorageConfig(root_dir=str(tmp_path), block_size=block_size))
    bp = BufferPool(fm, BufferConfig())
    try:
        with SQLiteReference(prepared / 'ref.sqlite') as ref:
            for table in BASE_COUNTS:
                expected = ref.stats(table, block_size)['estimated_blocks']
                heap = HeapFile.create(bp, table, SCHEMAS[table], OrgSpec(Org.HEAP))
                heap.bulk_load(ref.records(table))
                stats = heap.stats()
                assert stats['blocks'] - stats['meta_blocks'] == expected, (table, block_size)
                heap.close()
        assert bp.pinned() == 0
    finally:
        bp.flush_all()
        fm.close_all()


# --- #14: carga física a partir da preparação existente, base_stats com o medido -------------

def _build_main(monkeypatch, *argv):
    import sys
    from bench import build
    monkeypatch.setattr(sys, 'argv', ['bench.build', *map(str, argv)])
    build.main()


def test_physical_load_reuses_reference_and_writes_measured_stats(tmp_path, monkeypatch):
    import hashlib
    data, results = tmp_path / 'data', tmp_path / 'results'
    prepare(data, Dataset(.002), block_sizes=(4096,))
    ref = data / 'ref.sqlite'
    before = (ref.stat().st_mtime_ns, hashlib.sha256(ref.read_bytes()).hexdigest())
    # Plano gravado por uma versão anterior (com a variante incremental): tem de ser recalculado.
    stale = json.loads((data / 'physical_plan_4096.json').read_text())
    stale.append(dict(stale[0], name='aluno__bt_dre_inc', bulk=False))
    (data / 'physical_plan_4096.json').write_text(json.dumps(stale))

    _build_main(monkeypatch, '--output', data, '--results', results, '--physical')

    # Critério 1: a referência não foi gerada de novo (mesmo arquivo, mesmos bytes).
    assert (ref.stat().st_mtime_ns, hashlib.sha256(ref.read_bytes()).hexdigest()) == before
    measured = {r['variant']: r for r in json.loads((data / 'physical_stats_4096.json').read_text())}
    assert len(measured) == 26
    with (results / 'base_stats.csv').open(newline='') as handle:
        rows = {r['table']: r for r in csv.DictReader(handle)}
    for table in PHYSICAL_TABLES:
        row = rows[table]
        # Critério 2: b e bfr medidos, vindos da variante heap carregada pela pilha real.
        assert row['basis'] == 'physical'
        assert int(row['b']) == measured[f'{table}__heap']['b']
        assert float(row['bfr']) == measured[f'{table}__heap']['bfr']
        # N4: o estimador do base_stats (#90/#94) dá exatamente os blocos do heap real.
        assert int(row['b']) == int(row['estimated_blocks'])
    assert {r['basis'] for t, r in rows.items() if t not in PHYSICAL_TABLES} == {'estimate'}
    # Critério 3: size checks físicos registrados.
    sizes = json.loads((data / 'physical_sizes_4096.json').read_text())
    assert sizes and {c['basis'] for c in sizes} == {'physical'}


def test_physical_load_refuses_existing_load_and_other_scale(tmp_path, monkeypatch):
    data, results = tmp_path / 'data', tmp_path / 'results'
    prepare(data, Dataset(.002), block_sizes=(4096,))
    _build_main(monkeypatch, '--output', data, '--results', results, '--physical')
    stamp = (data / 'db_4k').stat().st_mtime_ns
    # Uma segunda carga sem --force para antes de tocar na carga existente.
    with pytest.raises(SystemExit):
        _build_main(monkeypatch, '--output', data, '--results', results, '--physical')
    assert (data / 'db_4k').stat().st_mtime_ns == stamp
    # Reaproveitar com outra escala seria medir uma base que não é a pedida.
    with pytest.raises(SystemExit):
        _build_main(monkeypatch, '--output', data, '--results', results, '--physical', '--scale', .01)


# --- #114: B+ só por carga em massa (D-P3-01, D-P6-12) ------------------------------------

def test_physical_load_with_real_btree_never_inserts_incrementally(tmp_path, monkeypatch):
    # Carga física real em 4096 B com a B+ da P3: nenhuma inserção ou remoção registro a
    # registro pode acontecer, nem na Table nem nas estruturas B+. Os espiões levantam erro
    # se forem chamados, então basta a carga terminar para provar o critério.
    from bench.build import load_physical_folder
    from cbd.files.btree_file import BTreeFile
    from cbd.files.btree_index import BTreeIndex
    from cbd.files.catalog import Catalog
    from cbd.files.table import Table
    calls = []

    def spy(name):
        def fail(*args, **kwargs):
            calls.append(name)
            raise AssertionError(f'{name} chamado na carga física')
        return fail
    for cls in (Table, BTreeFile, BTreeIndex):
        for method in ('insert', 'delete'):
            monkeypatch.setattr(cls, method, spy(f'{cls.__name__}.{method}'))
    real_load = Catalog.load_table

    def bulk_only(self, name, recs, bulk=True):
        assert bulk, f'{name}: load_table com bulk=False'
        return real_load(self, name, recs, bulk=bulk)
    monkeypatch.setattr(Catalog, 'load_table', bulk_only)

    data = tmp_path / 'data'
    prepare(data, Dataset(.002), block_sizes=(4096,))
    rows = load_physical_folder(data, (4096,), 64)[4096]

    assert calls == []
    plan = json.loads((data / 'physical_plan_4096.json').read_text())
    btree_primary = {r['variant'] for r in rows if r['org'] == Org.BTREE.value}
    # Todas as B+ primárias do plano foram carregadas (6: uma por coluna de acesso).
    assert btree_primary == {i['name'] for i in plan if i['org']['org'] == Org.BTREE}
    assert len(btree_primary) == 6 and 'aluno__bt_dre' in btree_primary
    # A B+ montada em massa tem dados: todo registro da tabela de origem está nela.
    by_name = {r['variant']: r for r in rows}
    for name in btree_primary:
        assert by_name[name]['n'] == by_name[f"{by_name[name]['table']}__heap"]['n'] > 0
    # Índices B+ secundários também vieram da carga (create_index -> bulk_load).
    assert any(by_name['aluno__heap']['indexes'].get(col) for col in ('curso', 'cr'))


def test_load_physical_refuses_incremental_btree_before_creating_anything(tmp_path):
    # Um plano antigo (ou editado à mão) com bulk = False numa variante com B+ pararia no meio
    # da carga com NotApplicable (Table._require_writable). load_physical recusa antes.
    from cbd.contracts import BufferConfig, StorageConfig
    from cbd.engine import Engine
    from bench.matrix import areas_for_block
    data = tmp_path / 'data'
    prepare(data, Dataset(.002), block_sizes=(4096,))
    plan = json.loads((data / 'physical_plan_4096.json').read_text())
    by_name = {item['name']: item for item in plan}
    cases = [dict(by_name['aluno__bt_dre'], bulk=False),      # B+ primária
             dict(by_name['aluno__heap'], bulk=False)]        # heap com índice B+ em curso/cr
    for bad in cases:
        with Engine(StorageConfig(str(tmp_path / f"db_{bad['name']}"), 4096),
                    BufferConfig(areas=areas_for_block(4096))) as eng, \
                SQLiteReference(data / 'ref.sqlite') as ref:
            with pytest.raises(ValueError, match='carga em massa'):
                load_physical(eng, ref, [by_name['curso__heap'], bad])
            # Recusa antes de criar qualquer variante, inclusive as válidas que vinham antes.
            assert not list(eng.catalog.tables())
    # Heap sem índice B+ continua aceitando carga registro a registro (manutenção, #17).
    with Engine(StorageConfig(str(tmp_path / 'db_mnt'), 4096),
                BufferConfig(areas=areas_for_block(4096))) as eng, \
            SQLiteReference(data / 'ref.sqlite') as ref:
        rows = load_physical(eng, ref, [dict(by_name['inscricao__heap_mnt'], bulk=False)])
    assert rows[0]['n'] > 0
