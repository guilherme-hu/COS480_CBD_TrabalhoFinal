"""Integração da P4 com as organizações físicas disponíveis e SQLite."""

from contextlib import closing

import pytest

from bench.build import load_physical, physical_plan
from bench.generator import Dataset
from bench.matrix import join_experiments, select_experiments
from bench.run import measure
from bench.schema import ALUNO, PHYSICAL_TABLES, SCHEMAS
from bench.sqlite_ref import SQLiteReference, from_sql, query_sql
from bench.workload import prepare_workload
from cbd.contracts import IndexKind, IndexSpec, Org, OrgSpec, Path, Schema
from cbd.exec.selection import select_eq, select_eq_cost


@pytest.fixture
def aluno_physical(eng):
    dataset = Dataset(.002)
    with SQLiteReference(":memory:") as reference:
        reference.create_schema()
        for name in ("curso", "aluno"):
            reference.load(name, dataset.records(name))

        variants = {
            "aluno__heap": OrgSpec(Org.HEAP),
            "aluno__hs_dre": OrgSpec(Org.HASH, "dre", True, {"buckets": 8}),
            "aluno__hs_cr": OrgSpec(Org.HASH, "cr", False, {"buckets": 8}),
        }
        for name, spec in variants.items():
            eng.catalog.create_table(Schema(name, ALUNO.fields), spec)
            eng.catalog.load_table(name, reference.records("aluno"))
        eng.catalog.create_index(IndexSpec("aluno__heap", "dre", IndexKind.HASH, True, {"buckets": 1}))
        yield reference, prepare_workload(reference), variants


def test_p4_heap_and_primary_hash_selections_through_the_bench(eng, aluno_physical):
    reference, workload, variants = aluno_physical
    queries = {query["id"]: query for query in workload}
    results = []
    for experiment in select_experiments(workload):
        side = experiment.args["table"]
        if side.variant not in variants or side.path is Path.SECONDARY:
            continue
        expected = reference.result(queries[experiment.query_id])
        row = measure(eng, experiment, expected=expected)
        results.append(row)
        if side.path is Path.PRIMARY and experiment.op == "select_range":
            assert row["status"] == "N/A"
        else:
            assert row["status"] == "ok", row["note"]
            assert row["valid"] is True
            assert row["result_rows"] == expected[0]
            assert row["io.writes"] == 0
            if side.path is Path.PRIMARY:
                assert row["io.reads"] == row["est.reads"] == 1  # Um bucket sem overflow.
            elif experiment.op == "select_range":
                assert row["io.reads"] == row["est.reads"] == row["r_blocks"]
            else:
                # O modelo é a média, e a versão real para ao achar o DRE.
                assert row["est.reads"] == row["r_blocks"] / 2
                assert 1 <= row["io.reads"] <= row["r_blocks"]
        assert eng.bp.pinned() == 0

    # 20 DREs em heap e hash, duas faixas em heap e duas N/A em hash.
    assert len(results) == 44
    assert sum(row["status"] == "ok" for row in results) == 42


def test_p4_secondary_hash_selection_against_sqlite(eng, aluno_physical):
    reference, workload, _ = aluno_physical
    heap = eng.catalog.table("aluno__heap")
    for query in (item for item in workload if item.get("sel_type") == "eq_unique"):
        sql, params = query_sql(query)
        with closing(reference.conn.execute(sql, params)) as cursor:
            expected = [from_sql(ALUNO, row) for row in cursor]
        estimated = select_eq_cost(eng, heap, "dre", query["value"], Path.SECONDARY)
        for sort_ptrs in (False, True):
            eng.cold()
            result = list(select_eq(eng, heap, "dre", query["value"], Path.SECONDARY, sort_ptrs))
            metrics = eng.snapshot()
            assert result == expected
            # 100 entradas de tamanho fixo cabem em um bucket de índice.
            # A folha do heap é buscada pelo RID retornado pelo índice.
            assert metrics["io.reads"] == estimated.reads == 2
            assert metrics["io.writes"] == 0
            assert eng.bp.pinned() == 0


