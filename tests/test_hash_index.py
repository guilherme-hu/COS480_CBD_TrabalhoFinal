"""Testes do índice hash secundário (P2, #52). Decisão: D-P2-18 (um HashFile com páginas INDEX cujos registros
são (chave, bloco, slot)); herda D-P2-14 a D-P2-17 do HashFile.

N1/N2: o índice sobre um heap real (fixture `bp`). N2 pelo catálogo: Table.insert/delete mantêm o índice.
N3: o plano do P6 com os índices hash. N4: contagens com cache frio, por área do buffer.
"""
import pytest

from cbd.contracts import (BufferConfig, DuplicateKey, Field, FType, IndexKind, IndexSpec, NotApplicable, Org,
                           OrgSpec, PageType, RID, Schema, StorageConfig)
from cbd.engine import Engine
from cbd.files.hash_file import HashFile
from cbd.files.hash_index import HashIndex
from cbd.files.heap import HeapFile

S = Schema("t", (Field("k", FType.INT, unique=True), Field("v", FType.VARCHAR, 3000)))


def ispec(**params):
    return IndexSpec("t", "k", IndexKind.HASH, True, params)


def cold(bp):
    bp.clear()
    bp.fm.reset_stats()
    bp.reset_stats()


def engine(tmp_path):
    return Engine(StorageConfig(root_dir=str(tmp_path)), BufferConfig())


def heap_with_index(bp, n, size=100, **params):
    h = HeapFile.create(bp, "t", S, OrgSpec(Org.HEAP))
    h.bulk_load([(i, "x" * size) for i in range(n)])
    idx = HashIndex.create(bp, "t__k", ispec(**params), S.get("k"), h)
    idx.bulk_load(sorted((r[0], p) for p, r in h.scan()))
    return h, idx


# ---------- critérios de aceite da #52 ----------

def test_hash_index(bp):
    # Critério: heap + índice em k; busca com cache frio = 1 bloco do índice (área INDEX) + 1 do heap (DATA).
    # 5 000 entradas de 12 B (+4 de slot): 255 por bloco, N = ceil(5000 / (255 · 0,8)) = 25, sem overflow.
    h, idx = heap_with_index(bp, 5000)
    assert idx.stats()["buckets"] == 25 and idx.stats()["overflow_blocks"] == 0
    cold(bp)
    ptrs = list(idx.search(1234))
    assert len(ptrs) == 1 and h.fetch(ptrs[0]) == (1234, "x" * 100)
    assert bp.fm.io.reads == 2
    assert bp.stats_by_area[PageType.INDEX].misses == 1 and bp.stats_by_area[PageType.DATA].misses == 1


def test_index_overflow_chain_is_followed(bp):
    # Critério: a busca segue a cadeia do índice. N = 1 e 1 000 entradas (255 por bloco): 4 blocos.
    h, idx = heap_with_index(bp, 1000, size=10, buckets=1)
    assert idx.stats()["overflow_blocks"] == 3
    for k in (0, 300, 999):                              # no primário e no último bloco de overflow
        assert [h.fetch(p)[0] for p in idx.search(k)] == [k]
    cold(bp)
    assert list(idx.search(5000)) == []                  # ausente: lê a cadeia inteira
    assert bp.fm.io.reads == 4


def test_table_keeps_the_index_coherent(tmp_path):
    # Critério: remoção e atualização (delete + insert) pelo Table mantêm o índice; chave repetida desfaz o heap.
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.load_table("t", [(i, f"v{i}") for i in range(300)])
    idx = e.catalog.create_index(ispec())
    assert isinstance(idx, HashIndex)
    t = e.catalog.table("t")
    p = next(idx.search(7))
    t.delete(p)                                          # remoção
    assert list(idx.search(7)) == []
    p2 = t.insert((7, "novo"))                           # "atualização" = remove + insere
    assert [t.data.fetch(q) for q in idx.search(7)] == [(7, "novo")]
    with pytest.raises(DuplicateKey):
        t.insert((7, "outro"))
    assert sum(1 for _, r in t.data.scan() if r[0] == 7) == 1      # o heap foi desfeito
    assert list(idx.search(7)) == [p2]
    e.close()
    e = engine(tmp_path)                                 # reabre pelo catálogo
    t = e.catalog.table("t")
    assert [t.data.fetch(q) for q in t.indexes["k"].search(7)] == [(7, "novo")]
    assert all(len(list(t.indexes["k"].search(i))) == 1 for i in range(300))
    assert e.bp.pinned() == 0
    e.close()


