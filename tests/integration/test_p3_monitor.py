"""P3 real nos operadores P4/P5; multiconjuntos conferidos por SQLite."""
from collections import Counter
from contextlib import closing
import sqlite3

import pytest

from cbd.contracts import (BufferConfig, Field, FType, IndexKind, IndexSpec,
                           JoinSide, Org, OrgSpec, PageType, Path, Schema, StorageConfig)
from cbd.engine import Engine
from cbd.exec.access import lookup, read_ordered
from cbd.exec.selection import select_eq, select_range
from cbd.exec.nested_loop import nl_join
from cbd.exec.sort_merge import sort_merge_join, sort_merge_join_cost
from cbd.exec.hash_join import hash_join


def load(eng, name, rows, org, unique):
    schema = Schema(name, (Field('k', FType.INT, unique=unique),
                           Field('payload', FType.VARCHAR, 1000)))
    spec = OrgSpec(org, 'k', unique, {'buckets': 7}) if org is not Org.HEAP else OrgSpec(org)
    table = eng.catalog.create_table(schema, spec)
    eng.catalog.load_table(name, iter(rows))
    return table


def oracle(rr, ss):
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript('CREATE TABLE r(k INT,p TEXT); CREATE TABLE s(k INT,p TEXT);')
        db.executemany('INSERT INTO r VALUES (?,?)', rr)
        db.executemany('INSERT INTO s VALUES (?,?)', ss)
        return Counter(db.execute('SELECT r.k,r.p,s.k,s.p FROM r JOIN s ON r.k=s.k'))


@pytest.mark.parametrize('org', [Org.BTREE, Org.HEAP, Org.HASH])
def test_p4_real_btree_paths_and_cursor_cleanup(tmp_path, org):
    with Engine(StorageConfig(str(tmp_path)), BufferConfig()) as eng:
        rows = [(i % 17, str(i) + 'x' * 100) for i in range(400)]
        table = load(eng, 't', rows, org, False)
        path = Path.PRIMARY
        if org is not Org.BTREE:
            eng.catalog.create_index(IndexSpec('t', 'k', IndexKind.BTREE, False))
            path = Path.SECONDARY
        for value in [None, -1, 0, 7, 16, 17]:
            eng.cold()
            assert Counter(select_eq(eng, table, 'k', value, path)) == Counter(
                r for r in rows if r[0] == value)
            assert eng.bp.pinned() == 0
        for sort_ptrs in (False, True):
            for li in (False, True):
                for ui in (False, True):
                    actual = select_range(eng, table, 'k', 3, 9, li, ui,
                                          path=path, sort_ptrs=sort_ptrs)
                    assert Counter(actual) == Counter(r for r in rows if
                        (r[0] > 3 or (li and r[0] == 3)) and
                        (r[0] < 9 or (ui and r[0] == 9)))
        side = JoinSide(table, 'k', path)
        ordered = list(read_ordered(side))
        assert [r[0] for r in ordered] == sorted(r[0] for r in rows)
        assert Counter(ordered) == Counter(rows)
        for cursor in [lookup(side, 7), read_ordered(side)]:
            with closing(cursor):
                next(cursor)
            assert eng.bp.pinned() == 0
        if path is Path.SECONDARY:
            original = table.data.fetch
            def fail(ptr):
                raise KeyError(ptr)
            table.data.fetch = fail
            with pytest.raises(KeyError):
                next(lookup(side, 7))
            table.data.fetch = original
            assert eng.bp.pinned() == 0


@pytest.mark.parametrize('detail_org', [Org.BTREE, Org.HEAP, Org.HASH])
@pytest.mark.parametrize('operator', [sort_merge_join, nl_join, hash_join])
def test_real_joins_primary_unique_and_nonunique_or_secondary(tmp_path, detail_org, operator):
    cfg = BufferConfig()
    cfg.areas[PageType.WORK] = 6
    with Engine(StorageConfig(str(tmp_path)), cfg) as eng:
        rr = [(i, 'r' + str(i) + 'x' * 500) for i in range(30)]
        ss = [(i % 35, 's' + str(i) + 'x' * 500) for i in reversed(range(140))]
        master = load(eng, 'r', rr, Org.BTREE, True)
        detail = load(eng, 's', ss, detail_org, False)
        detail_path = Path.PRIMARY
        if detail_org is not Org.BTREE:
            eng.catalog.create_index(IndexSpec('s', 'k', IndexKind.BTREE, False))
            detail_path = Path.SECONDARY
        r = JoinSide(master, 'k', Path.PRIMARY)
        s = JoinSide(detail, 'k', detail_path)
        eng.cold()
        expected = oracle(rr, ss)
        info = {}
        assert Counter(operator(eng, r, s, info=info)) == expected
        if operator is sort_merge_join:
            assert info['sorted_r'] is False and info['sorted_s'] is False
        assert eng.bp.pinned() == 0
        assert eng.snapshot()['io.reads'] > 0
        with closing(operator(eng, r, s)) as cursor:
            next(cursor)
        assert eng.bp.pinned() == 0


def test_smj_real_one_ordered_side_minimum_work(tmp_path):
    cfg = BufferConfig()
    cfg.areas[PageType.WORK] = 3
    with Engine(StorageConfig(str(tmp_path)), cfg) as eng:
        rr = [(i, str(i)) for i in range(9)]
        ss = [(i % 9, str(i)) for i in reversed(range(36))]
        r = load(eng, 'r', rr, Org.BTREE, True)
        s = load(eng, 's', ss, Org.HEAP, False)
        assert Counter(sort_merge_join(eng, JoinSide(r, 'k', Path.PRIMARY),
                                       JoinSide(s, 'k', Path.SCAN))) == oracle(rr, ss)
        assert eng.bp.pinned() == 0


def test_smj_cold_full_primary_cost_and_old_estimator_gap(tmp_path):
    with Engine(StorageConfig(str(tmp_path)), BufferConfig()) as eng:
        rr = [(i, 'r' * 3000) for i in range(30)]
        ss = [(i, 's' * 3000) for i in range(30)]
        sides = []
        for name, rows, unique in [('r', rr, True), ('s', ss, False)]:
            schema = Schema(name, (Field('k', FType.INT, unique=unique),
                                   Field('payload', FType.VARCHAR, 3000)))
            table = eng.catalog.create_table(schema, OrgSpec(Org.BTREE, 'k', unique))
            eng.catalog.load_table(name, iter(rows))
            assert table.data.height == 2
            assert table.data.stats()['leaf_blocks'] == 30
            sides.append(JoinSide(table, 'k', Path.PRIMARY))
        estimated = sort_merge_join_cost(eng, *sides)
        eng.cold()
        assert Counter(sort_merge_join(eng, *sides)) == oracle(rr, ss)
        # Dois percursos completos:30+30 folhas, first_leaf evita internos.
        assert eng.snapshot()['io.reads'] == 60
        assert eng.snapshot()['io.writes'] == 0
        assert eng.bp.pinned() == 0
        # D-P5-17 (P5 alinhado ao first_leaf de D-P3-14): o estimador cobra
        # só as folhas, 30+30, igual ao medido. Antes somava h−1 por lado (62).
        assert estimated.reads == 60