def test_p4_nested_loop_through_the_bench_with_available_storage(eng):
    dataset = Dataset(.002)
    with SQLiteReference(":memory:") as reference:
        reference.create_schema()
        for name in SCHEMAS:
            reference.load(name, dataset.records(name))
        workload = {query["id"]: query for query in prepare_workload(reference)}
        table_stats = {name: reference.stats(name) for name in PHYSICAL_TABLES}
        plan = [dict(item, indexes=[ix for ix in item["indexes"] if ix["kind"] is IndexKind.HASH])
                for item in physical_plan(table_stats) if item["org"]["org"] is not Org.BTREE]
        load_physical(eng, reference, plan)
        tables = {item["name"] for item in plan}

        covered = set()
        runs = 0
        for experiment in join_experiments():
            if experiment.op != "nl_join":
                continue
            r, s = (experiment.args[name] for name in ("r", "s"))
            if any(side.variant not in tables for side in (r, s)):
                continue
            if any(side.path is Path.SECONDARY and
                   side.column not in eng.catalog.table(side.variant).indexes for side in (r, s)):
                continue
            expected = reference.result(workload[experiment.query_id])
            row = measure(eng, experiment, expected=expected)
            assert row["status"] == "ok", row["note"]
            assert row["valid"] is True
            assert row["result_rows"] == expected[0]
            assert row["variant"] == ("block" if experiment.config == "a" else "indexed")
            assert row["io.reads"] > 0 and row["io.writes"] == 0
            if experiment.config == "a":
                # Na base pequena o externo cabe no lote, com um scan por lado.
                assert row["io.reads"] == row["est.reads"] == row["r_blocks"] + row["s_blocks"]
            assert eng.bp.pinned() == 0
            covered.add((experiment.query_id, experiment.config))
            runs += 1

    assert runs == 20  # Três consultas e duas orientações forçadas na linha a.
    assert covered == {(query_id, config) for query_id in workload if query_id.startswith("join_")
                       for config in "abcd"}


# ---------- revisão do PR #108 (P6, 27/11) ----------

def _review_engine(tmp_path, work=5, data=4):
    import tempfile
    from cbd.contracts import BufferConfig, PageType, StorageConfig
    from cbd.engine import Engine

    areas = {PageType.CATALOG: 8, PageType.INDEX: 64, PageType.DATA: data, PageType.WORK: work}
    return Engine(StorageConfig(str(tmp_path)), BufferConfig(areas=areas))


def _review_schema(name):
    from cbd.contracts import Field, FType
    return Schema(name, [Field("k", FType.INT), Field("pad", FType.CHAR, 200)])


def test_block_nl_join_batch_does_not_depend_on_empty_stats(tmp_path):
    # Achado da revisão: o teto de registros do lote vinha de TableStats. Uma tabela
    # carregada por Table.insert sem analyze tem n_records = 0, o teto virava 1 e o BNL
    # fazia 1 passada por registro externo (300 passadas, 8 116 leituras). O lote tem de
    # continuar limitado pelas M − 2 = 3 páginas WORK: 300 registros de 208 B (+4 de slot)
    # cabem 19 por página de 4 086 B úteis, 57 por lote, então ⌈300 / 57⌉ = 6 passadas,
    # as mesmas que depois do analyze.
    import random
    from cbd.contracts import JoinSide
    from cbd.exec.nested_loop import nl_join

    rnd = random.Random(2)
    with _review_engine(tmp_path) as eng:
        eng.catalog.create_table(_review_schema("r"), OrgSpec(Org.HEAP))
        r = eng.catalog.table("r")
        for _ in range(300):
            r.insert((rnd.randrange(50), "x"))
        eng.catalog.create_table(_review_schema("s"), OrgSpec(Org.HEAP))
        eng.catalog.load_table("s", [(rnd.randrange(50), "x" * 10) for _ in range(500)])
        s = eng.catalog.table("s")
        assert r.stats().n_records == 0                      # sem analyze
        sides = JoinSide(r, "k", Path.SCAN), JoinSide(s, "k", Path.SCAN)

        eng.cold()
        info = {}
        stale = sum(1 for _ in nl_join(eng, *sides, outer="r", info=info))
        stale_passes = info["passes"]
        eng.catalog.analyze("r")
        eng.cold()
        info = {}
        fresh = sum(1 for _ in nl_join(eng, *sides, outer="r", info=info))
        assert stale == fresh and stale_passes == info["passes"] == 6
        assert eng.bp.pinned() == 0


def test_primary_hash_not_unique_eq_cost_counts_the_chain_once(tmp_path):
    # Achado da revisão: em hash primário NOT UNIQUE, select_eq_cost somava à cadeia média
    # (que já contém os blocos de overflow onde ficam as repetições) mais ⌈matches/bfr⌉ − 1,
    # e o teto usava o overflow do arquivo todo em vez de max_chain. Com 4 buckets e 600
    # registros de 20 chaves: estimado 9,5 e medido 8,5 em média. A busca lê a cadeia
    # inteira do bucket, então a estimativa tem de ficar entre a média medida e max_chain.
    import random
    from cbd.exec.selection import select_eq

    rnd = random.Random(1)
    with _review_engine(tmp_path) as eng:
        eng.catalog.create_table(_review_schema("h"), OrgSpec(Org.HASH, "k", False, {"buckets": 4}))
        eng.catalog.load_table("h", [(rnd.randrange(20), "x" * 10) for _ in range(600)])
        h = eng.catalog.table("h")
        est = meas = 0
        for v in range(20):
            est += select_eq_cost(eng, h, "k", v, Path.PRIMARY).reads
            eng.cold()
            sum(1 for _ in select_eq(eng, h, "k", v, Path.PRIMARY))
            meas += eng.snapshot()["io.reads"]
        chain = 1 + h.data.stats()["overflow_blocks"] / 4
        assert est / 20 == pytest.approx(chain)
        assert abs(est - meas) / meas <= 0.10                 # tolerância do compare_cost (P6)
        assert eng.bp.pinned() == 0