# ---------- operações ----------

def test_delete_needs_the_exact_pair(bp):
    h, idx = heap_with_index(bp, 50, buckets=3)
    p = next(idx.search(10))
    with pytest.raises(KeyError):
        idx.delete(10, RID(p[0], p[1] + 1))              # chave certa, ponteiro errado
    with pytest.raises(KeyError):
        idx.delete(11, p)                                 # ponteiro certo, chave errada
    idx.delete(10, p)
    assert list(idx.search(10)) == [] and idx.stats()["records"] == 49


def test_insert_and_duplicate_key(bp):
    h, idx = heap_with_index(bp, 10, buckets=2)
    p = h.insert((10, "a"))
    idx.insert(10, p)
    assert list(idx.search(10)) == [p]
    with pytest.raises(DuplicateKey):
        idx.insert(10, RID(p[0], p[1]))


def test_search_returns_the_rid_type(bp):
    h, idx = heap_with_index(bp, 10, buckets=2)
    p = next(idx.search(3))
    assert type(p) is RID and h.fetch(p)[0] == 3


def test_range_is_not_applicable(bp):
    h, idx = heap_with_index(bp, 10, buckets=2)
    with pytest.raises(NotApplicable):
        idx.range(1, 5)


def test_index_pages_are_index_pages(bp):
    # D-P2-18: o índice fica na área INDEX do buffer, separado do heap (DATA). Um scan do heap não o expulsa.
    h, idx = heap_with_index(bp, 500, buckets=4)
    cold(bp)
    list(idx.search(1))
    list(h.scan())
    assert bp.stats_by_area[PageType.INDEX].misses == 1
    list(idx.search(1))
    assert bp.stats_by_area[PageType.INDEX].hits == 1


def test_close_and_open_keep_the_entries(bp):
    h, idx = heap_with_index(bp, 200, buckets=5, seed=4)
    before = idx.stats()
    idx.close()
    idx2 = HashIndex.open(bp, "t__k", ispec(buckets=5, seed=4), S.get("k"), h)
    assert idx2.stats() == before
    assert all([h.fetch(p)[0] for p in idx2.search(i)] == [i] for i in range(200))


def test_stats_keys(bp):
    h, idx = heap_with_index(bp, 100, buckets=2)
    st = idx.stats()
    assert {"blocks", "records", "overflow_blocks", "levels", "leaf_blocks", "buckets", "meta_blocks"} <= set(st)
    assert st["records"] == 100 and st["buckets"] == 2


def test_index_on_an_empty_table_then_inserts(bp):
    # Índice criado com a tabela vazia e enchido registro a registro (load_table com bulk=False): sem
    # params, o N sai das entradas que já existem (nenhuma: N = 1). Funciona, com cadeia longa (LIMITAÇÃO).
    h = HeapFile.create(bp, "t", S, OrgSpec(Org.HEAP))
    idx = HashIndex.create(bp, "t__k", ispec(), S.get("k"), h)
    idx.bulk_load([])
    for i in range(300):
        idx.insert(i, h.insert((i, "x" * 10)))
    assert idx.stats()["buckets"] == 1
    assert all(len(list(idx.search(i))) == 1 for i in range(300))


def test_text_key(bp):
    # Chave CHAR (ex.: curso.codigo seria INT; um índice sobre texto usa o hash_value, D-P2-14).
    s = Schema("u", (Field("c", FType.CHAR, 11, unique=True), Field("v", FType.INT)))
    h = HeapFile.create(bp, "u", s, OrgSpec(Org.HEAP))
    ptrs = {f"{i:011d}": h.insert((f"{i:011d}", i)) for i in range(100)}
    idx = HashIndex.create(bp, "u__c", IndexSpec("u", "c", IndexKind.HASH, True, {"buckets": 3}), s.get("c"), h)
    idx.bulk_load(sorted(ptrs.items()))
    assert all(list(idx.search(c)) == [p] for c, p in ptrs.items())


# ---------- plano do P6 (N3) ----------

