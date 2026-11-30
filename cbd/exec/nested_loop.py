"""Planejamento e execução do nested-loop. Camada 2, dono: P4.

Usa os cursores de access.py e as mesmas estatísticas na execução e no
estimador. D-P4-01 define a orientação automática e D-P4-02 limita o lote
externo em WORK. A junção entrega a saída em streaming.
"""

from contextlib import closing
from dataclasses import dataclass

from cbd.contracts import BufferFullError, Cost, JoinSide, Org, PageType, RecordTooLarge, TableStats
from cbd.exec.access import can_lookup, lookup, read_all
from cbd.exec.selection import _data_pages, _eq_parts, select_eq_cost


@dataclass(frozen=True)
class _Plan:
    outer: str
    left: JoinSide
    right: JoinSide
    left_stats: TableStats
    right_stats: TableStats
    indexed: bool


def _plan(eng, r, s, outer):
    if outer not in ("auto", "r", "s"):
        raise ValueError("outer deve ser 'auto', 'r' ou 's'")

    r_lookup, s_lookup = can_lookup(r), can_lookup(s)
    r_stats, s_stats = r.table.stats(), s.table.stats()
    if outer == "auto":
        # D-P4-01: escolhe apenas pelas estatísticas de tamanho e pelo caminho.
        if r_lookup != s_lookup:
            outer = "s" if r_lookup else "r"
        elif r_lookup:
            outer = "r" if r_stats.n_records <= s_stats.n_records else "s"
        else:
            outer = "r" if r_stats.n_blocks <= s_stats.n_blocks else "s"

    if outer == "r":
        plan = _Plan(outer, r, s, r_stats, s_stats, s_lookup)
    else:
        plan = _Plan(outer, s, r, s_stats, r_stats, r_lookup)
    if not plan.indexed and eng.M < 3:
        raise BufferFullError("nested-loop em blocos precisa de M >= 3")
    return plan


def _joined(plan, ext, inner):
    return ext + inner if plan.outer == "r" else inner + ext


def _indexed(plan, outer_key, info):
    with closing(read_all(plan.left)) as rows:
        for ext in rows:
            key = ext[outer_key]
            if key is None:
                continue
            if info is not None:
                info["passes"] += 1
            with closing(lookup(plan.right, key)) as matches:
                for inner in matches:
                    yield _joined(plan, ext, inner)


def _layout(schema, block_size):
    from cbd.records.codec import RecordCodec
    from cbd.records.slotted_page import SlottedPage

    codec = RecordCodec(schema)
    payload = block_size - SlottedPage.HEADER
    slot_size = payload - SlottedPage.max_record(block_size)

    def charge(row):
        return len(codec.encode(row)) + slot_size

    return payload, charge


def _scan_inner(plan, inner_key, groups, info):
    if info is not None:
        info["passes"] += 1
    with closing(read_all(plan.right)) as rows:
        for inner in rows:
            for ext in groups.get(inner[inner_key], ()):
                yield _joined(plan, ext, inner)


