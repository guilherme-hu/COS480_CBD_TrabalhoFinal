"""Caminhos B+ N1. O adaptador P4 é real, os cursores da árvore são dublês."""

from collections import Counter
from types import SimpleNamespace

import pytest

from cbd.contracts import FType, Field, IndexKind, JoinSide, Org, OrgSpec, Path, Schema
from cbd.exec.sort_merge import sort_merge_join, sort_merge_join_cost


def _ordered_side(name, rows, unique, pins, secondary=False):
    schema = Schema(name, (Field("k", FType.INT, unique=unique, nullable=True),
                           Field("value", FType.INT)))

    def iter_indexed():
        pins.append(name)
        try:
            yield from enumerate(rows)
        finally:
            pins.remove(name)

    def data_range(lo, hi):
        assert lo is hi is None
        return iter_indexed()

    def index_range(lo, hi):
        assert lo is hi is None
        for pos, row in iter_indexed():
            yield row[0], pos

    def unexpected_scan():
        pytest.fail("Um caminho B+ ordenado não deve varrer o arquivo")

    data = SimpleNamespace(spec=OrgSpec(Org.HEAP if secondary else Org.BTREE, "k"),
                           range=data_range, fetch=rows.__getitem__, height=2, scan=unexpected_scan)
    index = SimpleNamespace(spec=SimpleNamespace(kind=IndexKind.BTREE), range=index_range,
                            stats=lambda: {"levels": 2, "leaf_blocks": 2, "overflow_blocks": 1})
    table = SimpleNamespace(name=name, schema=schema, data=data,
                            stats=lambda: SimpleNamespace(n_blocks=2, n_records=len(rows)),
                            indexes={"k": index} if secondary else {})
    return JoinSide(table, "k", Path.SECONDARY if secondary else Path.PRIMARY)


@pytest.mark.parametrize("secondary", [False, True])
def test_smj_btree_no_sort(secondary):
    # Eng não fornece WORK/catálogo: qualquer tentativa de sort falha.
    eng = SimpleNamespace(M=3)
    pins = []
    rr, ss = [(1, 10), (2, 20), (8, 80)], [(1, 100), (1, 101), (3, 300), (8, 800), (None, 0)]
    r = _ordered_side("r", rr, True, pins)
    s = _ordered_side("s", ss, False, pins, secondary=secondary)
    info = {}
    assert Counter(sort_merge_join(eng, r, s, info)) == Counter({
        (1, 10, 1, 100): 1, (1, 10, 1, 101): 1, (8, 80, 8, 800): 1,
    })
    assert info["variant"] == "ordered"
    assert not info["sorted_r"] and not info["sorted_s"]
    assert info["index_used"]
    assert not pins
    # D-P5-17: leitura completa da B+ só visita folhas. r: 2 folhas. s primário:
    # 2 folhas; s secundário: 2 folhas + 1 auxiliar + 5 ponteiros × fetch 1 do heap.
    assert sort_merge_join_cost(eng, r, s).reads == 2 + (8 if secondary else 2)


def test_smj_close_ordered_cursor():
    pins = []
    eng = SimpleNamespace(M=3)
    rows = [(1, 10), (2, 20)]
    r = _ordered_side("r", rows, True, pins)
    s = _ordered_side("s", rows, False, pins, secondary=True)
    query = sort_merge_join(eng, r, s)
    assert next(query) == (1, 10, 1, 10)
    assert pins == ["r", "s"]
    query.close()
    assert not pins



def _cost_side(name, unique, *, secondary=False, data_org=Org.HEAP, data_pages=None,
               internal=0, leaves=3, aux=1, refs=None, n_records=0):
    # Só metadados: _input_cost não lê registros. data_pages=None: dublê sem stats.
    schema = Schema(name, (Field("k", FType.INT, unique=unique, nullable=True),))
    data = SimpleNamespace(spec=OrgSpec(data_org if secondary else Org.BTREE, "k"), height=2)
    if data_pages is not None:
        # Heap/hash: blocos = dados + 1 meta. B+: folhas + internos + 1 meta.
        data.stats = lambda: {"blocks": data_pages + internal + 1, "meta_blocks": 1,
                              "leaf_blocks": data_pages}
    index_stats = {"levels": 2, "leaf_blocks": leaves, "overflow_blocks": aux}
    if refs is not None:
        index_stats["references"] = refs
    index = SimpleNamespace(spec=SimpleNamespace(kind=IndexKind.BTREE), stats=lambda: index_stats)
    table = SimpleNamespace(name=name, schema=schema, data=data,
                            stats=lambda: SimpleNamespace(n_blocks=leaves, n_records=n_records),
                            indexes={"k": index} if secondary else {})
    return JoinSide(table, "k", Path.SECONDARY if secondary else Path.PRIMARY)


@pytest.mark.parametrize("refs,data_org,pages,internal,fetches", [
    # Área DATA de 128 quadros; 1 fica para o outro cursor: F = 127.
    (1000, Org.HEAP, 100, 0, 100),   # P ≤ F: cada página uma vez
    (1000, Org.HEAP, 127, 0, 127),   # fronteira: ainda P ≤ F
    (50, Org.HEAP, 100, 0, 50),      # menos ponteiros que páginas: min(N, P)
    (1000, Org.HEAP, 200, 0, 492),   # 200 + 800·(1 − 127/200) = 492
    (1000, Org.HASH, 128, 0, 135),   # 128 + 872·(1/128) = 134,8 → 135
    # B+ como arquivo: RID físico, 1 página por ponteiro; os 9 internos ficam
    # na área INDEX e o fetch não os lê: P = 400 folhas, não 409.
    (500, Org.BTREE, 400, 9, 469),   # 400 + 100·(1 − 127/400) = 468,25 → 469
])
def test_secondary_fetch_cost_lru_model(refs, data_org, pages, internal, fetches):
    # D-P5-17: faltas = min(N,P) + (N − min(N,P))·(1 − F/P) se P > F; senão min(N,P).
    eng = SimpleNamespace(M=3, bp=SimpleNamespace(capacity=lambda ptype: 128))
    r = _cost_side("r", True, leaves=2)
    # n_records inclui chaves NULL que o índice não guarda: o custo usa references.
    s = _cost_side("s", False, secondary=True, data_org=data_org, data_pages=pages,
                   internal=internal, refs=refs, n_records=refs + 40)
    # r: 2 folhas. s: 3 folhas + 1 auxiliar + faltas do fetch.
    assert sort_merge_join_cost(eng, r, s).reads == 2 + 3 + 1 + fetches


def test_secondary_fetch_cost_without_file_stats_is_upper_bound():
    # Sem stats do arquivo, só o teto do livro: um acesso por ponteiro.
    eng = SimpleNamespace(M=3)
    r = _cost_side("r", True, leaves=2)
    s = _cost_side("s", False, secondary=True, data_org=Org.BTREE, refs=10)
    assert sort_merge_join_cost(eng, r, s).reads == 2 + 3 + 1 + 10
