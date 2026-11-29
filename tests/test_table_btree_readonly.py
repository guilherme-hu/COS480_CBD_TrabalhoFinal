"""#116: tabela com B+ (primária ou secundária) é só leitura depois da carga (D-P3-01).

Table e Catalog recusam insert/delete/reorganize e a carga incremental ANTES de tocar em qualquer
estrutura: sem a recusa antecipada, o hash secundário perdia a entrada e a B+ recusava depois (caso da issue).
Precisa da B+ do P3 (PR #113): sem ela, o arquivo é pulado.
"""
import pytest

pytest.importorskip("cbd.files.btree_file")

from cbd.contracts import Field, FType, IndexKind, IndexSpec, NotApplicable, Org, OrgSpec, Schema  # noqa: E402

S = Schema("t", (Field("id", FType.INT, unique=True), Field("g", FType.INT, nullable=True)))
ROWS = [(1, 10), (2, 20)]


def _state(t):
    """Registros do arquivo e o que cada índice devolve para cada chave da carga."""
    recs = sorted(r for _, r in t.data.scan())
    idx = {col: {k: sorted(map(str, i.search(k))) for k in (10, 20, 1, 2)} for col, i in t.indexes.items()}
    return recs, idx


def _refuses_without_io(eng, t, ptr):
    """As três alterações levantam NotApplicable sem I/O, sem pin e sem mudar dados ou índices."""
    before = _state(t)
    eng.cold()
    with pytest.raises(NotApplicable):
        t.delete(ptr)
    with pytest.raises(NotApplicable):
        t.insert((3, 30))
    with pytest.raises(NotApplicable):
        t.insert((4, None))                      # vale mesmo com a coluna indexada NULL
    with pytest.raises(NotApplicable):
        t.reorganize()
    snap = eng.snapshot()
    assert snap["io.reads"] == snap["io.writes"] == snap["bp.requests"] == 0
    assert eng.bp.pinned() == 0
    assert _state(t) == before


def test_caso_da_issue_btree_primaria_com_hash_secundario(eng):
    t = eng.catalog.create_table(S, OrgSpec(Org.BTREE, "id", True))
    eng.catalog.create_index(IndexSpec("t", "g", IndexKind.HASH, True))
    eng.catalog.load_table("t", ROWS)
    ptr, _ = next(t.data.search(1))
    _refuses_without_io(eng, t, ptr)
    assert sorted(r for _, r in t.data.scan()) == ROWS
    assert list(t.indexes["g"].search(10)) == [ptr]          # a referência de g=10 continua lá


@pytest.mark.parametrize("org", [Org.HEAP, Org.HASH])
@pytest.mark.parametrize("btree_first", [True, False])
def test_secundario_btree_em_qualquer_ordem(eng, org, btree_first):
    spec = OrgSpec(org) if org is Org.HEAP else OrgSpec(org, "id", True, {"buckets": 3})
    t = eng.catalog.create_table(S, spec)
    eng.catalog.load_table("t", ROWS)
    specs = [IndexSpec("t", "g", IndexKind.BTREE, False), IndexSpec("t", "id", IndexKind.HASH, True)]
    for s in specs if btree_first else specs[::-1]:
        eng.catalog.create_index(s)              # criar índice a partir dos dados continua valendo
    ptr = next(p for p, r in t.data.scan() if r == (1, 10))
    _refuses_without_io(eng, t, ptr)
    assert list(t.indexes["g"].search(10)) == [ptr] and list(t.indexes["id"].search(1)) == [ptr]


@pytest.mark.parametrize("recs", [[(3, 30)], []])
def test_carga_incremental_recusada_sem_consumir_a_entrada(eng, recs):
    eng.catalog.create_table(S, OrgSpec(Org.BTREE, "id", True))
    eng.catalog.load_table("t", ROWS)
    it = iter(recs)
    with pytest.raises(NotApplicable):
        eng.catalog.load_table("t", it, bulk=False)
    assert list(it) == recs                      # nada foi lido do iterável
    assert sorted(r for _, r in eng.catalog.table("t").data.scan()) == ROWS


def test_tabela_sem_btree_continua_alteravel(eng):
    t = eng.catalog.create_table(S, OrgSpec(Org.HEAP))
    eng.catalog.create_index(IndexSpec("t", "g", IndexKind.HASH, True))
    eng.catalog.load_table("t", ROWS, bulk=False)
    t.delete(t.insert((3, 30)))
    t.reorganize()
    assert sorted(r for _, r in t.data.scan()) == ROWS