def _record_limit(pages, stats):
    # bfr = n_records / n_blocks. Divida uma vez, sem erro de ponto flutuante.
    # Sem estatísticas (tabela sem analyze), o lote fica só com o limite por bytes
    # (D-P4-02): um teto de 1 registro faria 1 passada no interno por registro externo.
    # LIMITAÇÃO: estatísticas desatualizadas, mas não vazias, ainda podem reduzir o lote.
    if stats.n_records <= 0 or stats.n_blocks <= 0:
        return None
    return max(1, pages * stats.n_records // stats.n_blocks)


def _block(eng, plan, outer_key, inner_key, info):
    payload, charge = _layout(plan.left.table.schema, eng.bp.block_size)
    with eng.bp.reserve_work(eng.M - 2) as pages, closing(read_all(plan.left)) as rows:
        record_limit = _record_limit(pages, plan.left_stats)
        groups = {}
        count, used_pages, occupied = 0, 1, 0
        for ext in rows:
            size = charge(ext)
            if size > payload:
                raise RecordTooLarge("Registro externo excede uma página de trabalho")

            # D-P4-02: contar slots e cabeçalhos, sem dividir registros.
            needs_page = occupied + size > payload
            if count == record_limit or (needs_page and used_pages == pages):
                # O registro que abriu o próximo lote ainda está no cursor DATA.
                yield from _scan_inner(plan, inner_key, groups, info)
                groups.clear()
                count, used_pages, occupied = 0, 1, 0
            elif needs_page:
                used_pages += 1
                occupied = 0

            count += 1
            occupied += size
            key = ext[outer_key]
            if key is not None:
                groups.setdefault(key, []).append(ext)

        if count:
            yield from _scan_inner(plan, inner_key, groups, info)


def nl_join(eng, r, s, outer="auto", info=None):
    """Produz tuplas na ordem r + s e libera os cursores ao fechar.

    Cada lote em WORK relê o interno uma vez. Quando o interno pode ser
    pesquisado, faz uma busca por chave externa não nula. A variante em
    blocos requer pelo menos três páginas WORK (BufferFullError).
    """
    plan = _plan(eng, r, s, outer)
    if info is not None:
        info.update(variant="indexed" if plan.indexed else "block", outer=plan.outer,
                    outer_blocks=plan.left_stats.n_blocks, passes=0)
    outer_key = plan.left.table.schema.idx(plan.left.column)
    inner_key = plan.right.table.schema.idx(plan.right.column)
    if plan.indexed:
        yield from _indexed(plan, outer_key, info)
    else:
        yield from _block(eng, plan, outer_key, inner_key, info)


def _inl_inner_reads(eng, plan, n, per_lookup, outer_blocks, max_repeats):
    table = plan.right.table
    bp = getattr(eng, "bp", None)
    if bp is None or getattr(table.data, "stats", None) is None or n == 0:
        return n * per_lookup, "sem reuso"
    # D-P4-08: as áreas do buffer são isoladas (D-P1-07). Numa área em que
    # todas as páginas que o INL pode tocar cabem (na DATA, também as do
    # externo), nada é expulso e cada página do interno é lida no máximo uma
    # vez. Senão, vale o custo de cache frio daquela área. O resultado continua
    # sendo um teto para o medido.
    areas = {}
    for accesses, pages, ptype in _eq_parts(table, plan.right.column, plan.right.path, n, max_repeats):
        if pages > 0:  # conjunto vazio (ex.: B+ sem folhas) não tem o que ler
            areas.setdefault(ptype, []).append((accesses, pages))
    total, kept = 0, []
    for ptype, parts in areas.items():
        distinct = sum(pages for _, pages in parts)
        if ptype is PageType.DATA:
            distinct += outer_blocks
        if distinct <= bp.capacity(ptype):
            total += sum(min(accesses, pages) for accesses, pages in parts)
            kept.append(ptype.name)
        else:
            total += sum(accesses for accesses, _ in parts)
    model = f"reuso em {', '.join(kept)}" if kept else "sem reuso: interno não cabe"
    return total, model


def nl_join_cost(eng, r, s, outer="auto"):
    """Estima as leituras e seeks. BNL sem reuso entre passadas.

    INL: D-P4-08, teto por área do buffer: onde tudo o que o INL toca cabe,
    cada página do interno é lida no máximo uma vez a partir do cache frio.
    Fora desse caso, limita os pedidos de página pela cardinalidade máxima.
    Sem `eng.bp` ou estatísticas físicas, usa a estimativa média do livro.
    """
    plan = _plan(eng, r, s, outer)
    outer_blocks = plan.left_stats.n_blocks
    if plan.indexed:
        n = plan.left_stats.n_records
        outer_data = plan.left.table.data
        if getattr(eng, "bp", None) is not None and getattr(outer_data, "stats", None) is not None:
            physical = outer_data.stats()
            if "records" in physical:
                n = physical["records"]
                outer_blocks = _data_pages(plan.left.table, physical)
        # D-P4-08: só restrições impostas pelo arquivo ou índice limitam
        # repetições a uma. O último analyze pode anteceder mutações.
        spec = outer_data.spec
        index = plan.left.table.indexes.get(plan.left.column)
        primary_unique = spec.org in (Org.HASH, Org.BTREE) and spec.key == plan.left.column and spec.unique
        unique = primary_unique or (index is not None and index.spec.unique)
        max_repeats = 1 if unique else n
        # A igualdade fornece a estimativa sem estatísticas físicas e de seeks.
        lookup_cost = select_eq_cost(eng, plan.right.table, plan.right.column,
                                    object(), plan.right.path)
        inner, model = _inl_inner_reads(eng, plan, n, lookup_cost.reads, outer_blocks, max_repeats)
        # D-P4-08: seeks continuam uma estimativa média, limitada pelas leituras.
        seeks = (None if lookup_cost.seeks is None else
                 min(int(outer_blocks > 0) + n * lookup_cost.seeks, outer_blocks + inner))
        return Cost(outer_blocks + inner, seeks=seeks,
                    formula=f"INL ({plan.outer} externo): {outer_blocks} + {inner:g} "
                            f"({n} buscas; {model})")

    inner_blocks = plan.right_stats.n_blocks
    work_pages = eng.M - 2
    record_limit = _record_limit(work_pages, plan.left_stats)
    n = plan.left_stats.n_records
    by_blocks = (outer_blocks + work_pages - 1) // work_pages
    by_records = 0 if record_limit is None else (n + record_limit - 1) // record_limit
    passes = max(by_blocks, by_records) if n else 0
    return Cost(outer_blocks + passes * inner_blocks, seeks=max(int(outer_blocks > 0), 2 * passes),
                formula=f"BNL ({plan.outer} externo): {outer_blocks} + {passes} × {inner_blocks}"
                        f" (por blocos: {by_blocks}; por registros: {by_records})")
