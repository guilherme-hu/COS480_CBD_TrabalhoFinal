"""Persistência e construção comuns da B+ (P3), D-P3-04…13.

SKS §§14.3.1/14.4.4. Metadados BPT1, carga por níveis e recursos do plano
atual §4.5–4.7. Somente o buffer acessa bytes de disco; até dois pins próprios
na construção. Estatísticas D13 e consultas D14 implementadas; expected_height continua L05.
"""
from dataclasses import replace

from cbd.contracts import BufferFullError, NotApplicable, PageType, RID, RecordTooLarge
from cbd.files.btree_node import _InternalPage, _TreeMeta
from cbd.records.slotted_page import SlottedPage


def _pending(gaps, behavior):
    """Falha explícita de desenvolvimento, não política final de API (L05)."""
    raise NotImplementedError(
        f"P3: {behavior}; pendente {gaps}. "
        "Ver docs/implementacao/P3_arvore_bplus.md §8 e mapa de decisões: "
        "https://app.notion.com/p/4269ab021b6d81508de1d7317021236f"
    )


def _read_only(operation):
    """D-P3-01: recusar manutenção sem consumir entrada ou acessar páginas."""
    raise NotApplicable(f"B+ somente leitura após bulk loading: {operation} não disponível")


def _descend(bp, fid, ptype, root, height, key, separator_size):
    """Bloco da folha para uma chave completa, com raiz/altura fornecidas.

    Altura inclui folhas e deve ser positiva. Mantém no máximo 1 pin;
    custo frio = height−1 blocos internos; não lê a folha retornada.
    Não abre árvore nem valida metadados; ptype é dado pelo chamador.
    A árvore real usa INDEX nos internos, conforme D12.
    """
    if height < 1 or root < 1 or len(key) != separator_size:
        raise ValueError("contexto de descida inválido")
    block = root
    for _ in range(height - 1):
        with bp.page(fid, block, ptype) as page:
            block = _InternalPage(page.data, separator_size).child_for(key)
    return block


def _fetch_primary(bp, fid, ptype, ptr, entries):
    """RID válido → registro, inclusive NOT UNIQUE; 1 página, no máximo 1 pin.

    D-P3-04/07. entries fornece perfil explicitamente, sem abrir bloco 1.
    Não define API de referência inválida: L05; slot apagado é recusado aqui
    com ValueError interno. Retorna tuple do codec, nunca view da página.
    """
    with bp.page(fid, ptr.block, ptype) as page:
        raw = SlottedPage(page.data).get(ptr.slot)
        if raw is None:
            raise ValueError("RID aponta para slot apagado")
        return entries.decode(raw)


def expected_height(n_entries: int, fanout: int, fill: float) -> int:
    """Esqueleto da assinatura existente; estimativa pública ainda depende de L05.

    Não assumir que n_entries significa folhas nem preencher com altura 0/1.
    """
    _pending("L05", "fórmula de altura estimada e significado das entradas")