def test_load_physical_heap_variants_with_hash_indexes(tmp_path):
    # As variantes heap do plano com os índices hash dos campos UNIQUE (os B+ ficam de fora até o P3).
    from types import SimpleNamespace
    from bench.build import load_physical, physical_plan
    from bench.generator import Dataset
    from bench.schema import ACCESS_COLUMNS, SCHEMAS
    ds = Dataset(scale=0.002)
    stats = {t: {"n": ds.counts[t], "estimated_bfr": 10.0,
                 "distinct": {c: len({r[SCHEMAS[t].idx(c)] for r in ds.records(t)}) for c in cols}}
             for t, cols in ACCESS_COLUMNS.items()}
    plan = [dict(item, indexes=[i for i in item["indexes"] if i["kind"] == IndexKind.HASH])
            for item in physical_plan(stats) if item["org"]["org"] == Org.HEAP]
    assert sum(len(p["indexes"]) for p in plan) == 3           # aluno__heap.dre, curso__heap.codigo e aluno__heap_mnt.dre (D-P6-12)
    e = engine(tmp_path)
    load_physical(e, SimpleNamespace(records=ds.records), plan)
    e.close()
    e = engine(tmp_path)
    for p in plan:
        t = e.catalog.table(p["name"])
        for i in p["indexes"]:
            k = SCHEMAS[p["source"]].idx(i["column"])
            for ptr, r in t.data.scan():
                assert list(t.indexes[i["column"]].search(r[k])) == [ptr]
    e.close()


# ---------- testes da revisão independente da #52 (26/11) ----------

def test_bulk_load_with_a_repeated_key_leaves_nothing(tmp_path):
    # Defeito (catálogo): load_table em massa com chave repetida carregava o heap e falhava só ao refazer o
    # índice: heap com 3 registros e índice vazio. Agora a carga é recusada antes de tocar no heap.
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.create_index(ispec())
    with pytest.raises(DuplicateKey):
        e.catalog.load_table("t", [(1, "a"), (2, "b"), (1, "c")])
    t = e.catalog.table("t")
    assert list(t.data.scan()) == [] and list(t.indexes["k"].search(2)) == []
    e.catalog.load_table("t", [(1, "a"), (2, "b")])
    assert all(len(list(t.indexes["k"].search(k))) == 1 for k in (1, 2))
    e.close()


def test_bad_buckets_leave_no_file(tmp_path):
    # Defeito: buckets ≤ 0 levantava ValueError depois de criar o arquivo (órfão no disco, fid aberto).
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    with pytest.raises(ValueError):
        e.catalog.create_index(ispec(buckets=0))
    assert not e.fm.exists("t__k")
    e.catalog.create_index(ispec(buckets=2))
    e.close()


def test_open_keeps_the_index_in_the_index_area(bp):
    # Mutante sobrevivente: open sem repassar o ptype punha o índice reaberto na área DATA.
    h, idx = heap_with_index(bp, 500, buckets=4)
    idx.close()
    idx2 = HashIndex.open(bp, "t__k", ispec(buckets=4), S.get("k"), h)
    cold(bp)
    assert len(list(idx2.search(1))) == 1
    assert (bp.stats_by_area[PageType.INDEX].misses, bp.stats_by_area[PageType.DATA].misses) == (1, 0)


def test_catalog_reopen_keeps_the_index_in_the_index_area(tmp_path):
    # O caminho da bancada: Engine reaberto, cache frio, busca pelo índice = 1 leitura INDEX + 1 DATA.
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.load_table("t", [(i, f"v{i}") for i in range(300)])
    e.catalog.create_index(ispec())
    e.close()
    e = engine(tmp_path)
    t = e.catalog.table("t")
    e.cold()
    p = list(t.indexes["k"].search(7))
    assert len(p) == 1 and t.data.fetch(p[0])[0] == 7
    assert (e.bp.stats_by_area[PageType.INDEX].misses, e.bp.stats_by_area[PageType.DATA].misses) == (1, 1)
    e.close()


def test_hash_file_with_index_ptype_uses_only_the_index_area(bp):
    # Todo método do HashFile respeita o ptype (scan, scan_bucket, fetch e delete também).
    hf = HashFile.create(bp, "p", S, OrgSpec(Org.HASH, "k", True, {"buckets": 2}), PageType.INDEX)
    hf.bulk_load([(i, "x" * 1000) for i in range(20)])
    p = hf.insert((100, "y"))
    cold(bp)
    list(hf.search(5)), list(hf.scan()), list(hf.scan_bucket(0)), hf.fetch(p), hf.delete(p)
    assert bp.stats_by_area[PageType.DATA].requests == 0
    hf.close()
    hf = HashFile.open(bp, "p", S, OrgSpec(Org.HASH, "k", True), PageType.INDEX)
    cold(bp)
    list(hf.search(5))
    assert bp.stats_by_area[PageType.DATA].requests == 0


