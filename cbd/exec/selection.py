"""Seleção por igualdade e faixa. Camada 2, dono: P4.

Usa os cursores DataFile e Index e a reserva WORK. Os caminhos de acesso
seguem a arquitetura §7.1 e os custos de referência seguem o guia P4 §4.
"""

from contextlib import closing, nullcontext
from datetime import date
from itertools import islice
from math import ceil

from cbd.contracts import BufferFullError, Cost, IndexKind, JoinSide, NotApplicable, Org, PageType, Path
from cbd.exec.access import can_lookup, fetch_cost, lookup, read_all


def _access(table, column, path, *, ordered=False):
    field = table.schema.get(column)
    side = JoinSide(table, column, path)
    can_lookup(side)  # Valida que o caminho pedido existe.
    if path is Path.SCAN:
        return side, "scan-stop" if field.unique and not ordered else "scan"

    if path is Path.PRIMARY:
        is_hash = table.data.spec.org is Org.HASH
    else:
        is_hash = table.indexes[column].spec.kind is IndexKind.HASH
    if ordered and is_hash:
        raise NotApplicable(f"{table.name}.{column}: hash não fornece busca por faixa")
    return side, f"{path.value.lower()}-{'hash' if is_hash else 'btree'}"


def _cursor(source):
    return closing(source) if hasattr(source, "close") else nullcontext(source)


def _report(rows, info, variant, *, sorted_ptrs=False):
    if info is not None:
        info.update(variant=variant, matches=0, sort_ptrs_applied=False)
    with _cursor(rows):
        for count, row in enumerate(rows, 1):
            if info is not None:
                info.update(matches=count, sort_ptrs_applied=sorted_ptrs)
            yield row


def _scan_eq(side, value, stop_first):
    idx = side.table.schema.idx(side.column)
    with closing(read_all(side)) as rows:
        for row in rows:
            if row[idx] == value:
                yield row
                if stop_first:
                    return


def _starts_after(lo, hi, lo_inc, hi_inc):
    return lo is not None and hi is not None and (
        lo > hi or (lo == hi and not (lo_inc and hi_inc))
    )


def _in_range(value, lo, hi, lo_inc, hi_inc):
    return value is not None and (
        lo is None or value > lo or (lo_inc and value == lo)
    ) and (hi is None or value < hi or (hi_inc and value == hi))


def _scan_range(side, lo, hi, lo_inc, hi_inc):
    idx = side.table.schema.idx(side.column)
    with closing(read_all(side)) as rows:
        for row in rows:
            if _in_range(row[idx], lo, hi, lo_inc, hi_inc):
                yield row


def _primary_range(side, lo, hi, lo_inc, hi_inc):
    idx = side.table.schema.idx(side.column)
    with _cursor(side.table.data.range(lo, hi, lo_inc, hi_inc)) as rows:
        for _, row in rows:
            if row[idx] is not None:
                yield row


def _can_sort_ptrs(side, requested):
    # D-P4-06: a B+ do P3 também devolve RID físico (D-P3-04), então ordenar
    # os ponteiros por (bloco, slot) agrupa os acessos à mesma folha.
    return requested and side.path is Path.SECONDARY


def _fetch(eng, data, pointers, sort_ptrs):
    if not sort_ptrs:
        for ptr in pointers:
            yield data.fetch(ptr)
        return

    per_page = eng.bp.block_size // data.ptr_size
    if eng.M < 1 or per_page < 1:
        raise BufferFullError("sort_ptrs precisa de espaço WORK para os ponteiros")
    with eng.bp.reserve_work(eng.M) as pages:
        while batch := list(islice(pointers, pages * per_page)):
            batch.sort(key=lambda ptr: (ptr.block, ptr.slot))
            for ptr in batch:
                yield data.fetch(ptr)
            batch.clear()  # Libera o lote anterior antes de montar o próximo.