def test_p4_real_btree_selections_cost_and_sort_ptrs(tmp_path):
    # #59 com a B+ real do P3 (B=2048, área DATA de 128 quadros, LRU, cache
    # frio). 3.000 alunos; cr em 101 valores. Faixa de ~50% em cr.
    import random
    from cbd.contracts import BufferConfig, Field, FType, PageType, StorageConfig
    from cbd.engine import Engine
    from cbd.exec.selection import select_range, select_range_cost

    rng = random.Random(480)
    rows = [(i, round(rng.uniform(0, 10), 1), f"a{i}") for i in range(3000)]
    rng.shuffle(rows)
    crs = sorted(r[1] for r in rows)
    lo, hi = crs[750], crs[2250]
    schema = (Field("dre", FType.INT, unique=True), Field("cr", FType.FLOAT), Field("p", FType.CHAR, 150))

    def build(eng, name, spec, index=None):
        table = eng.catalog.create_table(Schema(name, schema), spec)
        eng.catalog.load_table(name, iter(rows))
        if index:
            eng.catalog.create_index(IndexSpec(name, index, IndexKind.BTREE, False))
        return table

    def measured(eng, cursor):
        eng.cold()
        result = list(cursor)
        return result, eng.snapshot()["io.reads"]

    cfg = BufferConfig()
    cfg.areas[PageType.DATA] = 128   # os números abaixo dependem destes dois valores
    cfg.areas[PageType.WORK] = 64
    with Engine(StorageConfig(str(tmp_path), 2048), cfg) as eng:
        assert eng.M == 64
        by_dre = build(eng, "bt_dre", OrgSpec(Org.BTREE, "dre", True), index="cr")
        heap = build(eng, "heap", OrgSpec(Org.HEAP), index="cr")
        eng.catalog.create_index(IndexSpec("heap", "dre", IndexKind.BTREE, False))
        by_cr = build(eng, "bt_cr", OrgSpec(Org.BTREE, "cr", False))
        expected = sorted(r for r in rows if lo <= r[1] <= hi)

        # A2: B+ primária em dre, uma descida até a folha: 2 blocos, exato.
        got, reads = measured(eng, select_eq(eng, by_dre, "dre", 1234, Path.PRIMARY))
        assert got == [r for r in rows if r[0] == 1234]
        assert reads == select_eq_cost(eng, by_dre, "dre", 1234, Path.PRIMARY).reads == 2
        # A4: raiz e folha do índice + 1 página auxiliar de RIDs (D-P4-05) + 1 fetch.
        got, reads = measured(eng, select_eq(eng, heap, "dre", 1234, Path.SECONDARY))
        assert got == [r for r in rows if r[0] == 1234]
        assert reads == select_eq_cost(eng, heap, "dre", 1234, Path.SECONDARY).reads == 4

        # A5: descida + folhas do resultado. cr discreto: 1.522 linhas contra
        # 1.500 uniformes, daí 2 folhas a mais no medido.
        got, reads = measured(eng, select_range(eng, by_cr, "cr", lo, hi, path=Path.PRIMARY))
        assert sorted(got) == expected
        estimate = select_range_cost(eng, by_cr, "cr", lo, hi, path=Path.PRIMARY).reads
        assert abs(reads - estimate) <= 0.05 * reads

        for table in (heap, by_dre):
            # A6 sem sort_ptrs: fetches pelo modelo LRU (D-P4-07), ±10%.
            got, plain = measured(eng, select_range(eng, table, "cr", lo, hi, path=Path.SECONDARY))
            assert sorted(got) == expected
            estimate = select_range_cost(eng, table, "cr", lo, hi, path=Path.SECONDARY).reads
            assert abs(plain - estimate) <= 0.10 * plain, (table.name, plain, estimate)
            # Com sort_ptrs, cada página de dados é lida no máximo uma vez por
            # lote; com M=64 o lote cobre todos os ponteiros (D-P4-06).
            info = {}
            got, ordered = measured(eng, select_range(eng, table, "cr", lo, hi, path=Path.SECONDARY,
                                                     sort_ptrs=True, info=info))
            assert sorted(got) == expected and info["sort_ptrs_applied"] is True
            data = table.data.stats()
            pages = data["leaf_blocks"] if table.data.spec.org is Org.BTREE else data["blocks"] - data["meta_blocks"]
            index = table.indexes["cr"].stats()
            assert ordered <= index["levels"] + index["leaf_blocks"] + index["overflow_blocks"] + pages
            assert ordered < plain / 2
        assert eng.bp.pinned() == 0


