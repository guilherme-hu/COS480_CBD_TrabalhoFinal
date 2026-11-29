"""Carga de manutenção +10%/−10% e ocupação (indicador §6.1.1, #17, D-P6-12)."""
import csv
import hashlib
import json
import random
import shutil

import pytest

from bench import maintenance as mnt
from bench.build import MAINTENANCE_VARIANTS, load_physical_folder, prepare
from bench.generator import Dataset
from bench.matrix import BASE_AREAS
from bench.schema import SCHEMAS
from cbd.contracts import BufferConfig, StorageConfig


@pytest.fixture(scope='module')
def loaded(tmp_path_factory):
    data = tmp_path_factory.mktemp('mnt') / 'data'
    prepare(data, Dataset(.002))
    load_physical_folder(data, (4096,), 64)
    return data


def _digest(folder):
    return {p.relative_to(folder): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob('*')) if p.is_file()}


def test_occupancy_csv_before_and_after_on_every_maintenance_copy(loaded, tmp_path):
    base = _digest(loaded / 'db_4k')
    out = tmp_path / 'occupancy.csv'
    rows = mnt.run(loaded, out)
    with out.open(newline='') as handle:
        written = list(csv.DictReader(handle))
    assert len(written) == len(rows) and tuple(written[0]) == mnt.COLUMNS
    # Critério 1: stats() do arquivo e de cada índice de cada cópia, antes e depois.
    for variant in MAINTENANCE_VARIANTS:
        mine = [r for r in written if r['variant'] == variant]
        before = {r['structure'] for r in mine if r['phase'] == 'before'}
        after = {r['structure'] for r in mine if r['phase'] == 'after'}
        assert 'data' in before and before == after
        if variant == 'aluno__heap_mnt':
            # Índice hash UNIQUE em dre mantido junto; o B+ das outras colunas não existe na cópia
            # (D-P6-12), e inscricao.dre é NOT UNIQUE, então inscricao__heap_mnt fica sem índice.
            assert before == {'data', 'index:dre'}
        data_before = next(r for r in mine if r['phase'] == 'before' and r['structure'] == 'data')
        data_after = next(r for r in mine if r['phase'] == 'after' and r['structure'] == 'data')
        n = int(data_before['records'])
        k = round(n * mnt.FRACTION)
        # +k e −k: o número de registros volta ao de antes; as duas cargas aconteceram.
        assert int(data_after['inserts']) == int(data_after['deletes']) == k > 0
        assert int(data_after['records']) == n
        assert int(data_after['io.writes']) > 0
        # O I/O da carga só na linha 'data' (revisão #18): somar a coluna não duplica.
        assert all(r['io.reads'] == '' for r in mine if r['structure'] != 'data')
    # A base medida pela matriz não muda: a manutenção roda numa cópia.
    assert _digest(loaded / 'db_4k') == base


def test_btree_rows_are_bulk_only_with_measured_height(loaded, tmp_path):
    rows = mnt.run(loaded, tmp_path / 'occupancy.csv')
    btree = [r for r in rows if r['phase'] == 'bulk_only']
    # Critério 3: as B+ (primárias e índices sobre o heap) com a ocupação depois da carga,
    # marcadas como só leitura (D-P3-01); nenhuma cópia de manutenção entre elas.
    assert {r['variant'] for r in btree if r['structure'] == 'data'} >= {
        'aluno__bt_dre', 'aluno__bt_curso', 'aluno__bt_cr', 'inscricao__bt_dre'}
    assert all(r['note'] == mnt.BTREE_NOTE and int(r['levels']) >= 1 for r in btree)
    assert not [r for r in btree if r['variant'].endswith('_mnt')]
    assert {r['phase'] for r in rows if r['variant'].endswith('_mnt')} == {'before', 'after'}


def _removed_and_added(loaded, tmp_path, seed, variant='aluno__heap_mnt'):
    """(dres removidos, dres novos) de uma manutenção com `seed`, numa cópia nova da base."""
    from cbd.engine import Engine
    copy = tmp_path / f'seed_{seed}_{len(list(tmp_path.iterdir()))}'
    shutil.copytree(loaded / 'db_4k', copy)
    dre = SCHEMAS['aluno'].idx('dre')
    with Engine(StorageConfig(str(copy), 4096), BufferConfig(areas=dict(BASE_AREAS))) as eng:
        table = eng.catalog.table(variant)
        before = {rec[dre] for _, rec in table.data.scan()}
        mnt.maintain(eng, variant, random.Random(seed))
        after = {rec[dre] for _, rec in table.data.scan()}
    return before - after, after - before


def test_same_seed_same_maintenance_and_other_seed_changes_it(loaded, tmp_path):
    # Critério 2: random.Random(seed) explícita -> a mesma seed remove os mesmos registros.
    # (O CSV de ocupação pode coincidir entre seeds: contar blocos não vê quais registros saíram.)
    first = _removed_and_added(loaded, tmp_path, 1)
    assert _removed_and_added(loaded, tmp_path, 1) == first
    assert _removed_and_added(loaded, tmp_path, 2)[0] != first[0]
    a, b = tmp_path / 'a.csv', tmp_path / 'b.csv'
    mnt.run(loaded, a, seed=1)
    mnt.run(loaded, b, seed=1)
    assert a.read_bytes() == b.read_bytes()