def _secondary(eng, side, bounds, sort_ptrs, *, ordered=False):
    data = side.table.data
    index = side.table.indexes[side.column]
    if ordered:
        with _cursor(index.range(*bounds)) as entries:
            yield from _fetch(eng, data, (ptr for key, ptr in entries if key is not None), sort_ptrs)
    else:
        with _cursor(index.search(*bounds)) as pointers:
            yield from _fetch(eng, data, pointers, sort_ptrs)


def select_eq(eng, table, column, value, path, sort_ptrs=False, info=None):
    """Filtra por igualdade SQL, em streaming, usando o caminho explícito.

    SCAN lê até todos os blocos. Índices usam uma busca e, no secundário,
    um fetch por ponteiro. Levanta NotApplicable se o caminho não existir.
    """
    side, variant = _access(table, column, path)
    sorted_ptrs = _can_sort_ptrs(side, sort_ptrs)
    if value is None:
        rows = ()
    elif path is Path.SCAN:
        rows = _scan_eq(side, value, variant == "scan-stop")
    elif sorted_ptrs:
        rows = _secondary(eng, side, (value,), sorted_ptrs)
    else:
        rows = lookup(side, value)
    yield from _report(rows, info, variant, sorted_ptrs=sorted_ptrs)


def select_range(eng, table, column, lo, hi, lo_inc=True, hi_inc=True,
                 path=Path.SCAN, sort_ptrs=False, info=None):
    """Filtra no intervalo inclusivo/exclusivo informado. None abre um extremo.

    Usa scan ou faixa B+. Cada ponteiro secundário exige um fetch. Hash
    por faixa ou um caminho incompatível levanta NotApplicable.
    """
    side, variant = _access(table, column, path, ordered=True)
    bounds = lo, hi, lo_inc, hi_inc
    sorted_ptrs = _can_sort_ptrs(side, sort_ptrs)
    if _starts_after(*bounds):
        rows = ()
    elif path is Path.SCAN:
        rows = _scan_range(side, *bounds)
    elif path is Path.PRIMARY:
        rows = _primary_range(side, *bounds)
    else:
        rows = _secondary(eng, side, bounds, sorted_ptrs, ordered=True)
    yield from _report(rows, info, variant, sorted_ptrs=sorted_ptrs)


def _depth(stats):
    return stats["levels"]


def _bucket(stats):
    return 1 + stats["overflow_blocks"] / max(1, stats["buckets"])


def _lru_misses(n, pages, frames):
    """Faltas de n acessos aleatórios a `pages` páginas com `frames` quadros LRU.

    D-P4-07: modelo de referências independentes (o mesmo da D-P5-17). As
    primeiras min(n, pages) leituras são obrigatórias; depois, a chance de
    acerto é frames/pages. Se cabe, cada página é lida uma vez; se é muito
    maior que o buffer, quase todo acesso vira leitura.
    """
    if n <= 0 or pages <= 0:
        return 0
    first = min(n, pages)
    if pages <= frames:
        return first
    return first + (n - first) * (1 - frames / pages)


def _data_pages(table, data=None):
    """Páginas do arquivo de dados que um fetch por RID pode ler."""
    if data is None:
        data = table.data.stats()
    if table.data.spec.org is Org.BTREE:
        return data["leaf_blocks"]        # internos ficam na área INDEX
    return data["blocks"] - data["meta_blocks"]


def _fetch_reads(eng, table, accesses):
    """Leituras de `accesses` fetches aleatórios no arquivo de dados.

    D-P4-07: sem `eng`, o pior caso do livro (um bloco por ponteiro). Com
    `eng`, o modelo LRU de `_lru_misses` sobre as páginas de dados e os
    quadros da área DATA.
    """
    reads = accesses * fetch_cost(table)
    bp = getattr(eng, "bp", None)
    if bp is None or getattr(table.data, "stats", None) is None:
        return reads, "sem reuso"
    pages, frames = _data_pages(table), bp.capacity(PageType.DATA)
    return _lru_misses(reads, pages, frames), f"LRU: {pages} páginas, {frames} quadros"