@pytest.mark.parametrize("inner", ["btree_not_unique", "hash_uneven", "btree_empty"])
@pytest.mark.parametrize("data_frames", [3, 128])
def test_inl_cost_is_an_upper_bound(tmp_path, inner, data_frames):
    # D-P4-08: o INL estimado é teto do medido. Contraexemplos do revisor de
    # 29/11 (review.md): com A3 e cadeia média, 410 × 461 (B+ NOT UNIQUE) e
    # 2.602 × 2.854 (hash com buckets desiguais); B+ vazia dava estimado negativo.
    import random
    from cbd.contracts import BufferConfig, Field, FType, JoinSide, PageType, StorageConfig
    from cbd.engine import Engine
    from cbd.exec.nested_loop import nl_join, nl_join_cost

    rng = random.Random(1)
    ids = rng.sample(range(100000), 200) if inner == "hash_uneven" else list(range(200))
    rng.shuffle(ids)
    detail = [] if inner == "btree_empty" else [(rng.choice(ids), f"d{i}") for i in range(3000)]
    cfg = BufferConfig()
    cfg.areas[PageType.DATA] = data_frames
    with Engine(StorageConfig(str(tmp_path), 2048), cfg) as eng:
        master = eng.catalog.create_table(
            Schema("m", (Field("id", FType.INT, unique=True), Field("p", FType.CHAR, 50))), OrgSpec(Org.HEAP))
        eng.catalog.load_table("m", iter([(i, "x") for i in ids]))
        spec = (OrgSpec(Org.HASH, "fk", False, {"buckets": 20}) if inner == "hash_uneven"
                else OrgSpec(Org.BTREE, "fk", False))
        child = eng.catalog.create_table(
            Schema("d", (Field("fk", FType.INT), Field("p", FType.CHAR, 150))), spec)
        eng.catalog.load_table("d", iter(detail))
        r, s = JoinSide(master, "id", Path.SCAN), JoinSide(child, "fk", Path.PRIMARY)
        estimate = nl_join_cost(eng, r, s, outer="r")
        eng.cold()
        assert len(list(nl_join(eng, r, s, outer="r"))) == len(detail)
        measured = eng.snapshot()
        assert 0 <= measured["io.reads"] <= estimate.reads, (estimate.formula, measured["io.reads"])
        # Cada seek precede uma leitura: o estimado de seeks não passa das leituras.
        assert estimate.seeks <= estimate.reads
        if inner == "btree_empty":
            # Só o externo: o interno vazio não tem folha nem nó interno a ler.
            assert estimate.reads == master.stats().n_blocks
        assert eng.bp.pinned() == 0


def test_select_cost_without_buffer_falls_back_to_worst_case(tmp_path):
    # D-P4-07: sem eng.bp, o fetch secundário volta a um bloco por ponteiro.
    from types import SimpleNamespace
    from cbd.contracts import BufferConfig, Field, FType, StorageConfig
    from cbd.engine import Engine

    with Engine(StorageConfig(str(tmp_path), 2048), BufferConfig()) as eng:
        t = eng.catalog.create_table(
            Schema("t", (Field("k", FType.INT), Field("p", FType.CHAR, 100))), OrgSpec(Org.HEAP))
        eng.catalog.load_table("t", iter([(i % 10, "x") for i in range(500)]))
        eng.catalog.create_index(IndexSpec("t", "k", IndexKind.BTREE, False))
        from cbd.contracts import PageType
        from cbd.exec.selection import _lru_misses
        with_buffer = select_eq_cost(eng, t, "k", 3, Path.SECONDARY)
        without = select_eq_cost(SimpleNamespace(M=eng.M), t, "k", 3, Path.SECONDARY)
        heap = t.data.stats()
        pages = heap["blocks"] - heap["meta_blocks"]
        index_reads = without.reads - 50      # 500 linhas / 10 chaves = 50 ponteiros
        assert "sem reuso" in without.formula
        assert with_buffer.reads == index_reads + _lru_misses(50, pages, eng.bp.capacity(PageType.DATA))
