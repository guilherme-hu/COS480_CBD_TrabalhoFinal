"""D-P3-13: contagem independente, zero I/O e catálogo real P2/P3."""
from collections import Counter
from dataclasses import asdict, replace

import pytest

from cbd.contracts import (BufferConfig, Field, FType, IndexKind, IndexSpec, Org,
                           OrgSpec, PageType, Schema, StorageConfig)
from cbd.engine import Engine
from cbd.files.btree_file import BTreeFile
from cbd.files.btree_index import BTreeIndex
from cbd.files.btree_node import _InternalPage
from cbd.files.heap import HeapFile
from cbd.records.slotted_page import SlottedPage


SCHEMA = Schema('tree', (Field('id', FType.INT), Field('g', FType.INT, nullable=True)))


def inventory(tree):
    """Conta pelas páginas/slots, sem reproduzir a recorrência do builder/stats.

    Altura/perfil são contexto necessário para interpretar nós sem tags. Os
    contadores numéricos de páginas/entradas NÃO são usados como oráculo.
    """
    t, counts = tree._tree, Counter()
    auxiliary_starts, visited = [], set()

    def walk(block, level):
        assert block not in visited
        visited.add(block)
        counts[f'level_{level}_blocks'] += 1
        if level == t.meta.height:
            with t.bp.page(t.fid, block, t.leaf_type) as page:
                sp = SlottedPage(page.data)
                counts['leaf_blocks'] += 1
                for slot in range(sp.n_slots()):
                    raw = sp.get(slot)
                    assert raw is not None
                    counts['records'] += 1
                    if t.context.profile == 3:
                        _, _, start = tree._entries.decode(raw)
                        auxiliary_starts.append(start.block)
            return
        with t.bp.page(t.fid, block, PageType.INDEX) as page:
            node = _InternalPage(page.data, t.k)
            children = [node.child(i) for i in range(node.count + 1)]
        counts['internal_blocks'] += 1
        for child in children:
            walk(child, level + 1)

    if t.meta.root:
        walk(t.meta.root, 1)
    aux_seen = set()
    # Grupos compartilham páginas: contar cada página uma única vez e todos
    # os seus slots, sem usar n_references ou o contador de cada grupo.
    for block in auxiliary_starts:
        while block and block not in aux_seen:
            assert block not in visited
            aux_seen.add(block)
            with t.bp.page(t.fid, block, PageType.INDEX) as page:
                sp = SlottedPage(page.data)
                for slot in range(sp.n_slots()):
                    assert sp.get(slot) is not None
                    counts['references'] += 1
                block = sp.next
    result = dict(blocks=1 + len(visited) + len(aux_seen), records=counts['records'],
                  levels=max((int(k.split('_')[1]) for k in counts if k.startswith('level_')), default=0),
                  leaf_blocks=counts['leaf_blocks'], overflow_blocks=len(aux_seen), buckets=0,
                  meta_blocks=1, internal_blocks=counts['internal_blocks'], references=counts['references'])
    result.update((k, v) for k, v in counts.items() if k.startswith('level_'))
    return result


def assert_no_stats_io(tree):
    bp = tree._tree.bp
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    before = asdict(bp.stats), asdict(bp.fm.io)
    stats = tree.stats()
    assert (asdict(bp.stats), asdict(bp.fm.io)) == before
    assert bp.pinned() == 0
    assert all(type(v) is int for v in stats.values())
    return stats


