"""P3: formatos D09/D10 e construtor D11/D12 sobre P1/P2 reais.

Oráculos de ordem, bytes, ocupação e recursos; não aprovam API L05.
"""
from contextlib import contextmanager
from dataclasses import replace
import random

import pytest

from cbd.contracts import (BufferConfig, BufferFullError, DuplicateKey, Field, FType,
                           IndexKind, IndexSpec, NotApplicable, Org, OrgSpec, PageType, RID,
                           RecordTooLarge, Schema, StorageConfig)
from cbd.files.btree_file import BTreeFile
from cbd.files.btree_index import BTreeIndex
from cbd.files.btree_node import _InternalPage, _SecondaryEntries, _TreeMeta
from cbd.files.heap import HeapFile
from cbd.records.codec import encode_key
from cbd.records.slotted_page import SlottedPage
from cbd.storage.buffer_pool import BufferPool
from cbd.storage.file_manager import FileManager


SCHEMA = Schema('tree', (Field('id', FType.INT),))


@contextmanager
def small_pool(tmp_path, block_size=2048, frames=2):
    fm = FileManager(StorageConfig(str(tmp_path), block_size))
    bp = BufferPool(fm, BufferConfig(areas={p: frames for p in PageType}))
    try:
        yield bp
    finally:
        assert bp.pinned() == 0
        bp.flush_all()
        fm.close_all()


def raw_leaves(tree):
    t = tree._tree
    result = []
    block = t.meta.first_leaf
    while block:
        with t.bp.page(t.fid, block, t.leaf_type) as page:
            sp = SlottedPage(page.data)
            assert int.from_bytes(page.data[4:6], 'little') == 0  # holes
            rows = [bytes(sp.get(i)) for i in range(sp.n_slots())]
            result.append((block, rows))
            block = sp.next
    return result


