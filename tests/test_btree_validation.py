"""Issues #51/#56/#57: estrutura independente, custos frios e estresse bulk.

Os oráculos podem materializar os dados de teste; não são operadores medidos.
Toda inspeção física passa por P1 e fica fora das janelas de custo.
"""
from collections import Counter
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sys

import pytest

from cbd.contracts import (BufferConfig, Field, FType, IndexKind, IndexSpec, Org,
                           OrgSpec, PageType, Schema, StorageConfig)
from cbd.files.btree_file import BTreeFile
from cbd.files.btree_index import BTreeIndex
from cbd.files.btree_node import _InternalPage
from cbd.files.heap import HeapFile
from cbd.records.slotted_page import SlottedPage
from cbd.storage.buffer_pool import BufferPool
from cbd.storage.file_manager import FileManager


@contextmanager
def pool_at(path, frames=2):
    fm = FileManager(StorageConfig(str(path), 4096))
    bp = BufferPool(fm, BufferConfig(areas={p: frames for p in PageType}))
    try:
        yield bp
    finally:
        assert bp.pinned() == 0
        bp.flush_all()
        fm.close_all()


def audit(tree):
    """Descobre folhas por next e profundidade por filhos, sem usar meta.height.

    Confere ordem/intervalos/separadores e mínimos D11, além dos totais.
    O conjunto de folhas identifica seu formato sem usar a altura como oráculo.
    """
    t = tree._tree
    leaves, counts, block = {}, Counter(), t.meta.first_leaf
    if t.context.profile == 3:
        capacity = (t.bp.block_size - 10) // (tree._entries.size + 4)
    else:
        extra = 0 if tree.spec.unique else 4
        largest = min(tree._entries.codec.max_size + extra,
                      SlottedPage.max_record(t.bp.block_size))
        capacity = (t.bp.block_size - 10) // (largest + 4)
    minimum = (capacity + 1) // 2
    while block:
        assert block not in leaves
        with t.bp.page(t.fid, block, t.leaf_type) as page:
            sp = SlottedPage(page.data)
            keys = [t.entries.order_key(sp.get(i)) for i in range(sp.n_slots())]
            assert keys and keys == sorted(set(keys))
            leaves[block] = keys
            block = sp.next
    if not leaves:
        assert t.meta.root == 0
        assert tree.stats()['levels'] == 0
        return dict(height=0, leaves=0, internals=0)
    if len(leaves) > 1:
        assert all(len(keys) >= minimum for keys in leaves.values())
    ordered_leaves, visited, depths = [], set(), set()
    fanout = 1 + (t.bp.block_size - 6) // (t.k + 4)

    def visit(block, depth):
        assert block not in visited
        visited.add(block)
        counts[depth] += 1
        if block in leaves:
            ordered_leaves.append(block)
            depths.add(depth)
            return leaves[block][0], leaves[block][-1]
        with t.bp.page(t.fid, block, PageType.INDEX) as page:
            node = _InternalPage(page.data, t.k)
            children = [node.child(i) for i in range(node.count + 1)]
            separators = [node.separator(i) for i in range(node.count)]
        assert (2 if depth == 1 else (fanout + 1) // 2) <= len(children) <= fanout
        ranges = [visit(child, depth + 1) for child in children]
        assert separators == [low for low, _ in ranges[1:]]
        assert all(left[1] < right[0] for left, right in zip(ranges, ranges[1:]))
        return ranges[0][0], ranges[-1][1]

    visit(t.meta.root, 1)
    assert ordered_leaves == list(leaves)
    assert len(depths) == 1
    height = depths.pop()
    # Só após a inspeção independente: conferir resumo persistido e D11 denso.
    expected = [len(leaves)]
    while expected[-1] > 1:
        expected.append((expected[-1] + fanout - 1) // fanout)
    assert [counts[i] for i in range(height, 0, -1)] == expected
    assert height == t.meta.height == tree.stats()['levels'] == len(expected)
    assert len(leaves) == t.meta.n_leaf_pages
    assert len(visited) - len(leaves) == t.meta.n_internal_pages
    assert t.bp.pinned() == 0
    return dict(height=height, leaves=len(leaves), internals=len(visited) - len(leaves))


@pytest.mark.parametrize('profile', ['unique', 'nonunique', 'secondary'])
@pytest.mark.parametrize('count', [0, 1, 1600])
def test_three_profiles_empty_single_and_multilevel(tmp_path, profile, count):
    schema = Schema('wide', (Field('key', FType.CHAR, 200), Field('v', FType.VARCHAR, 500)))
    with pool_at(tmp_path) as bp:
        rows = [(f'{i if profile == "unique" else i // 2:05d}', 'v' * (i % 501))
                for i in range(count)]
        if profile == 'secondary':
            data = HeapFile.create(bp, 'data', schema, OrgSpec(Org.HEAP))
            data.bulk_load(rows)
            pairs = sorted((r[0], ptr) for ptr, r in data.scan())
            spec = IndexSpec('idx', 'key', IndexKind.BTREE, False)
            tree = BTreeIndex.create(bp, 'tree', spec, schema.get('key'), data)
            tree.bulk_load(pairs)
        else:
            spec = OrgSpec(Org.BTREE, 'key', profile == 'unique')
            tree = BTreeFile.create(bp, 'tree', schema, spec)
            tree.bulk_load(rows)
        for reopen in (False, True):
            if reopen:
                tree.close()
                tree = (BTreeIndex.open(bp, 'tree', spec, schema.get('key'), data)
                        if profile == 'secondary' else BTreeFile.open(bp, 'tree', schema, spec))
            info = audit(tree)
            assert info['height'] == (0 if count == 0 else 1 if count == 1 else 3)
            if profile == 'secondary':
                assert list(tree.range(None, None)) == pairs
            else:
                assert [r for _, r in tree.scan()] == rows
        tree.close()


def test_secondary_unsorted_restores_empty_and_retry_preserves_data(bp):
    schema = Schema('data', (Field('key', FType.INT),))
    data = HeapFile.create(bp, 'data', schema, OrgSpec(Org.HEAP))
    data.bulk_load([(1,), (2,), (3,)])
    before = list(data.scan())
    pairs = [(r[0], ptr) for ptr, r in before]
    spec = IndexSpec('idx', 'key', IndexKind.BTREE, False)
    tree = BTreeIndex.create(bp, 'tree', spec, schema.get('key'), data)
    with pytest.raises(ValueError, match='ordenados'):
        tree.bulk_load(reversed(pairs))
    assert tree.stats()['levels'] == 0 and bp.fm.n_blocks(tree._tree.fid) == 1
    assert bp.pinned() == 0 and list(data.scan()) == before
    tree.bulk_load(pairs)
    assert list(tree.range(None, None)) == pairs


def measured(bp, operation, expected_reads):
    # Abertura, carga, inspeção e flush ficam fora da janela. clear faz flush.
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    answer = operation()
    assert bp.fm.io.reads == expected_reads
    assert bp.fm.io.writes == 0
    assert bp.pinned() == 0
    return answer


def test_secondary_index_cost_separate_from_primary_fetch(bp):
    schema = Schema('data', (Field('key', FType.INT), Field('v', FType.CHAR, 1000)))
    data = HeapFile.create(bp, 'data', schema, OrgSpec(Org.HEAP))
    rows = [(7, str(i)) for i in range(1000)]
    data.bulk_load(rows)
    pairs = [(7, ptr) for ptr, _ in data.scan()]
    spec = IndexSpec('idx', 'key', IndexKind.BTREE, False)
    index = BTreeIndex.create(bp, 'index', spec, schema.get('key'), data)
    index.bulk_load(pairs)
    # Uma chave: raiz-folha. RID6 + slot4, header10 ->408 RIDs/auxiliar.
    # 1000 RIDs ->3 auxiliares: busca no índice custa1+3=4, não1000 fetches.
    ptrs = measured(bp, lambda: list(index.search(7)), 4)
    assert ptrs == [ptr for _, ptr in pairs]
    # Recuperação dos dados é outra operação. RID físico ->uma página de dados.
    assert measured(bp, lambda: data.fetch(ptrs[0]), 1) == rows[0]
    assert measured(bp, lambda: list(index.range(None, None)), 4) == pairs


@pytest.mark.stress
@pytest.mark.parametrize('profile', ['unique', 'nonunique', 'secondary'])
def test_large_seeded_bulk_queries_and_reopen(tmp_path, profile):
    seed, count = 29005157, 12000
    rng = random.Random(seed)
    schema = Schema('stress', (Field('key', FType.CHAR, 200), Field('id', FType.INT),
                               Field('v', FType.VARCHAR, 700)))
    # Duplicatas com skew: grupo0 tem5000 RIDs e atravessa várias auxiliares.
    rows = [(f'{i if profile == "unique" else 0 if i < 5000 else 1 + i % 2100:05d}',
             i, 'x' * rng.randrange(701)) for i in range(count)]
    rng.shuffle(rows)
    rows.sort(key=lambda r: r[0])
    with pool_at(tmp_path) as bp:
        if profile == 'secondary':
            data = HeapFile.create(bp, 'data', schema, OrgSpec(Org.HEAP))
            data.bulk_load(rows)
            pairs = sorted((r[0], ptr) for ptr, r in data.scan())
            originals = {ptr: r for ptr, r in data.scan()}
            spec = IndexSpec('idx', 'key', IndexKind.BTREE, False)
            tree = BTreeIndex.create(bp, 'tree', spec, schema.get('key'), data)
            tree.bulk_load(iter(pairs))
        else:
            spec = OrgSpec(Org.BTREE, 'key', profile == 'unique')
            tree = BTreeFile.create(bp, 'tree', schema, spec)
            tree.bulk_load(iter(rows))
        for reopen in (False, True):
            if reopen:
                tree.close()
                if profile == 'secondary':
                    data.close()
                    data = HeapFile.open(bp, 'data', schema, OrgSpec(Org.HEAP))
                    tree = BTreeIndex.open(bp, 'tree', spec, schema.get('key'), data)
                else:
                    tree = BTreeFile.open(bp, 'tree', schema, spec)
            info = audit(tree)
            assert info['height'] >= 3
            if profile == 'secondary':
                actual = list(tree.range(None, None))
                assert actual == pairs
                assert Counter(data.fetch(ptr) for _, ptr in actual) == Counter(rows)
                assert len(list(tree.search('00000'))) == 5000
                assert originals == {ptr: data.fetch(ptr) for _, ptr in actual}
            else:
                actual = list(tree.scan())
                assert [r for _, r in actual] == rows
                if not reopen:
                    stable = actual
                else:
                    assert actual == stable
                for ptr, record in actual[::137]:
                    assert tree.fetch(ptr) == record
            for key in ('00000', '00001', '00137', '02100', '11999', '99999'):
                if profile == 'secondary':
                    assert list(tree.search(key)) == [p for k, p in pairs if k == key]
                else:
                    assert [r for _, r in tree.search(key)] == [r for r in rows if r[0] == key]
            for li, ui in ((False, False), (True, True)):
                lo, hi = '00000', '00137'
                if profile == 'secondary':
                    expected = [(k, p) for k, p in pairs if
                                (k > lo or li and k == lo) and (k < hi or ui and k == hi)]
                    assert list(tree.range(lo, hi, li, ui)) == expected
                else:
                    expected = [r for r in rows if
                                (r[0] > lo or li and r[0] == lo) and
                                (r[0] < hi or ui and r[0] == hi)]
                    assert [r for _, r in tree.range(lo, hi, li, ui)] == expected
            assert bp.pinned() == 0
        print(json.dumps(dict(profile=profile, seed=seed, records=count, **info), sort_keys=True))
        tree.close()


def raw_file_class(monkeypatch):
    """Carrega snapshots imutáveis com nomes canônicos; restaura todos os módulos."""
    raw = Path(__file__).resolve().parents[1] / 'ai' / 'P3' / 'raw'
    paths = [raw / f'btree_{part}_v2.py' for part in ('node', 'core', 'file')]
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
    with monkeypatch.context() as patch:
        for part, path in zip(('node', 'core', 'file'), paths):
            name = f'cbd.files.btree_{part}'
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            patch.setitem(sys.modules, name, module)
            spec.loader.exec_module(module)
        cls = module.BTreeFile
    assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths] == before
    return cls


@pytest.mark.stress
def test_raw_v2_vs_current_rejected_open_stress(tmp_path, monkeypatch):
    schema = Schema('open', (Field('id', FType.INT), Field('v', FType.VARCHAR, 100)))
    rows = [(i, 'v' * (i % 101)) for i in range(3000)]
    good, incompatible = OrgSpec(Org.BTREE, 'id', True), OrgSpec(Org.BTREE, 'id', False)
    results = {}
    for label, cls in [('raw_v2', raw_file_class(monkeypatch)), ('current', BTreeFile)]:
        with pool_at(tmp_path / label) as bp:
            tree = cls.create(bp, 'tree', schema, good)
            tree.bulk_load(iter(rows))
            assert [r for _, r in tree.scan()] == rows
            completed = 0
            for _ in range(100):
                with pytest.raises(ValueError):
                    cls.open(bp, 'tree', schema, incompatible)
                if not bp.fm.is_open(tree._tree.fid):
                    break
                assert [r for _, r in tree.scan()] == rows
                assert bp.pinned() == 0
                tree.close()
                tree = cls.open(bp, 'tree', schema, good)
                completed += 1
            results[label] = dict(completed=completed, pinned=bp.pinned())
            if label == 'current':
                tree.close()
    assert results == {'raw_v2': {'completed': 0, 'pinned': 0},
                       'current': {'completed': 100, 'pinned': 0}}
    print(json.dumps(results, sort_keys=True))