def test_heap_scan_bigger_than_the_data_area_does_not_evict_the_index(bp):
    # Áreas separadas (D-P2-18): um scan do heap maior que a área DATA (300 blocos > 128) não expulsa o índice.
    h, idx = heap_with_index(bp, 300, size=3000, buckets=4)
    cold(bp)
    list(idx.search(1))
    list(h.scan())
    list(idx.search(1))
    assert (bp.stats_by_area[PageType.INDEX].misses, bp.stats_by_area[PageType.INDEX].hits) == (1, 1)
    assert bp.stats_by_area[PageType.DATA].misses >= 300


def test_insert_and_delete_costs(bp):
    # Cache frio: insert = bucket + meta (2 leituras; o bucket é relido do buffer depois da checagem do UNIQUE)
    # e 2 gravações no flush; delete, o mesmo; chave repetida = 1 leitura e nada gravado.
    h, idx = heap_with_index(bp, 5000)
    cold(bp)
    idx.insert(6000, RID(3, 0))
    bp.flush_all()
    assert (bp.fm.io.reads, bp.fm.io.writes) == (2, 2)
    cold(bp)
    idx.delete(6000, RID(3, 0))
    bp.flush_all()
    assert (bp.fm.io.reads, bp.fm.io.writes) == (2, 2)
    cold(bp)
    with pytest.raises(DuplicateKey):
        idx.insert(10, RID(3, 0))
    bp.flush_all()
    assert (bp.fm.io.reads, bp.fm.io.writes) == (1, 0)


def test_params_expected_records_and_seed_are_used(bp):
    # expected_records do usuário vence a contagem do heap: N = ceil(5000 / (255 · 0,8)) = 25; a seed vai para o N.
    h, idx = heap_with_index(bp, 100, expected_records=5000)
    assert idx.stats()["buckets"] == 25
    h2, idx2 = heap_with_index(bp, 200, buckets=5, seed=4)
    assert idx2._hf.seed == 4 and idx2._hf.bucket_of(1) == (1 + 4) % 5


def test_delete_releases_the_search_page_before_deleting(bp):
    h, idx = heap_with_index(bp, 50, buckets=3)
    p = next(idx.search(10))
    seen, orig = [], idx._hf.delete
    idx._hf.delete = lambda rid: (seen.append(bp.pinned()), orig(rid))[1]
    idx.delete(10, p)
    assert seen == [0]


def test_abandoned_search_releases_the_page(bp):
    # Índice NOT UNIQUE (a busca não para no 1º): parar no meio e fechar solta a página.
    h, _ = heap_with_index(bp, 10, buckets=2)
    idx = HashIndex.create(bp, "t__k2", IndexSpec("t", "k", IndexKind.HASH, False, {"buckets": 1}), S.get("k"), h)
    idx.bulk_load([(5, RID(1, i)) for i in range(3)])
    it = idx.search(5)
    next(it)
    assert bp.pinned() == 1
    it.close()
    assert bp.pinned() == 0


def test_not_unique_index_keeps_both_pointers(bp):
    h, _ = heap_with_index(bp, 10, buckets=2)
    idx = HashIndex.create(bp, "t__k2", IndexSpec("t", "k", IndexKind.HASH, False, {"buckets": 2}), S.get("k"), h)
    idx.bulk_load([(5, RID(1, 1)), (5, RID(2, 3))])
    assert sorted(idx.search(5)) == [RID(1, 1), RID(2, 3)]
    idx.delete(5, RID(2, 3))
    assert list(idx.search(5)) == [RID(1, 1)]


def test_close_closes_the_file(bp):
    h, idx = heap_with_index(bp, 10, buckets=2)
    idx.close()
    assert idx._hf.fid is None


def test_catalog_lifecycle_with_the_real_index(tmp_path):
    # Pelo catálogo, com o HashIndex real: refeito depois do load_table em massa e do reorganize (RIDs novos),
    # coerente depois de reabrir, e drop_index / drop_table apagam o arquivo.
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.create_index(ispec())                      # tabela vazia
    e.catalog.load_table("t", [(i, f"v{i}") for i in range(500)])

    def coherent(t):
        rows = list(t.data.scan())
        assert t.indexes["k"].stats()["records"] == len(rows)
        assert all(list(t.indexes["k"].search(r[0])) == [p] for p, r in rows)

    t = e.catalog.table("t")
    coherent(t)
    assert t.indexes["k"].stats()["buckets"] > 1         # refeito com o n real, não N = 1
    for p, r in list(t.data.scan()):
        if r[0] % 2:
            t.delete(p)
    t.reorganize()
    coherent(t)
    e.close()
    e = engine(tmp_path)
    t = e.catalog.table("t")
    coherent(t)
    e.catalog.drop_index("t", "k")
    assert not e.fm.exists("t__k")
    e.catalog.create_index(ispec(buckets=7, seed=3))
    e.close()
    e = engine(tmp_path)
    assert e.catalog.table("t").indexes["k"].stats()["buckets"] == 7
    e.catalog.drop_table("t")
    assert not e.fm.exists("t") and not e.fm.exists("t__k")
    e.close()


