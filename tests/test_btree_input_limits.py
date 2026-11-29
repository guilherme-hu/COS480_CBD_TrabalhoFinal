"""Item14: limites públicos de entrada, sem redesenhar formatos D06/D07/D09."""
import pytest

from cbd.contracts import Field, FType, IndexKind, IndexSpec, Org, OrgSpec, RecordTooLarge, Schema
from cbd.files.btree_file import BTreeFile
from cbd.files.btree_index import BTreeIndex
from cbd.files.heap import HeapFile


@pytest.mark.parametrize('unique,record_limit', [(True, 4082), (False, 4078)])
def test_bulk_oversized_record_restores_empty_and_accepts_boundary(bp, unique, record_limit):
    schema = Schema('wide', (Field('id', FType.INT), Field('payload', FType.VARCHAR, 5000)))
    tree = BTreeFile.create(bp, 'wide', schema, OrgSpec(Org.BTREE, 'id', unique))
    # INT4 + comprimento VARCHAR2: limite inclui o prefixo de4 B só na NOT UNIQUE.
    boundary = (2, 'x' * (record_limit - 6))
    oversized = (2, boundary[1] + 'x')
    with pytest.raises(RecordTooLarge):
        tree.bulk_load([(1, 'anterior'), oversized])
    assert tree.stats()['records'] == 0
    assert list(tree.scan()) == []
    assert bp.fm.n_blocks(tree._tree.fid) == 1
    assert bp.pinned() == 0
    tree.bulk_load([boundary])
    found = list(tree.search(2))
    assert len(found) == 1 and found[0][1] == boundary
    assert tree.fetch(found[0][0]) == boundary


def test_secondary_oversized_entry_creates_no_file_or_io(bp):
    # Registro CHAR4080 cabe sozinho; entrada secundária K+10 não cabe em4082 B.
    schema = Schema('data', (Field('key', FType.CHAR, 4080),))
    data = HeapFile.create(bp, 'data', schema, OrgSpec(Org.HEAP))
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    with pytest.raises(RecordTooLarge, match='folha'):
        BTreeIndex.create(bp, 'too_wide', IndexSpec('data', 'key', IndexKind.BTREE, False),
                          schema.get('key'), data)
    assert not bp.fm.exists('too_wide')
    assert bp.fm.io.reads == bp.fm.io.writes == bp.stats.requests == 0
    assert bp.pinned() == 0


def test_primary_oversized_separator_creates_no_file_or_io(bp):
    # Uma entrada curta seria possível, mas K4090 não permite dois filhos no interno.
    schema = Schema('wide_key', (Field('key', FType.VARCHAR, 4090),))
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()
    with pytest.raises(RecordTooLarge, match='separador'):
        BTreeFile.create(bp, 'too_wide', schema, OrgSpec(Org.BTREE, 'key', True))
    assert not bp.fm.exists('too_wide')
    assert bp.fm.io.reads == bp.fm.io.writes == bp.stats.requests == 0
    assert bp.pinned() == 0


@pytest.mark.parametrize('unique,key_limit', [(True, 4086), (False, 4082)])
def test_primary_separator_exact_boundary_and_one_extra_byte(bp, unique, key_limit):
    schema = Schema('fits', (Field('key', FType.VARCHAR, key_limit),))
    spec = OrgSpec(Org.BTREE, 'key', unique)
    tree = BTreeFile.create(bp, 'fits', schema, spec)
    tree.bulk_load([('a',)])
    assert [r for _, r in tree.search('a')] == [('a',)]
    tree.close()
    too_wide = Schema('wide', (Field('key', FType.VARCHAR, key_limit + 1),))
    with pytest.raises(RecordTooLarge, match='separador'):
        BTreeFile.create(bp, 'wide', too_wide, spec)
    assert not bp.fm.exists('wide')
    assert bp.pinned() == 0


def test_secondary_entry_exact_boundary_and_one_extra_byte(bp):
    # K4072 + quantidade4 + RID6 =4082 B; slot4 + header10 completa4096.
    schema = Schema('data', (Field('key', FType.VARCHAR, 4072),))
    data = HeapFile.create(bp, 'data', schema, OrgSpec(Org.HEAP))
    data.bulk_load([('a',)])
    before = list(data.scan())
    spec = IndexSpec('data', 'key', IndexKind.BTREE, False)
    tree = BTreeIndex.create(bp, 'fits', spec, schema.get('key'), data)
    tree.bulk_load((row[0], ptr) for ptr, row in before)
    assert list(tree.search('a')) == [before[0][0]]
    tree.close()
    wider_schema = Schema('wider', (Field('key', FType.VARCHAR, 4073),))
    wider = HeapFile.create(bp, 'wider', wider_schema, OrgSpec(Org.HEAP))
    wider.bulk_load([('preservar',)])
    preserved = list(wider.scan())
    with pytest.raises(RecordTooLarge, match='folha'):
        BTreeIndex.create(bp, 'too_wide', IndexSpec('wider', 'key', IndexKind.BTREE, False),
                          wider_schema.get('key'), wider)
    assert not bp.fm.exists('too_wide')
    assert list(wider.scan()) == preserved
    assert list(data.scan()) == before
    assert bp.pinned() == 0
