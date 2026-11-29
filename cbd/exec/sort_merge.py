"""Sort-merge PK→FK. Camada 2, dono P5.

Usa os cursores de access e external_sort e devolve pares em streaming.
Decisões D-P5-11/12: ordem B+ quando disponível e orçamento WORK dividido.
D-P5-13/17: custo por entrada; a leitura completa da B+ custa só as folhas e o
fetch do secundário tem dois regimes (arquivo cabe na área DATA ou não).
"""

from contextlib import ExitStack, closing
from dataclasses import dataclass
from math import ceil
from typing import Iterator

from cbd.contracts import Cost, JoinSide, NotApplicable, Org, PageType, Path, Record
from cbd.exec.access import can_order, read_all, read_ordered
from cbd.exec.external_sort import external_sort, external_sort_cost


@dataclass(frozen=True)
class _Input:
    side: JoinSide
    column: int
    ordered: bool
    blocks: int
    records: int


def _input(side):
    stats = side.table.stats()
    return _Input(side, side.table.schema.idx(side.column), can_order(side),
                  stats.n_blocks, stats.n_records)


def _plan(eng, r, s):
    rf = r.table.schema.get(r.column)
    sf = s.table.schema.get(s.column)
    if not rf.unique and not sf.unique:
        raise NotApplicable("sort-merge requer ao menos um lado UNIQUE na chave")
    if rf.ftype != sf.ftype:
        raise NotApplicable("sort-merge requer colunas do mesmo tipo")
    left, right = _input(r), _input(s)
    sorts = int(not left.ordered) + int(not right.ordered)
    pages = eng.M // sorts if sorts else 0
    # D-P5-11: os dois cursores de ordenação podem ficar ativos ao mesmo tempo.
    if sorts and pages < 3:
        raise NotApplicable(f"sort-merge requer M >= {3 * sorts} para {sorts} ordenações")
    return left, right, rf.unique, pages


def _stream(eng, entry, pages, info):
    if entry.ordered:
        cursor = read_ordered(entry.side)
    else:
        cursor = external_sort(eng, read_all(entry.side), entry.side.table.schema,
                               entry.side.column, n_blocks_hint=entry.blocks,
                               mem=pages, info=info)
    with closing(cursor):
        for record in cursor:
            if record[entry.column] is not None:
                yield record


def sort_merge_join(eng, r: JoinSide, s: JoinSide, info=None) -> Iterator[Record]:
    """Emite r_rec+s_rec para cada chave igual, ignorando None.

    O orçamento, em páginas WORK, é dividido entre as entradas que ordenamos.
    Levanta NotApplicable para tipos distintos, nenhum lado UNIQUE, caminho
    inválido ou memória insuficiente para os sorts. Um percurso B+ completo
    visita só as folhas (D-P5-17). Sort externo também usa temporários.
    """
    left, right, master_is_r, pages = _plan(eng, r, s)
    sorts = ({}, {})
    if info is not None:
        variant = ("ordered" if left.ordered and right.ordered else
                   "sort-one" if left.ordered or right.ordered else "sort-both")
        info.update(variant=variant, sorted_r=not left.ordered, sorted_s=not right.ordered,
                    index_used=left.ordered or right.ordered, mem_each=pages)
    try:
        with ExitStack() as cursors:
            a = cursors.enter_context(closing(_stream(eng, left, pages, sorts[0])))
            b = cursors.enter_context(closing(_stream(eng, right, pages, sorts[1])))
            ra, sb = next(a, None), next(b, None)
            while ra is not None and sb is not None:
                rk, sk = ra[left.column], sb[right.column]
                if rk < sk:
                    ra = next(a, None)
                elif sk < rk:
                    sb = next(b, None)
                elif rk == sk:
                    yield ra + sb
                    # D-P5-12: o cursor UNIQUE fica parado para o próximo detalhe.
                    if master_is_r:
                        sb = next(b, None)
                    else:
                        ra = next(a, None)
                else:
                    # FLOAT não ordenável, e.g. NaN, não é chave PK/FK do escopo.
                    raise NotApplicable("chaves do sort-merge precisam de ordem total")
    finally:
        if info is not None:
            info.update(passes=sum(s.get("passes", 0) for s in sorts),
                        runs=sum(s.get("runs", 0) for s in sorts))


def _fetch_misses(n, pages, frames):
    """Faltas de n acessos aleatórios a `pages` páginas com `frames` quadros LRU.

    D-P5-17: modelo de referências independentes. As primeiras min(n, pages)
    leituras são obrigatórias; depois, a chance de acerto é frames/pages. Se o
    arquivo cabe, cada página é lida uma vez; se é muito maior, ≈ n.
    """
    first = min(n, pages)
    if pages <= frames:
        return first
    return first + (n - first) * (1 - frames / pages)


def _input_cost(eng, entry, pages):
    side = entry.side
    if not entry.ordered:
        return external_sort_cost(eng, entry.blocks, mem=pages)
    # D-P5-17: range(None, None) parte do first_leaf do metadado (D-P3-14) e
    # visita só folhas; não há descida da raiz a cobrar.
    if side.path is Path.PRIMARY:
        stats = getattr(side.table.data, "stats", None)
        leaves = stats()["leaf_blocks"] if stats is not None else entry.blocks
        return Cost(leaves, formula=f"primário B+: {leaves} folhas")
    stats = side.table.indexes[side.column].stats()
    leaves, postings = stats["leaf_blocks"], stats["overflow_blocks"]
    # D-P5-17: o RID é físico em heap, hash e B+ (D-P2-10, D-P3-04): cada
    # ponteiro custa no máximo uma página. Na B+, o fetch vai direto à folha.
    refs = stats.get("references", entry.records)
    data_stats = getattr(side.table.data, "stats", None)
    if data_stats is None:
        # Sem tamanho do arquivo, só o pior caso do livro: um acesso por ponteiro.
        fetches, model = refs, "teto sem reuso"
    else:
        data = data_stats()
        if side.table.data.spec.org is Org.BTREE:
            data_pages = data["leaf_blocks"]
        else:
            data_pages = data["blocks"] - data["meta_blocks"]
        # D-P5-17: um quadro DATA fica para o cursor do outro lado.
        # LIMITAÇÃO: as páginas DATA do outro lado (folhas de uma B+ primária,
        # outro heap) também disputam a área; perto da fronteira o real é maior.
        frames = eng.bp.capacity(PageType.DATA) - 1
        fetches = ceil(_fetch_misses(refs, data_pages, frames))
        model = f"LRU aleatório: {data_pages} páginas, {frames} quadros"
    reads = leaves + postings + fetches
    return Cost(reads, formula=f"secundário B+: {leaves}+{postings}+{fetches} fetches ({refs} ponteiros; {model})")


def sort_merge_join_cost(eng, r, s) -> Cost:
    """Estima blocos pela leitura dos caminhos e sorts, sem materializar saída.

    Usa o mesmo orçamento do operador. As fórmulas supõem consumo completo.
    Só o fetch do secundário modela reuso no buffer (D-P5-17); o resto não.
    Levanta os mesmos NotApplicable do plano.
    """
    left, right, _, pages = _plan(eng, r, s)
    a, b = _input_cost(eng, left, pages), _input_cost(eng, right, pages)
    seeks = None if a.seeks is None or b.seeks is None else a.seeks + b.seeks
    return Cost(a.reads + b.reads, a.writes + b.writes, seeks,
                f"sort-merge, mem={pages}: r [{a.formula}] + s [{b.formula}]")