class _TreeStorage:
    """Ciclo de vida comum real dos três perfis, D10/D12; sem API pública nova."""

    def __init__(self, bp, name, context, entries):
        context.validate()
        k = context.key_size + (4 if context.profile == 2 else 0)
        if _InternalPage(bytearray(bp.block_size), k).max_children < 2:
            raise RecordTooLarge("separador não permite dois filhos num interno")
        self.bp, self.name, self.context, self.entries = bp, name, context, entries
        self.meta, self.fid, self.invalid = replace(context), None, False
        self.k = k
        self.leaf_type = PageType.INDEX if context.profile == 3 else PageType.DATA

    def require_open(self):
        if self.fid is None or self.invalid or not self.bp.fm.is_open(self.fid):
            raise RuntimeError("arquivo B+ fechado ou inválido")

    def create(self):
        # create é só para arquivo novo; não truncar arquivo alheio/residente.
        if self.bp.fm.exists(self.name):
            raise FileExistsError(self.name)
        self.fid = self.bp.fm.create(self.name)
        try:
            self._new_meta()
        except Exception:
            self.bp.drop_file(self.fid)
            self.bp.fm.delete(self.fid)
            self.fid = None
            raise

    def _new_meta(self):
        self.meta = replace(self.context)
        raw = self.meta.encode()
        page = self.bp.new_page(self.fid, PageType.INDEX)
        try:
            if page.bno != 1:
                raise ValueError("meta B+ deve ocupar bloco1")
            page.data[:len(raw)] = raw
            page.mark_dirty()
        finally:
            self.bp.unpin(page)

    def open(self):
        # P1 reutiliza fid se o nome está aberto. Sua coleção pública de
        # contadores por arquivo enumera fids conhecidos; is_open/name_of não
        # fazem I/O. Não acessar _by_name nem fechar objeto de outro chamador.
        fm = self.bp.fm
        already_open = any(fm.is_open(fid) and fm.name_of(fid) == self.name
                           for fid in fm.io_by_file)
        self.fid = self.bp.fm.open(self.name)
        try:
            with self.bp.page(self.fid, 1, PageType.INDEX) as page:
                self.meta = _TreeMeta.decode(page.data, self.context)
            m = self.meta
            if self.bp.fm.n_blocks(self.fid) != 1 + m.n_leaf_pages + m.n_internal_pages + m.n_aux_pages:
                raise ValueError("contagens BPT1 incompatíveis com blocos ocupados")
            if m.root and not all(self.bp.fm.is_valid_block(self.fid, b)
                                  for b in (m.root, m.first_leaf)):
                raise ValueError("raiz/primeira folha BPT1 não alocada")
        except Exception:
            if not already_open:
                self.bp.close_file(self.fid)
            self.fid = None
            raise

    def write_meta(self, meta):
        raw = meta.encode()  # validar antes de modificar a página/meta publicada.
        with self.bp.page(self.fid, 1, PageType.INDEX) as page:
            page.data[:len(raw)] = raw
            page.mark_dirty()
        self.meta = meta

    def stats(self):
        """D13: resumo exato da árvore aberta; zero I/O/requests, O(altura).

        Contagens vêm de D10/P1. Distribuição dos níveis é própria da carga
        densa D11/D12; não inferir folhas pela capacidade dos registros.
        ValueError para resumo incoerente, RuntimeError se fechado/inválido.
        """
        self.require_open()
        m = self.meta
        m.validate()
        blocks = self.bp.fm.n_blocks(self.fid)
        if blocks != 1 + m.n_leaf_pages + m.n_internal_pages + m.n_aux_pages:
            raise ValueError("contagens BPT1 incompatíveis com blocos ocupados")
        sizes = [m.n_leaf_pages] if m.n_leaf_pages else []
        fanout = _InternalPage(bytearray(self.bp.block_size), self.k).max_children
        while sizes and sizes[-1] > 1:
            sizes.append((sizes[-1] + fanout - 1) // fanout)
        if len(sizes) != m.height or sum(sizes[1:]) != m.n_internal_pages:
            raise ValueError("níveis BPT1 incompatíveis com construção D11/D12")
        result = dict(blocks=blocks, records=m.n_leaf_entries, levels=m.height,
                      leaf_blocks=m.n_leaf_pages, overflow_blocks=m.n_aux_pages,
                      buckets=0, meta_blocks=1, internal_blocks=m.n_internal_pages,
                      references=m.n_references)
        result.update((f"level_{i}_blocks", count)
                      for i, count in enumerate(reversed(sizes), 1))
        return result

    def close(self):
        """Flush/fechamento pelo buffer, sem regravar meta imutável; idempotente."""
        if self.fid is not None:
            self.bp.close_file(self.fid)
            self.fid = None

    def begin_load(self):
        self.require_open()
        if self.meta.n_leaf_entries or self.bp.fm.n_blocks(self.fid) != 1:
            raise ValueError("bulk_load exige árvore B+ vazia válida")
        # D12: validação nominal antes de consumir entrada/gravar páginas.
        areas = (PageType.INDEX,) if self.context.profile == 3 else (PageType.INDEX, PageType.DATA)
        if any(self.bp.capacity(area) < 2 for area in areas):
            raise BufferFullError("construção B+ exige dois frames por área utilizada")

    def reset_failed_load(self, original):
        """D12: só chamar depois de liberar pins da tentativa iniciada vazia."""
        try:
            self.bp.drop_file(self.fid)
            self.bp.fm.delete(self.fid)
            self.fid = self.bp.fm.create(self.name)
            self._new_meta()
        except Exception as cleanup:
            self.invalid = True
            original.add_note(f"P3: limpeza da carga também falhou: {cleanup!r}; objeto inválido")
            raise original from cleanup

    def minimum(self, block, height):
        """Mínimo da subárvore, child0 até folha; um pin, D06/D12."""
        for _ in range(height - 1):
            with self.bp.page(self.fid, block, PageType.INDEX) as page:
                block = _InternalPage(page.data, self.k).child(0)
        with self.bp.page(self.fid, block, self.leaf_type) as page:
            return self.entries.order_key(SlottedPage(page.data).get(0))

    def leaf_children(self, first):
        """Um descritor por vez, sem yield com pin preso ao consumidor."""
        block = first
        while block:
            with self.bp.page(self.fid, block, self.leaf_type) as page:
                sp = SlottedPage(page.data)
                key, following = self.entries.order_key(sp.get(0)), sp.next
            yield block, key
            block = following

    def internal_children(self, first, count, height):
        for block in range(first, first + count):
            yield block, self.minimum(block, height)

    def build_parents(self, first_leaf, leaf_count):
        """Bottom-up D11/D12. Intervalo só nos níveis internos recém-alocados."""
        if not leaf_count:
            return 0, 0, 0
        first, count, height, total = first_leaf, leaf_count, 1, 0
        fanout = _InternalPage(bytearray(self.bp.block_size), self.k).max_children
        while count > 1:
            source = (self.leaf_children(first) if height == 1 else
                      self.internal_children(first, count, height))
            children, separators = [], []
            start = previous = tail = n_pages = 0

            def output():
                nonlocal start, previous, tail, n_pages
                page = self.bp.new_page(self.fid, PageType.INDEX)
                try:
                    if tail and page.bno != tail + 1:
                        raise ValueError("nível interno alocado fora de sequência")
                    _InternalPage(page.data, self.k).write(children, separators)
                    page.mark_dirty()
                    previous, tail = tail, page.bno
                    start = start or tail
                    n_pages += 1
                finally:
                    self.bp.unpin(page)

            for child, key in source:
                if children:
                    separators.append(key)
                children.append(child)
                if len(children) == fanout:
                    output()
                    children, separators = [], []
            if children:
                output()
            if n_pages > 1:
                self._repair_internals(previous, tail, height, fanout)
            first, count = start, n_pages
            total += n_pages
            height += 1
        return first, height, total

    def _repair_internals(self, previous, tail, child_height, fanout):
        # Ler ligação ANTES de pin(ar) o par; não exigir terceira página.
        with self.bp.page(self.fid, tail, PageType.INDEX) as page:
            node = _InternalPage(page.data, self.k)
            if node.count + 1 >= (fanout + 1) // 2:
                return
            first_child = node.child(0)
        bridge = self.minimum(first_child, child_height)
        with self.bp.page(self.fid, previous, PageType.INDEX) as left:
            with self.bp.page(self.fid, tail, PageType.INDEX) as right:
                a, b = _InternalPage(left.data, self.k), _InternalPage(right.data, self.k)
                children = ([a.child(i) for i in range(a.count + 1)] +
                            [b.child(i) for i in range(b.count + 1)])
                keys = ([a.separator(i) for i in range(a.count)] + [bridge] +
                        [b.separator(i) for i in range(b.count)])
                split = len(children) // 2
                a.write(children[:split], keys[:split - 1])
                b.write(children[split:], keys[split:])
                left.mark_dirty()
                right.mark_dirty()

    def finish_load(self, leaves, n_entries, auxiliary=None, n_references=0):
        root, height, internals = self.build_parents(leaves.first, leaves.pages)
        meta = replace(self.context, root=root, height=height, first_leaf=leaves.first,
                       n_leaf_pages=leaves.pages, n_internal_pages=internals,
                       n_leaf_entries=n_entries,
                       n_aux_pages=auxiliary.pages if auxiliary else 0,
                       n_references=n_references)
        self.write_meta(meta)

    def leaf_entries(self):
        """Slots ordenados; um pin por página, finally do with no abandono."""
        self.require_open()
        block = self.meta.first_leaf
        while block:
            with self.bp.page(self.fid, block, self.leaf_type) as page:
                sp = SlottedPage(page.data)
                for slot in range(sp.n_slots()):
                    yield RID(block, slot), bytes(sp.get(slot))
                block = sp.next

    def selected_entries(self, lo, hi, lo_inc=True, hi_inc=True):
        """D14: limites já codificados do campo, sem o desempate interno.

        Um pin de folha por cursor; cópia de uma entrada por yield. Sem limite
        inferior começa na primeira folha, evitando internos desnecessários.
        """
        self.require_open()
        if not self.meta.root or (lo is not None and hi is not None and
                (lo > hi or (lo == hi and not (lo_inc and hi_inc)))):
            return
        block = self.meta.first_leaf
        if lo is not None:
            target = lo
            if self.context.profile == 2:
                # IDs persistidos começam em1. Sentinelas só na consulta;
                # filtro pelo campo ainda exclui todo o grupo no limite aberto.
                target += (0 if lo_inc else 0xFFFFFFFF).to_bytes(4, 'big')
            block = _descend(self.bp, self.fid, PageType.INDEX,
                             self.meta.root, self.meta.height, target, self.k)
        while block:
            with self.bp.page(self.fid, block, self.leaf_type) as page:
                sp = SlottedPage(page.data)
                left, right = 0, sp.n_slots()
                if lo is not None:
                    while left < right:
                        mid = (left + right) // 2
                        key = self.entries.order_key(sp.get(mid))[:self.meta.key_size]
                        if key < lo or (key == lo and not lo_inc):
                            left = mid + 1
                        else:
                            right = mid
                for slot in range(left, sp.n_slots()):
                    raw = bytes(sp.get(slot))
                    key = self.entries.order_key(raw)[:self.meta.key_size]
                    if hi is not None and (key > hi or (key == hi and not hi_inc)):
                        return
                    yield RID(block, slot), raw
                    if hi is not None and key == hi and self.context.profile != 2:
                        return  # apenas uma entrada deste campo nestes perfis.
                block = sp.next


class _SlottedWriter:
    """Saída sequencial D07–D12, sem manter pin entre append(s). Estado O(1)."""

    def __init__(self, storage, ptype):
        self.storage, self.ptype = storage, ptype
        self.first = self.previous = self.tail = self.pages = 0

    def append(self, raw):
        t = self.storage
        if len(raw) > SlottedPage.max_record(t.bp.block_size):
            raise RecordTooLarge("entrada não cabe numa slotted page")
        if self.tail:
            with t.bp.page(t.fid, self.tail, self.ptype) as page:
                sp = SlottedPage(page.data)
                slot = sp.n_slots()
                if sp.insert_at(slot, raw):
                    page.mark_dirty()
                    return RID(self.tail, slot)
        page = t.bp.new_page(t.fid, self.ptype)
        try:
            sp = SlottedPage(page.data)
            sp.init()
            if not sp.insert_at(0, raw):
                raise RecordTooLarge("entrada não cabe numa página vazia")
            page.mark_dirty()
            new = page.bno
        finally:
            t.bp.unpin(page)
        if self.tail:
            with t.bp.page(t.fid, self.tail, self.ptype) as page:
                SlottedPage(page.data).next = new
                page.mark_dirty()
        self.previous, self.tail = self.tail, new
        self.first = self.first or new
        self.pages += 1
        return RID(new, 0)

    def repair_tail(self, minimum, fixed):
        """D11: só último par; primária transfere só déficit, fixa divide contagem."""
        if self.pages < 2:
            return
        t = self.storage
        with t.bp.page(t.fid, self.tail, self.ptype) as page:
            if SlottedPage(page.data).n_slots() >= minimum:
                return
        with t.bp.page(t.fid, self.previous, self.ptype) as left:
            with t.bp.page(t.fid, self.tail, self.ptype) as right:
                a, b = SlottedPage(left.data), SlottedPage(right.data)
                left_rows = [bytes(a.get(i)) for i in range(a.n_slots())]
                right_rows = [bytes(b.get(i)) for i in range(b.n_slots())]
                split = ((len(left_rows) + len(right_rows)) // 2 if fixed else
                         len(left_rows) - (minimum - len(right_rows)))
                rows = left_rows + right_rows
                a.init()
                b.init()
                a.next = self.tail
                for sp, group in ((a, rows[:split]), (b, rows[split:])):
                    for raw in group:
                        if not sp.insert_at(sp.n_slots(), raw):
                            raise ValueError("correção D11 não coube na página")
                left.mark_dirty()
                right.mark_dirty()
