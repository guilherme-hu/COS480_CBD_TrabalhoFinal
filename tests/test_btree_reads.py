"""D14: consultas públicas, oráculos de registros e custos com P1/P2 reais."""
from collections import Counter
from contextlib import closing
from datetime import date

import pytest

from cbd.contracts import Field, FType, IndexKind, IndexSpec, Org, OrgSpec, RID, Schema
from cbd.files.btree_file import BTreeFile
from cbd.files.btree_index import BTreeIndex
from cbd.files.heap import HeapFile
from cbd.records.codec import encode_key


def cold(bp):
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()


@pytest.mark.parametrize('unique', [True, False])
def test_primary_equality_ranges_fetch_reopen(bp, unique):
    schema = Schema('tree', (Field('key', FType.INT), Field('value', FType.VARCHAR, 1000)))
    spec = OrgSpec(Org.BTREE, 'key', unique)
    rows = [(i if unique else i // 20, str(i) + 'x' * (i % 900)) for i in range(600)]
    tree = BTreeFile.create(bp, 'tree', schema, spec)
    tree.bulk_load(iter(rows))
    scan = list(tree.scan())
    for reopen in (False, True):
        if reopen:
            tree.close()
            tree = BTreeFile.open(bp, 'tree', schema, spec)
        for key in (-1, 0, 7, 19, 29, 599, 600, None):
            assert [r for _, r in tree.search(key)] == [r for r in rows if r[0] == key]
        for lo, hi in [(None, None), (None, 7), (7, None), (7, 19), (7, 7), (19, 7)]:
            for li in (False, True):
                for ui in (False, True):
                    expected = [r for r in rows if
                                (lo is None or r[0] > lo or (li and r[0] == lo)) and
                                (hi is None or r[0] < hi or (ui and r[0] == hi))]
                    assert [r for _, r in tree.range(lo, hi, li, ui)] == expected
                    assert bp.pinned() == 0
        for ptr, row in scan:
            assert tree.fetch(ptr) == row
        for ptr in [None, (), (1,), (1, 0), (0, 0), (tree._tree.meta.root, 65535),
                    (-1, 0), (999999, 0), (2, -1), (2, 65535), (True, 0), (2, '0')]:
            with pytest.raises(KeyError):
                tree.fetch(ptr)
        for cursor in [tree.scan(), tree.search(7), tree.range(None, None)]:
            with closing(cursor):
                next(cursor)
                assert bp.pinned() == 1
            assert bp.pinned() == 0
        for call in [lambda: list(tree.search('bad')), lambda: list(tree.range(0, 'bad'))]:
            cold(bp)
            with pytest.raises(ValueError):
                call()
            assert bp.fm.io.reads == 0
        cold(bp)
        assert list(tree.range(19, 7)) == []
        assert list(tree.search(None)) == []
        assert bp.fm.io.reads == 0
    tree.close()
    for cursor in [tree.search(None), tree.range(None, None)]:
        with pytest.raises(RuntimeError):
            list(cursor)
    with pytest.raises(RuntimeError):
        tree.fetch(scan[0][0])


def test_nonunique_ten_thousand_hundred_keys(bp):
    schema = Schema('tree', (Field('key', FType.INT), Field('id', FType.INT)))
    rows = [(key, i) for key in range(100) for i in range(100)]
    tree = BTreeFile.create(bp, 'tree', schema, OrgSpec(Org.BTREE, 'key', False))
    tree.bulk_load(iter(rows))
    assert tree.height > 1
    for key in range(100):
        found = list(tree.search(key))
        assert [r for _, r in found] == rows[key * 100:(key + 1) * 100]
        assert len({ptr for ptr, _ in found}) == 100
        assert all(tree.fetch(ptr) == r for ptr, r in found)
    assert bp.pinned() == 0


@pytest.mark.parametrize('field,values', [
    (Field('key', FType.VARCHAR, 40), ['', 'Ana', 'Z', 'a', 'ação', 'é', '水']),
    (Field('key', FType.FLOAT), [-2.5, -0.0, 0.0, 3.5, 8.0]),
    (Field('key', FType.DATE), [date(2000, 1, 1), date(2026, 11, 28)]),
])
def test_key_codecs_order_and_duplicates(bp, field, values):
    schema = Schema('tree', (field, Field('id', FType.INT)))
    rows = sorted([(v, i) for i, v in enumerate(values)] * 2)
    tree = BTreeFile.create(bp, 'tree', schema, OrgSpec(Org.BTREE, 'key', False))
    tree.bulk_load(iter(rows))
    assert [r for _, r in tree.range(None, None)] == rows
    assert [r[0] for _, r in tree.range(None, None)] == sorted(
        [r[0] for r in rows], key=lambda value: encode_key(field, value))
    for key in values:
        assert Counter(r for _, r in tree.search(key)) == Counter(r for r in rows if r[0] == key)
    if field.ftype is FType.FLOAT:
        for cursor in [tree.search(float('nan')), tree.range(0, float('nan'))]:
            with pytest.raises(ValueError):
                list(cursor)


def test_secondary_groups_boundaries_reopen_and_close(bp):
    schema = Schema('heap', (Field('key', FType.INT), Field('id', FType.INT)))
    rows = [(i % 5, i) for i in range(2400)]
    data = HeapFile.create(bp, 'heap', schema, OrgSpec(Org.HEAP))
    data.bulk_load(iter(rows))
    pairs = sorted((row[0], ptr) for ptr, row in data.scan())
    spec = IndexSpec('heap', 'key', IndexKind.BTREE, False)
    tree = BTreeIndex.create(bp, 'index', spec, schema.get('key'), data)
    tree.bulk_load(iter(pairs))
    for reopen in (False, True):
        if reopen:
            tree.close()
            tree = BTreeIndex.open(bp, 'index', spec, schema.get('key'), data)
        assert list(tree.range(None, None)) == pairs
        for key in [-1, 0, 1, 4, 5, None]:
            found = list(tree.search(key))
            assert found == [p for k, p in pairs if k == key]
            assert Counter(data.fetch(p) for p in found) == Counter(r for r in rows if r[0] == key)
        for li in (False, True):
            for ui in (False, True):
                assert list(tree.range(1, 3, li, ui)) == [
                    (k, p) for k, p in pairs if (k > 1 or (li and k == 1)) and
                    (k < 3 or (ui and k == 3))]
        assert list(tree.range(4, 1)) == []
        with pytest.raises(ValueError):
            list(tree.search('bad'))
        for cursor in [tree.search(1), tree.range(None, None)]:
            with closing(cursor):
                next(cursor)
                assert bp.pinned() == 2
            assert bp.pinned() == 0
    # Um grupo pode começar no meio e cruzar auxiliares: a quantidade deve
    # impedir que uma busca devolva o próximo grupo da mesma página.
    cold(bp)
    assert len(list(tree.search(1))) == 480
    # Raiz-folha + auxiliares: início480 (página2/slot72), final959 (página3).
    assert bp.fm.io.reads == 3
    assert bp.pinned() == 0


@pytest.mark.parametrize('unique', [True, False])
def test_primary_deep_cold_costs(bp, unique):
    schema = Schema('wide', (Field('key', FType.CHAR, 200), Field('payload', FType.VARCHAR, 3000)))
    rows = [(f'{i:05d}', 'x' * 3000) for i in range(442)]
    tree = BTreeFile.create(bp, 'wide', schema, OrgSpec(Org.BTREE, 'key', unique))
    tree.bulk_load(iter(rows))
    assert tree.height == 4
    cold(bp)
    result = list(tree.search('00200'))
    assert [r for _, r in result] == [rows[200]]
    # UNIQUE:3 internos+resposta. NOT UNIQUE/ID0: chega à predecessora
    # do separador (valor,ID), e lê sucessora para detectar fim:3+3=6.
    assert bp.fm.io.reads == (4 if unique else 6)
    assert bp.fm.io.writes == 0
    cold(bp)
    assert tree.fetch(result[0][0]) == rows[200]
    assert bp.fm.io.reads == 1
    assert bp.fm.io.writes == 0
    cold(bp)
    assert [r for _, r in tree.range('00200', '00205')] == rows[200:206]
    #3 internos+6 folhas com respostas; NOT UNIQUE visita ainda as duas
    # folhas de fronteira, pois separadores incluem ID e a API busca o campo.
    assert bp.fm.io.reads == (9 if unique else 11)
    assert bp.fm.io.writes == 0
    cold(bp)
    assert [r for _, r in tree.range(None, None)] == rows
    assert bp.fm.io.reads == 442  # primeira folha conhecida: sem3 internos.
    assert bp.fm.io.writes == 0
    assert bp.pinned() == 0


def test_empty_queries_and_invalid_rids(bp):
    schema = Schema('empty', (Field('key', FType.INT),))
    tree = BTreeFile.create(bp, 'empty', schema, OrgSpec(Org.BTREE, 'key', True))
    cold(bp)
    assert list(tree.search(1)) == list(tree.range(None, None)) == []
    with pytest.raises(KeyError):
        tree.fetch(RID(1, 0))
    assert bp.fm.io.reads == 0


def test_secondary_multilevel_public_ranges_reopen(bp):
    schema = Schema('wide', (Field('key', FType.CHAR, 200), Field('id', FType.INT)))
    data = HeapFile.create(bp, 'heap', schema, OrgSpec(Org.HEAP))
    data.bulk_load((f'{i:05d}', j) for i in range(450) for j in range(2))
    pairs = sorted((r[0], ptr) for ptr, r in data.scan())
    spec = IndexSpec('wide', 'key', IndexKind.BTREE, False)
    tree = BTreeIndex.create(bp, 'index', spec, schema.get('key'), data)
    tree.bulk_load(iter(pairs))
    assert tree.stats()['levels'] == 3
    for reopen in (False, True):
        if reopen:
            tree.close()
            tree = BTreeIndex.open(bp, 'index', spec, schema.get('key'), data)
        for lo, hi in [(None, None), ('00000', '00020'), ('00018', '00449'),
                       ('00450', None), ('00019', '00019'), ('00200', '00100')]:
            for li in (False, True):
                for ui in (False, True):
                    expected = [(k, ptr) for k, ptr in pairs if
                        (lo is None or k > lo or (li and k == lo)) and
                        (hi is None or k < hi or (ui and k == hi))]
                    assert list(tree.range(lo, hi, li, ui)) == expected
                    assert bp.pinned() == 0
        cold(bp)
        assert list(tree.search('00200')) == [p for k, p in pairs if k == '00200']
        # Dois internos + folha + uma auxiliar com os dois RIDs do grupo.
        assert bp.fm.io.reads == 4
        assert bp.fm.io.writes == 0


def test_decode_errors_release_primary_and_auxiliary_pins(bp, monkeypatch):
    schema = Schema('tree', (Field('key', FType.INT),))
    data = BTreeFile.create(bp, 'tree', schema, OrgSpec(Org.BTREE, 'key', True))
    data.bulk_load([(1,), (2,)])
    spec = IndexSpec('tree', 'key', IndexKind.BTREE, False)
    index = BTreeIndex.create(bp, 'index', spec, schema.get('key'), data)
    index.bulk_load((row[0], ptr) for ptr, row in data.scan())
    def fail(*args):
        raise ValueError('decode injetado')
    with monkeypatch.context() as patch:
        patch.setattr(data._entries, 'decode', fail)
        with pytest.raises(ValueError, match='injetado'):
            list(data.range(None, None))
        assert bp.pinned() == 0
    monkeypatch.setattr(data, 'decode_ptr', fail)
    with pytest.raises(ValueError, match='injetado'):
        list(index.search(1))
    assert bp.pinned() == 0