@pytest.mark.parametrize('unique', [True, False])
@pytest.mark.parametrize('count', [0, 1, 3000])
def test_primary_stats_match_independent_count_and_reopen(bp, unique, count):
    spec = OrgSpec(Org.BTREE, 'id', unique)
    tree = BTreeFile.create(bp, 'tree', SCHEMA, spec)
    rows = [(i if unique else i // 7, i % 3) for i in range(count)]
    tree.bulk_load(rows)
    expected = inventory(tree)
    assert expected['records'] == count
    assert assert_no_stats_io(tree) == expected
    returned = tree.stats()
    returned['records'] = -1
    assert tree.stats() == expected  # dicionário independente do estado persistido.
    tree.close()
    with pytest.raises(RuntimeError):
        tree.stats()
    tree = BTreeFile.open(bp, 'tree', SCHEMA, spec)
    assert inventory(tree) == expected
    assert assert_no_stats_io(tree) == expected


@pytest.mark.parametrize('count', [0, 1, 2000])
def test_secondary_stats_distinguish_keys_and_rids(bp, count):
    data = HeapFile.create(bp, 'heap', SCHEMA, OrgSpec(Org.HEAP))
    data.bulk_load([(i, i % 3) for i in range(count)])
    spec = IndexSpec('tree', 'g', IndexKind.BTREE, False)
    tree = BTreeIndex.create(bp, 'index', spec, SCHEMA.get('g'), data)
    pairs = sorted((r[1], ptr) for ptr, r in data.scan())
    tree.bulk_load(pairs)
    expected = inventory(tree)
    assert expected['records'] == min(count, 3)
    assert expected['references'] == count
    assert assert_no_stats_io(tree) == expected
    tree.close()
    tree = BTreeIndex.open(bp, 'index', spec, SCHEMA.get('g'), data)
    assert assert_no_stats_io(tree) == inventory(tree)


@pytest.mark.parametrize('unique', [True, False])
def test_stats_multilevel_counts_real_nodes(bp, unique):
    schema = Schema('wide', (Field('id', FType.CHAR, 200), Field('value', FType.VARCHAR, 3000)))
    spec = OrgSpec(Org.BTREE, 'id', unique)
    tree = BTreeFile.create(bp, 'wide', schema, spec)
    tree.bulk_load((f'{i:05d}', 'x' * 3000) for i in range(442))
    # B4096/F21: 442 folhas ->22 internos (corrige21/1) ->2 ->1; altura4.
    expected = inventory(tree)
    assert [expected[f'level_{i}_blocks'] for i in range(1, 5)] == [1, 2, 22 if unique else 23, 442]
    assert assert_no_stats_io(tree) == expected
    tree.close()
    tree = BTreeFile.open(bp, 'wide', schema, spec)
    assert inventory(tree) == expected
    assert assert_no_stats_io(tree) == expected


def test_secondary_stats_multilevel_and_reopen(bp):
    schema = Schema('wide', (Field('id', FType.CHAR, 200),))
    data = HeapFile.create(bp, 'heap', schema, OrgSpec(Org.HEAP))
    data.bulk_load((f'{i:05d}',) for i in range(450) for _ in range(2))
    spec = IndexSpec('wide', 'id', IndexKind.BTREE, False)
    tree = BTreeIndex.create(bp, 'index', spec, schema.get('id'), data)
    tree.bulk_load(sorted((r[0], ptr) for ptr, r in data.scan()))
    expected = inventory(tree)
    # Entrada214 B com slot: 19/folha; 450 chaves ->24 folhas ->2 internos ->raiz.
    assert [expected[f'level_{i}_blocks'] for i in range(1, 4)] == [1, 2, 24]
    assert (expected['records'], expected['references'], expected['overflow_blocks']) == (450, 900, 3)
    assert assert_no_stats_io(tree) == expected
    tree.close()
    tree = BTreeIndex.open(bp, 'index', spec, schema.get('id'), data)
    assert inventory(tree) == expected
    assert assert_no_stats_io(tree) == expected


def test_stats_rejects_partial_or_incoherent_summary_without_io(bp):
    tree = BTreeFile.create(bp, 'tree', SCHEMA, OrgSpec(Org.BTREE, 'id', True))
    tree.bulk_load((i, 1) for i in range(3000))
    original = tree._tree.meta
    tree._tree.meta = replace(original, height=original.height + 1)
    with pytest.raises(ValueError, match='níveis'):
        tree.stats()
    tree._tree.meta = original
    page = bp.new_page(tree._tree.fid, PageType.INDEX)
    bp.unpin(page)
    with pytest.raises(ValueError, match='contagens'):
        tree.stats()


@pytest.mark.parametrize('unique', [True, False])
def test_catalog_create_bulk_analyze_index_close_reopen(tmp_path, unique):
    schema = Schema('cat_tree', (Field('id', FType.INT, unique=unique),
                               Field('g', FType.INT, nullable=True),
                               Field('value', FType.VARCHAR, 1000)))
    rows = [(i if unique else i % 4, None if i % 7 == 0 else i % 3, 'x' * (i % 1000))
            for i in range(400)]
    cfg = StorageConfig(str(tmp_path))
    spec = OrgSpec(Org.BTREE, 'id', unique)
    with Engine(cfg, BufferConfig()) as eng:
        table = eng.catalog.create_table(schema, spec)
        eng.catalog.load_table(schema.name, iter(rows))
        index = eng.catalog.create_index(IndexSpec(schema.name, 'g', IndexKind.BTREE, False))
        before_data, before_index = table.data.stats(), index.stats()
        assert table.stats().n_records == len(rows)
        assert table.stats().n_blocks == before_data['leaf_blocks']
        assert table.stats().bfr == len(rows) / before_data['leaf_blocks']
        assert before_index['records'] == 3
        assert before_index['references'] == sum(r[1] is not None for r in rows)
        assert inventory(table.data) == before_data
        assert inventory(index) == before_index
        assert Counter(rec for _, rec in table.data.scan()) == Counter(rows)
    with Engine(cfg, BufferConfig()) as eng:
        table = eng.catalog.table(schema.name)
        assert table.data.stats() == before_data
        assert table.indexes['g'].stats() == before_index
        assert table.stats().n_records == len(rows)
        assert Counter(rec for _, rec in table.data.scan()) == Counter(rows)
        eng.cold()
        snapshot = eng.snapshot()
        table.data.stats()
        table.indexes['g'].stats()
        assert eng.snapshot() == snapshot