def _eq_parts(table, column, path, probes=1, repeats=1):
    """Limita os pedidos de página do INL usando as estatísticas da carga.

    Retorna (pedidos totais, páginas do conjunto, área) para cada conjunto
    disjunto. Probes limita o total de buscas e repeats, as buscas da mesma
    chave. O cálculo não executa buscas nem lê páginas.
    """
    data = table.data.stats()
    if path is Path.PRIMARY:
        if table.data.spec.org is Org.HASH:
            longest = 1 + data.get("max_chain", data["overflow_blocks"])
            return [(probes * longest, data["blocks"] - data["meta_blocks"], PageType.DATA)]
        leaf_pages = data["leaf_blocks"]
        if table.data.spec.unique:
            # Uma busca sem resultado pode passar para a folha seguinte.
            leaf_requests = probes * min(2, leaf_pages)
        else:
            # Cada folha entre as duas pontas contém exclusivamente a chave
            # buscada. Some essas folhas até repeats vezes, mais duas pontas
            # por busca (incluindo buscas sem resultado).
            leaf_requests = min(probes * leaf_pages, repeats * leaf_pages + 2 * probes)
        upper = max(0, _depth(data) - 1)
        internal_pages = data["blocks"] - data["meta_blocks"] - leaf_pages
        return [(probes * upper, internal_pages, PageType.INDEX),
                (leaf_requests, leaf_pages, PageType.DATA)]

    secondary = table.indexes[column]
    index = secondary.stats()
    # D-P4-08: stats do arquivo refletem insert/delete. A distribuição
    # do último analyze pode estar defasada mesmo com a mesma cardinalidade.
    records = data["records"]
    matches = min(1, records) if secondary.spec.unique else records
    index_pages = index["blocks"] - index["meta_blocks"]
    if secondary.spec.kind is IndexKind.HASH:
        index_reads = 1 + index.get("max_chain", index["overflow_blocks"])
        parts = [(probes * index_reads, index_pages, PageType.INDEX)]
    else:
        aux_pages = index["overflow_blocks"]
        tree_reads = max(0, _depth(index) - 1) + min(2, index["leaf_blocks"])
        # Um grupo pode começar no meio de uma auxiliar. As demais
        # auxiliares do grupo começam com essa chave, até repeats vezes.
        aux_reads = min(probes * min(aux_pages, matches), repeats * aux_pages + probes)
        parts = [(probes * tree_reads, index_pages - aux_pages, PageType.INDEX),
                 (aux_reads, aux_pages, PageType.INDEX)]

    fetches = min(probes * matches, repeats * records)
    parts.append((fetches * fetch_cost(table), _data_pages(table, data), PageType.DATA))
    return parts


def _result_leaves(matches, bfr):
    return max(1, ceil(matches / bfr)) if bfr > 0 else 1


def _range_share(stats, column, lo, hi, lo_inc, hi_inc):
    low, high = stats.min.get(column), stats.max.get(column)
    if low is None or high is None:
        return 0.0
    if low == high:
        return float(_in_range(low, lo, hi, lo_inc, hi_inc))
    start = low if lo is None else max(low, lo)
    end = high if hi is None else min(high, hi)
    if start > end:
        return 0.0
    if start == end:
        matches = _in_range(start, lo, hi, lo_inc, hi_inc)
        return int(matches) / max(1, stats.distinct.get(column, 1))

    if isinstance(low, date):
        low, high, start, end = (bound.toordinal() for bound in (low, high, start, end))
    elif isinstance(low, str):
        encoded = [bound.encode("utf-8") for bound in (low, high, start, end)]
        width = max(map(len, encoded))
        low, high, start, end = (int.from_bytes(bound.ljust(width, b"\0"), "big") for bound in encoded)
    return max(0.0, (end - start) / (high - low)) if high > low else 0.0