def test_aluno_dre_index_at_scale_1(tmp_path):
    # Critério 1 com o dre de verdade: aluno__heap + índice hash em dre pelo catálogo (escala 1).
    # 50 000 entradas de 12 B: 255 por bloco, N = ceil(50000 / 204) = 246, 247 blocos, sem overflow (D-P2-18);
    # busca com cache frio = 1 leitura do índice + 1 do heap.
    from bench.generator import Dataset
    from bench.schema import SCHEMAS
    e = engine(tmp_path)
    sch = SCHEMAS["aluno"]
    e.catalog.create_table(sch, OrgSpec(Org.HEAP))
    e.catalog.load_table("aluno", Dataset().records("aluno"))
    idx = e.catalog.create_index(IndexSpec("aluno", "dre", IndexKind.HASH, True))
    st = idx.stats()
    assert (st["buckets"], st["blocks"], st["overflow_blocks"]) == (246, 247, 0)
    t = e.catalog.table("aluno")
    for dre in (1, 25000, 50000):
        e.cold()
        assert [t.data.fetch(p)[0] for p in idx.search(dre)] == [dre]
        assert e.fm.io.reads == 2
    e.close()


def test_hash_index_and_index_area_prefetch(tmp_path):
    # #83, D-P2-19 (revisão da #83: o teste do catálogo usava o FakeIndex). Com prefetch = 8:
    # - a busca pelo índice real lê 1 bloco do índice (INDEX) + 1 do heap (DATA), sem pré-leitura;
    # - um HashFile em INDEX declara o prefetch na área INDEX: o scan de b blocos tem ⌈b / 9⌉ misses e
    #   b − ⌈b / 9⌉ pré-lidas, todas na área INDEX.
    import math
    from cbd.storage.buffer_pool import BufferPool
    from cbd.storage.file_manager import FileManager
    pool = BufferPool(FileManager(StorageConfig(root_dir=str(tmp_path))), BufferConfig(prefetch=8))
    h, idx = heap_with_index(pool, 2000)
    cold(pool)
    assert [r for _, r in ((p, h.fetch(p)) for p in idx.search(1234))] == [(1234, "x" * 100)]
    assert (pool.fm.io.reads, pool.stats.prefetched) == (2, 0)
    hf = HashFile.create(pool, "p", S, OrgSpec(Org.HASH, "k", True, {"buckets": 16}), PageType.INDEX)
    hf.bulk_load([(i, "x" * 1000) for i in range(400)])
    b = hf.stats()["blocks"] - hf.stats()["meta_blocks"]
    cold(pool)
    assert sum(1 for _ in hf.scan()) == 400
    area = pool.stats_by_area[PageType.INDEX]
    m = math.ceil(b / 9)
    assert b > 9 and (pool.fm.io.reads, area.misses, area.prefetched) == (b, m, b - m)
    assert pool.stats_by_area[PageType.DATA].requests == 0
    assert pool.pinned() == 0
    pool.flush_all()
    pool.fm.close_all()


# ---------- revisão final da P2 (#62) ----------

def writes_left_to_flush(e):
    # Quantos blocos sujos ainda estavam no buffer: um flush_all depois da operação não pode gravar nada
    # (pela interface pública; nenhuma leitura de disco por fora do buffer).
    e.fm.reset_stats()
    e.bp.flush_all()
    return e.fm.io.writes


def test_reorganize_writes_the_files_before_the_catalog_row(tmp_path):
    # D-P2-13: os arquivos de dados e de índices vão para o disco antes da linha do catálogo que aponta para eles.
    # O reorganize recria o heap e o índice e termina no analyze, que força a linha de relacoes.
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.load_table("t", [(i, "x" * 40) for i in range(2000)])
    e.catalog.create_index(ispec())
    t = e.catalog.table("t")
    for i in range(1000):
        t.delete(next(t.indexes["k"].search(i)))
    t.reorganize()
    assert writes_left_to_flush(e) == 0
    e.close()