def check_nodes(tree):
    """Percorrer todos os nós, conferir intervalos/mínimos e profundidade."""
    t, m = tree._tree, tree._tree.meta
    if not m.root:
        return
    fanout = _InternalPage(bytearray(t.bp.block_size), t.k).max_children
    seen = set()

    def visit(block, height, root=False):
        assert block not in seen
        seen.add(block)
        if height == 1:
            with t.bp.page(t.fid, block, t.leaf_type) as page:
                sp = SlottedPage(page.data)
                keys = [t.entries.order_key(sp.get(i)) for i in range(sp.n_slots())]
            assert keys and keys == sorted(keys) and len(keys) == len(set(keys))
            return keys[0], keys[-1]
        with t.bp.page(t.fid, block, PageType.INDEX) as page:
            n = _InternalPage(page.data, t.k)
            children = [n.child(i) for i in range(n.count + 1)]
            keys = [n.separator(i) for i in range(n.count)]
        assert (2 if root else (fanout + 1) // 2) <= len(children) <= fanout
        ranges = [visit(child, height - 1) for child in children]
        assert keys == [low for low, high in ranges[1:]]
        assert all(a[1] < b[0] for a, b in zip(ranges, ranges[1:]))
        return ranges[0][0], ranges[-1][1]

    visit(m.root, m.height, root=True)
    assert len(seen) == m.n_leaf_pages + m.n_internal_pages


@pytest.mark.parametrize('profile', [1, 2, 3])
def test_meta_exact_bytes_and_context(profile):
    m = _TreeMeta(profile, 2, 2, 8)
    expected = b'BPT1' + bytes([profile]) + b'\x02\x00\x02\x08\x00' + bytes(22)
    if profile == 3:
        expected += bytes(8)
    assert m.encode() == expected
    assert len(expected) == (40 if profile == 3 else 32)
    assert _TreeMeta.decode(expected, m) == m
    for offset in (0, 4, 5, 7, 8):
        bad = bytearray(expected)
        bad[offset] ^= 0x40
        with pytest.raises(ValueError):
            _TreeMeta.decode(bad, m)
    with pytest.raises(ValueError):
        replace(m, root=2).encode()
    with pytest.raises(ValueError):
        replace(m, n_leaf_entries=2**32).encode()


def test_secondary_entry_bytes_and_group_counter():
    entries = _SecondaryEntries(Field('id', FType.INT))
    key = encode_key(entries.field, 7)
    raw = entries.encode(key, 900, RID(12, 17))
    assert raw == key + b'\x84\x03\x00\x00\x0c\x00\x00\x00\x11\x00'
    assert entries.decode(raw) == (key, 900, RID(12, 17))
    for count in (0, 2**32):
        with pytest.raises(ValueError):
            entries.encode(key, count, RID(12, 17))


@pytest.mark.parametrize('unique', [True, False])
def test_primary_bulk_scan_reopen_and_physical_layout(bp, unique):
    spec = OrgSpec(Org.BTREE, 'id', unique)
    tree = BTreeFile.create(bp, 'tree', SCHEMA, spec)
    assert tree.height == 0 and list(tree.scan()) == []
    assert bp.fm.n_blocks(tree._tree.fid) == 1
    rows = [(i if unique else i // 7,) for i in range(2500)]
    tree.bulk_load(iter(rows))
    found = list(tree.scan())
    assert [rec for ptr, rec in found] == rows
    assert len(set(ptr for ptr, rec in found)) == len(rows)
    assert tree._tree.meta.n_leaf_entries == len(rows)
    leaves = raw_leaves(tree)
    assert len(leaves) == tree._tree.meta.n_leaf_pages
    max_count = 510 if unique else 340  # (4096-10)//(record4+ID0/4+slot4)
    assert all((max_count + 1)//2 <= len(raw) <= max_count for _, raw in leaves)
    if not unique:
        ids = [int.from_bytes(raw[:4], 'big') for _, raws in leaves for raw in raws]
        assert ids == list(range(1, len(rows) + 1))
    check_nodes(tree)
    tree.close()
    tree.close()
    tree = BTreeFile.open(bp, 'tree', SCHEMA, spec)
    assert list(tree.scan()) == found
    check_nodes(tree)
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    assert list(tree.scan()) == found
    # Scan começa na first_leaf persistida: L folhas, nenhum meta/interno.
    assert bp.fm.io.reads == len(leaves)
    assert bp.pinned() == 0
    tree.close()


@pytest.mark.parametrize('unique', [True, False])
def test_primary_variable_tail_correction(bp, unique):
    schema = Schema('variable', (Field('id', FType.INT), Field('text', FType.VARCHAR, 1000)))
    tree = BTreeFile.create(bp, 'variable', schema, OrgSpec(Org.BTREE, 'id', unique))
    rows = [(i if unique else 7, 'x' * 1000) for i in range(5)]
    tree.bulk_load(rows)
    assert [len(raw) for _, raw in raw_leaves(tree)] == [3, 2]
    assert [rec for _, rec in tree.scan()] == rows
    check_nodes(tree)


def test_deep_tree_minima_tail_repair_and_two_pins(tmp_path, monkeypatch):
    with small_pool(tmp_path) as bp:
        peak = 0
        for name in ('pin', 'new_page'):
            original = getattr(bp, name)
            def tracked(*args, _original=original, **kwargs):
                nonlocal peak
                result = _original(*args, **kwargs)
                peak = max(peak, bp.pinned())
                assert bp.pinned() <= 2
                return result
            monkeypatch.setattr(bp, name, tracked)
        schema = Schema('deep', (Field('k', FType.CHAR, 200), Field('v', FType.VARCHAR, 1000)))
        tree = BTreeFile.create(bp, 'deep', schema, OrgSpec(Org.BTREE, 'k', True))
        rows = [(f'{i:05d}', 'v' * 1000) for i in range(342)]
        tree.bulk_load(rows)
        assert tree.height == 4  # 342 folhas; F=11 ->32 internos (cauda11/1 corrigida) ->3 ->1.
        assert [rec for _, rec in tree.scan()] == rows
        check_nodes(tree)
        assert peak == 2
        assert bp.pinned() == 0
        tree.close()
        tree = BTreeFile.open(bp, 'deep', schema, OrgSpec(Org.BTREE, 'k', True))
        check_nodes(tree)


@pytest.mark.parametrize('bad,error', [([(1,), (1,)], DuplicateKey), ([(2,), (1,)], ValueError)])
def test_failed_load_restores_empty_and_can_retry(bp, bad, error):
    tree = BTreeFile.create(bp, 'failure', SCHEMA, OrgSpec(Org.BTREE, 'id', True))
    old_fid = tree._tree.fid
    with pytest.raises(error):
        tree.bulk_load(bad)
    assert tree._tree.fid != old_fid
    assert bp.pinned() == 0 and tree.height == 0
    assert bp.fm.n_blocks(tree._tree.fid) == 1
    assert list(tree.scan()) == []
    tree.bulk_load([(1,), (2,)])
    before = list(tree.scan())
    with pytest.raises(ValueError, match='vazia'):
        tree.bulk_load([(3,)])
    assert list(tree.scan()) == before


def test_input_exception_and_cleanup_failure_invalidates_object(bp, monkeypatch):
    tree = BTreeFile.create(bp, 'broken', SCHEMA, OrgSpec(Org.BTREE, 'id', True))
    def bad_rows():
        yield (1,)
        raise RuntimeError('source failed')
    def no_delete(fid):
        raise OSError('cleanup failed')
    monkeypatch.setattr(bp.fm, 'delete', no_delete)
    with pytest.raises(RuntimeError, match='source failed') as error:
        tree.bulk_load(bad_rows())
    assert isinstance(error.value.__cause__, OSError)
    assert any('objeto inválido' in s for s in error.value.__notes__)
    with pytest.raises(RuntimeError, match='inválido'):
        next(tree.scan())
    assert bp.pinned() == 0


def test_scan_abandonment_releases_page(bp):
    tree = BTreeFile.create(bp, 'stop', SCHEMA, OrgSpec(Org.BTREE, 'id', True))
    tree.bulk_load([(1,), (2,)])
    cursor = tree.scan()
    assert next(cursor)[1] == (1,)
    assert bp.pinned() == 1
    cursor.close()
    assert bp.pinned() == 0


def test_insufficient_area_refuses_before_consuming_input(tmp_path):
    with small_pool(tmp_path, frames=1) as bp:
        tree = BTreeFile.create(bp, 'small', SCHEMA, OrgSpec(Org.BTREE, 'id', True))
        def forbidden():
            raise AssertionError('não consumir entrada')
            yield
        with pytest.raises(BufferFullError):
            tree.bulk_load(forbidden())
        assert bp.fm.n_blocks(tree._tree.fid) == 1


def test_secondary_shared_aux_pages_and_exact_stop(bp):
    data = HeapFile.create(bp, 'heap', SCHEMA, OrgSpec(Org.HEAP))
    rows = [(7,)] * 1000 + [(8,)] * 5 + [(9,)] * 800
    data.bulk_load(rows)
    pairs = [(r[0], ptr) for ptr, r in data.scan()]
    spec = IndexSpec('tree', 'id', IndexKind.BTREE, False)
    idx = BTreeIndex.create(bp, 'index', spec, SCHEMA.get('id'), data)
    idx.bulk_load(iter(pairs))
    m = idx._tree.meta
    assert (m.n_leaf_entries, m.n_references, m.n_aux_pages) == (3, 1805, 5)
    groups = [idx._entries.decode(raw) for _, raws in raw_leaves(idx) for raw in raws]
    assert [g[0] for g in groups] == [encode_key(SCHEMA.get('id'), k) for k in (7, 8, 9)]
    assert [g[1] for g in groups] == [1000, 5, 800]
    assert groups[1][2].slot != 0  # grupo começa no meio de auxiliar compartilhada.
    for group, key in zip(groups, (7, 8, 9)):
        assert list(idx._read_group(group[1], group[2])) == [ptr for k, ptr in pairs if k == key]
    # A parada do grupo8 não vaza RIDs do9, mesmo compartilhando página.
    assert groups[1][2].block == groups[2][2].block
    check_nodes(idx)
    idx.close()
    idx = BTreeIndex.open(bp, 'index', spec, SCHEMA.get('id'), data)
    assert idx._tree.meta == m
    assert list(idx._read_group(groups[0][1], groups[0][2])) == [ptr for k, ptr in pairs if k == 7]
    cursor = idx._read_group(groups[0][1], groups[0][2])
    next(cursor)
    cursor.close()
    assert bp.pinned() == 0


def test_secondary_many_distinct_keys_tail_and_interleaving(tmp_path):
    with small_pool(tmp_path) as bp:
        data = HeapFile.create(bp, 'heap', SCHEMA, OrgSpec(Org.HEAP))
        rows = [(i,) for i in range(450)]
        data.bulk_load(rows)
        pairs = [(r[0], ptr) for ptr, r in data.scan()]
        idx = BTreeIndex.create(bp, 'index', IndexSpec('tree', 'id', IndexKind.BTREE, False),
                               SCHEMA.get('id'), data)
        idx.bulk_load(pairs)
        leaves = raw_leaves(idx)
        # B2048, K4 -> C_s113; 450 ->113,113,113,111 (todas >=57).
        assert [len(raw) for _, raw in leaves] == [113, 113, 113, 111]
        assert any(b - a > 1 for (a, _), (b, _) in zip(leaves, leaves[1:]))
        assert idx._tree.meta.n_aux_pages == 3  # C_aux203 por página de 2KiB.
        check_nodes(idx)
        for _, raws in leaves:
            for raw in raws:
                key, count, start = idx._entries.decode(raw)
                ptrs = list(idx._read_group(count, start))
                assert len(ptrs) == 1
                assert data.fetch(ptrs[0])[0] == int.from_bytes(key, 'big') - 2**31


def test_secondary_fixed_tail_rebalances_and_failed_input_cleans(bp):
    data = HeapFile.create(bp, 'heap', SCHEMA, OrgSpec(Org.HEAP))
    data.bulk_load([(i,) for i in range(228)])
    pairs = [(r[0], ptr) for ptr, r in data.scan()]
    idx = BTreeIndex.create(bp, 'index', IndexSpec('tree', 'id', IndexKind.BTREE, False),
                           SCHEMA.get('id'), data)
    with pytest.raises(ValueError, match='ordenados'):
        idx.bulk_load(list(reversed(pairs)))
    assert idx._tree.meta.height == 0 and bp.fm.n_blocks(idx._tree.fid) == 1
    assert len(list(data.scan())) == 228
    idx.bulk_load(pairs)
    assert [len(raw) for _, raw in raw_leaves(idx)] == [114, 114]  # 227/1 ->114/114.
    check_nodes(idx)


def test_wrong_context_and_corrupt_meta_close_descriptors(bp):
    spec = OrgSpec(Org.BTREE, 'id', True)
    tree = BTreeFile.create(bp, 'meta', SCHEMA, spec)
    tree.close()
    with pytest.raises(ValueError, match='incompatível'):
        BTreeFile.open(bp, 'meta', SCHEMA, replace(spec, unique=False))
    tree = BTreeFile.open(bp, 'meta', SCHEMA, spec)
    with bp.page(tree._tree.fid, 1, PageType.INDEX) as page:
        page.data[0:4] = b'BAD!'
        page.mark_dirty()
    tree.close()
    with pytest.raises(ValueError):
        BTreeFile.open(bp, 'meta', SCHEMA, spec)
    assert bp.pinned() == 0


def test_rejected_open_preserves_existing_valid_tree(bp):
    spec = OrgSpec(Org.BTREE, 'id', True)
    tree = BTreeFile.create(bp, 'shared_open', SCHEMA, spec)
    tree.bulk_load([(1,), (2,)])
    with pytest.raises(ValueError, match='incompatível'):
        BTreeFile.open(bp, 'shared_open', SCHEMA, replace(spec, unique=False))
    assert bp.fm.is_open(tree._tree.fid)
    assert [rec for _, rec in tree.scan()] == [(1,), (2,)]
    assert tree.height == 1
    assert bp.pinned() == 0


@pytest.mark.parametrize('operation,args', [('insert', ((3,),)), ('delete', (RID(2, 0),)),
                                          ('reorganize', ())])
def test_primary_maintenance_is_rejected_without_io_or_changes(bp, operation, args):
    tree = BTreeFile.create(bp, 'readonly', SCHEMA, OrgSpec(Org.BTREE, 'id', True))
    tree.bulk_load([(1,), (2,)])
    before = list(tree.scan())
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    with pytest.raises(NotApplicable, match='somente leitura'):
        getattr(tree, operation)(*args)
    assert bp.fm.io.reads == bp.fm.io.writes == bp.stats.requests == 0
    assert list(tree.scan()) == before


@pytest.mark.parametrize('operation', ['insert', 'delete'])
def test_secondary_maintenance_is_rejected_without_io(bp, operation):
    data = HeapFile.create(bp, 'heap', SCHEMA, OrgSpec(Org.HEAP))
    idx = BTreeIndex.create(bp, 'index', IndexSpec('tree', 'id', IndexKind.BTREE, False),
                           SCHEMA.get('id'), data)
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    with pytest.raises(NotApplicable, match='somente leitura'):
        getattr(idx, operation)(7, RID(2, 0))
    assert bp.fm.io.reads == bp.fm.io.writes == bp.stats.requests == 0
    assert idx._tree.meta.n_leaf_entries == 0


@pytest.mark.stress
def test_random_bulk_variable_records_and_secondary_groups(tmp_path):
    rng = random.Random(120926)
    # Blocos pequenos são casos de teste, não nova variante experimental.
    with small_pool(tmp_path, block_size=128) as bp:
        schema = Schema('random', (Field('id', FType.INT), Field('v', FType.VARCHAR, 70)))
        for case in range(12):
            unique = case % 2 == 0
            tree = BTreeFile.create(bp, f'random{case}', schema, OrgSpec(Org.BTREE, 'id', unique))
            rows = [(i if unique else rng.randrange(13), 'x' * rng.randrange(71))
                    for i in range(rng.randrange(1, 180))]
            rows.sort(key=lambda r: r[0])
            tree.bulk_load(iter(rows))
            assert [rec for _, rec in tree.scan()] == rows
            check_nodes(tree)
            tree.close()
            tree = BTreeFile.open(bp, f'random{case}', schema, OrgSpec(Org.BTREE, 'id', unique))
            assert [rec for _, rec in tree.scan()] == rows
            tree.close()
        # D08: teste do arquivo real de índice com codec/RIDs; sem heap minúsculo.
        # Os testes acima usam heap real para a integração com P2.
        class Source:
            schema = SCHEMA
            ptr_size = 6
            encode_ptr = staticmethod(lambda p: int(p.block).to_bytes(4, 'little') +
                                                int(p.slot).to_bytes(2, 'little'))
            decode_ptr = staticmethod(lambda b: RID(int.from_bytes(b[:4], 'little'),
                                                    int.from_bytes(b[4:], 'little')))
        pairs = sorted((rng.randrange(50), RID(i + 2, 0)) for i in range(600))
        spec = IndexSpec('tree', 'id', IndexKind.BTREE, False)
        idx = BTreeIndex.create(bp, 'random_index', spec, SCHEMA.get('id'), Source())
        idx.bulk_load(iter(pairs))
        check_nodes(idx)
        groups = [idx._entries.decode(raw) for _, raws in raw_leaves(idx) for raw in raws]
        for key, count, start in groups:
            value = int.from_bytes(key, 'big') - 2**31
            assert list(idx._read_group(count, start)) == [ptr for k, ptr in pairs if k == value]
        idx.close()
        idx = BTreeIndex.open(bp, 'random_index', spec, SCHEMA.get('id'), Source())
        check_nodes(idx)
        assert idx._tree.meta.n_references == len(pairs)