def test_maintain_really_deletes_and_inserts(loaded, tmp_path):
    from cbd.engine import Engine
    copy = tmp_path / 'db_4k'
    shutil.copytree(loaded / 'db_4k', copy)
    with Engine(StorageConfig(str(copy), 4096), BufferConfig(areas=dict(BASE_AREAS))) as eng:
        table = eng.catalog.table('aluno__hs_dre_mnt')
        dre = SCHEMAS['aluno'].idx('dre')
        before = {rec[dre] for _, rec in table.data.scan()}
        mnt.maintain(eng, 'aluno__hs_dre_mnt', random.Random(7))
        after = {rec[dre] for _, rec in table.data.scan()}
        k = round(len(before) * mnt.FRACTION)
        assert len(before - after) == k               # removidos
        assert len(after - before) == k               # novos, com dre acima do maior da base
        assert min(after - before) > max(before)
        # O hash continua achando cada chave nova pela busca, não só pelo scan.
        some = max(after)
        assert [rec[dre] for _, rec in table.data.search(some)] == [some]
        assert eng.bp.pinned() == 0


def test_new_records_never_collide_with_unique_keys():
    rng = random.Random(1)
    schema = SCHEMAS['aluno']
    existing = [tuple(i if f.name == 'dre' else f'{i:011d}' if f.name == 'cpf' else None
                      for f in schema.fields) for i in range(10)]
    fresh = mnt.new_records('aluno', existing, 5, rng)
    dre, cpf = schema.idx('dre'), schema.idx('cpf')
    assert {r[dre] for r in fresh}.isdisjoint(r[dre] for r in existing)
    assert len({r[cpf] for r in fresh}) == 5
    assert {r[cpf] for r in fresh}.isdisjoint(r[cpf] for r in existing)
    with pytest.raises(ValueError):
        mnt.new_records('curso', existing, 1, rng)


def test_maintenance_keeps_the_secondary_index_in_step(loaded, tmp_path):
    # Revisão #18: trocar Table.delete/insert por data.delete/insert passava em tudo. O índice
    # hash em dre de aluno__heap_mnt tem de perder as chaves removidas e ganhar as novas.
    from cbd.engine import Engine
    copy = tmp_path / 'db_4k'
    shutil.copytree(loaded / 'db_4k', copy)
    with Engine(StorageConfig(str(copy), 4096), BufferConfig(areas=dict(BASE_AREAS))) as eng:
        table = eng.catalog.table('aluno__heap_mnt')
        dre = SCHEMAS['aluno'].idx('dre')
        before = {rec[dre] for _, rec in table.data.scan()}
        mnt.maintain(eng, 'aluno__heap_mnt', random.Random(3))
        after = {rec[dre] for _, rec in table.data.scan()}
        idx = table.indexes['dre']
        assert idx.stats()['records'] == len(after)
        assert list(idx.search(min(before - after))) == []
        assert len(list(idx.search(max(after)))) == 1
        assert eng.bp.pinned() == 0


def test_inserts_and_deletes_are_interleaved(loaded, tmp_path, monkeypatch):
    # D-P6-12 promete operações intercaladas: sem o shuffle, todas as remoções viriam antes.
    from cbd.engine import Engine
    from cbd.files.table import Table
    order = []
    real_insert, real_delete = Table.insert, Table.delete
    monkeypatch.setattr(Table, 'insert', lambda self, rec: (order.append('ins'), real_insert(self, rec))[1])
    monkeypatch.setattr(Table, 'delete', lambda self, ptr: (order.append('del'), real_delete(self, ptr))[1])
    copy = tmp_path / 'db_4k'
    shutil.copytree(loaded / 'db_4k', copy)
    with Engine(StorageConfig(str(copy), 4096), BufferConfig(areas=dict(BASE_AREAS))) as eng:
        mnt.maintain(eng, 'aluno__heap_mnt', random.Random(5))
    k = order.count('del')
    assert k == order.count('ins') > 1
    assert order != ['del'] * k + ['ins'] * k and order != ['ins'] * k + ['del'] * k


def test_measured_io_excludes_the_preparation_scan(loaded, tmp_path):
    # O scan que lista os Ptrs é preparação: com fração 0 não há operação, então a janela
    # medida (depois de cold) tem de ter zero leituras e zero gravações.
    from cbd.engine import Engine
    copy = tmp_path / 'db_4k'
    shutil.copytree(loaded / 'db_4k', copy)
    with Engine(StorageConfig(str(copy), 4096), BufferConfig(areas=dict(BASE_AREAS))) as eng:
        rows = mnt.maintain(eng, 'aluno__heap_mnt', random.Random(1), fraction=0)
    after = next(r for r in rows if r['phase'] == 'after' and r['structure'] == 'data')
    assert (after['io.reads'], after['io.writes']) == (0, 0)


def test_btree_index_rows_come_only_from_heap_variants(loaded, tmp_path):
    rows = mnt.run(loaded, tmp_path / 'occupancy.csv')
    btree = [r for r in rows if r['phase'] == 'bulk_only']
    assert all(r['org'] == 'HEAP' for r in btree if r['structure'].startswith('index:'))
    pairs = [(r['variant'], r['structure']) for r in btree]
    assert len(pairs) == len(set(pairs))


def test_new_inscricoes_never_repeat_the_primary_key():
    # Revisão #18: com 2 turmas e 3 alunos, sortear a turma sem conferir repetia (dre, turma).
    rng = random.Random(1)
    schema = SCHEMAS['inscricao']
    dre, turma = schema.idx('dre'), schema.idx('turma')
    existing = [(d, t, 1.0, None) for d in (1, 2, 3) for t in (10,)] + [(1, 11, 1.0, None)]
    fresh = mnt.new_records('inscricao', existing, 2, rng)
    keys = [(r[dre], r[turma]) for r in existing + fresh]
    assert len(keys) == len(set(keys))