def select_eq_cost(eng, table, column, value, path):
    """Estima leituras em blocos para igualdade sem reuso entre buscas.

    No secundário, os fetches seguem D-P4-07 (reuso no buffer quando há `eng`).
    """
    _, variant = _access(table, column, path)
    if value is None:
        return Cost(0, seeks=0, formula="Igualdade com NULL não lê blocos")
    stats = table.stats()
    unique = table.schema.get(column).unique
    distinct = max(1, stats.distinct.get(column, 0))
    matches = min(1, stats.n_records) if unique else stats.n_records / distinct
    if path is Path.SCAN:
        b = stats.n_blocks
        return Cost(b / 2 if unique else b, seeks=int(b > 0), formula=f"A1: {b}{'/2' if unique else ''}")
    if path is Path.PRIMARY:
        data_stats = table.data.stats()
        if variant == "primary-hash":
            # A busca lê a cadeia inteira do bucket; as repetições já estão nela, então
            # o resultado só aumenta o custo se ocupar mais blocos que a cadeia média.
            chain = _bucket(data_stats)
            leaves = 1 if unique else _result_leaves(matches, stats.bfr)
            # max_chain (P2) conta os blocos de overflow da maior cadeia, sem o primário.
            largest_chain = 1 + data_stats.get("max_chain", data_stats["overflow_blocks"])
            reads = min(max(chain, leaves), largest_chain)
            return Cost(reads, seeks=reads,
                        formula=f"Hash: min(max({chain:g}, {leaves}), cadeia máxima {largest_chain})")
        depth = _depth(data_stats)
        # D-P4-08: a estimativa média de A3 inclui uma folha de fronteira.
        leaves = 1 if unique else _result_leaves(matches, stats.bfr) + 1
        leaves = min(leaves, data_stats.get("leaf_blocks", leaves))
        return Cost(max(0, depth - 1) + leaves, seeks=depth,
                    formula=f"A{'2' if unique else '3'}: {max(0, depth - 1)} + {leaves}")

    index_stats = table.indexes[column].stats()
    if variant == "secondary-hash":
        index_reads = _bucket(index_stats)
    else:
        # D-P4-05: os RIDs de cada chave ficam em páginas auxiliares (D-P3-08);
        # uma busca com resultado lê ao menos uma delas.
        aux = index_stats["overflow_blocks"]
        index_reads = _depth(index_stats) + (max(1, ceil(aux / distinct)) if aux else 0)
    fetches, model = _fetch_reads(eng, table, matches)
    reads = index_reads + fetches
    return Cost(reads, seeks=reads, formula=f"A4: índice {index_reads:g} + {fetches:g} fetches ({matches:g} ponteiros; {model})")


def select_range_cost(eng, table, column, lo, hi, lo_inc=True, hi_inc=True, path=Path.SCAN):
    """Estima os blocos da faixa, assumindo valores uniformes e fetch convencional."""
    _access(table, column, path, ordered=True)
    if _starts_after(lo, hi, lo_inc, hi_inc):
        return Cost(0, seeks=0, formula="Intervalo vazio não lê blocos")
    stats = table.stats()
    if path is Path.SCAN:
        return Cost(stats.n_blocks, seeks=int(stats.n_blocks > 0), formula=f"A1: {stats.n_blocks}")
    share = _range_share(stats, column, lo, hi, lo_inc, hi_inc)
    matches = stats.n_records * share
    if path is Path.PRIMARY:
        depth = _depth(table.data.stats())
        leaves = _result_leaves(matches, stats.bfr)
        return Cost(depth - 1 + leaves, seeks=depth,
                    formula=f"A5: {depth} - 1 + {leaves} folhas ({matches:g} registros uniformes)")

    index_stats = table.indexes[column].stats()
    depth = _depth(index_stats)
    leaves = max(1, ceil(index_stats["leaf_blocks"] * share))
    postings = index_stats["overflow_blocks"] * share
    fetches, model = _fetch_reads(eng, table, matches)
    return Cost(depth - 1 + leaves + postings + fetches, seeks=depth + postings + fetches,
                formula=f"A6: {depth} - 1 + {leaves} folhas + {postings:g} blocos de ponteiros"
                        f" + {fetches:g} fetches ({matches:g} ponteiros; {model})")