def test_analyze_writes_the_files_before_the_catalog_row(tmp_path):
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.create_index(ispec(buckets=8))
    t = e.catalog.table("t")
    for i in range(300):
        t.insert((i, "x" * 40))
    e.catalog.analyze("t")
    assert writes_left_to_flush(e) == 0
    e.close()


def test_hash_index_only_over_a_heap(tmp_path):
    # Arquitetura §5.3: índice hash secundário só sobre heap (ele guarda o RID em dois INT); sobre hash ou B+
    # primário só há B+ secundário. Recusa antes de criar o arquivo do índice.
    e = engine(tmp_path)
    e.catalog.create_table(S, OrgSpec(Org.HASH, "k", True, {"buckets": 4}))
    with pytest.raises(ValueError):
        e.catalog.create_index(ispec())
    assert not e.fm.exists("t__k") and e.catalog.table("t").indexes == {}
    e.close()


def test_decode_ptr_of_the_wrong_size_raises_valueerror(bp):
    # D-P2-10: os dois lados do RID de 6 B levantam ValueError, não struct.error.
    h = HeapFile.create(bp, "t", S, OrgSpec(Org.HEAP))
    hf = HashFile.create(bp, "u", S, OrgSpec(Org.HASH, "k", True, {"buckets": 2}))
    for f in (h, hf):
        assert f.decode_ptr(f.encode_ptr(RID(7, 3))) == RID(7, 3)
        for bad in (b"", b"\0" * 5, b"\0" * 8):
            with pytest.raises(ValueError):
                f.decode_ptr(bad)


def test_failed_page_insert_releases_the_pin(bp, monkeypatch):
    # O insert do heap solta a página mesmo se o SlottedPage.insert levantar (página corrompida).
    from cbd.records import slotted_page
    h = HeapFile.create(bp, "t", S, OrgSpec(Org.HEAP))
    h.insert((1, "a"))

    def boom(self, data):
        raise AssertionError("página corrompida")
    monkeypatch.setattr(slotted_page.SlottedPage, "insert", boom)
    with pytest.raises(AssertionError) as ei:
        h.insert((2, "b"))
    assert bp.pinned() == 0


def test_bulk_load_failure_leaves_the_table_empty_and_usable(tmp_path):
    # Um registro grande demais (ou um valor que o codec recusa) no meio da carga em massa não pode deixar o heap
    # com os anteriores e o índice vazio: a carga recusa antes de tocar no arquivo, e repetir com dados bons dá certo.
    from cbd.contracts import RecordTooLarge
    e = Engine(StorageConfig(root_dir=str(tmp_path), block_size=2048), BufferConfig())   # max_record = 2 034 B
    e.catalog.create_table(S, OrgSpec(Org.HEAP))
    e.catalog.create_index(ispec(buckets=8))
    good = [(i, "x" * 40) for i in range(50)]
    for bad, err in (((50, "x" * 2100), RecordTooLarge), ((50, None), ValueError)):
        with pytest.raises(err):
            e.catalog.load_table("t", good + [bad])
        t = e.catalog.table("t")
        assert list(t.data.scan()) == [] and list(t.indexes["k"].search(0)) == []
        assert e.bp.pinned() == 0
    e.catalog.load_table("t", good)
    t = e.catalog.table("t")
    assert t.stats().n_records == 50 and [t.data.fetch(p) for p in t.indexes["k"].search(7)] == [(7, "x" * 40)]
    e.close()


def test_create_table_refuses_a_file_that_exists_on_disk(tmp_path):
    # Depois de uma falha no meio do reorganize, a cópia <t>__reorg<k> pode ser a única dos dados: criar uma tabela
    # ou um índice com esse nome truncaria o arquivo (fm.create). O catálogo recusa nome de arquivo que já existe.
    e = engine(tmp_path)
    fid = e.fm.create("x__reorg0")
    with pytest.raises(ValueError):
        e.catalog.create_table(Schema("x__reorg0", S.fields), OrgSpec(Org.HEAP))
    e.catalog.create_table(Schema("x", (Field("k", FType.INT), Field("reorg0", FType.INT))), OrgSpec(Org.HEAP))
    with pytest.raises(ValueError):
        e.catalog.create_index(IndexSpec("x", "reorg0", IndexKind.HASH, False, {"buckets": 2}))
    assert e.fm.exists("x__reorg0") and "x__reorg0" not in e.catalog.tables()
    e.close()
