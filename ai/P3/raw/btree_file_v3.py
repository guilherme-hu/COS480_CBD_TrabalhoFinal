"""B+ primária bulk-only (P3), persistência/carga/scan/stats D-P3-01…13.

Usa P1 e os formatos P2. APIs de busca/faixa/fetch continuam L05 do P3_PLANO_ATUAL;
não é integração completa de consultas. Manutenção individual é recusada.
"""
from cbd.contracts import DuplicateKey, Org
from cbd.files.btree_core import _pending, _read_only, _SlottedWriter, _TreeStorage
from cbd.files.btree_node import _decode_rid, _encode_rid, _PrimaryEntries, _TreeMeta
from cbd.records.slotted_page import SlottedPage
from cbd.records.codec import encode_key


class BTreeFile:
    """DataFile primário UNIQUE/NOT UNIQUE; construção exclusivamente em arquivo vazio."""

    ptr_size = 6

    def __init__(self, bp, name, schema, spec):
        if spec.org is not Org.BTREE:
            raise ValueError("BTreeFile exige organização BTREE")
        self.schema, self.spec = schema, spec
        self._entries = _PrimaryEntries(schema, spec.key, spec.unique, bp.block_size)
        context = _TreeMeta.context(1 if spec.unique else 2, schema, schema.get(spec.key))
        self._tree = _TreeStorage(bp, name, context, self._entries)

    @classmethod
    def create(cls, bp, name, schema, spec):
        """Cria BPT1 vazio, sem folha. Zero leituras; meta em INDEX, D10/D12."""
        result = cls(bp, name, schema, spec)
        result._tree.create()
        return result

    @classmethod
    def open(cls, bp, name, schema, spec):
        """Abre/confronta meta e contexto, uma leitura fria; ValueError se incompatível."""
        result = cls(bp, name, schema, spec)
        result._tree.open()
        return result

    @property
    def height(self):
        """Altura persistida, contando folhas; vazio=0, D10."""
        self._tree.require_open()
        return self._tree.meta.height

    def bulk_load(self, recs):
        """D11/D12: entrada ordenada, memória local e limpeza de falha ordinária.

        UNIQUE recusa duplicata; recarga/entrada fora de ordem: ValueError.
        I/O inclui escrita das páginas e releituras dos mínimos/caudas.
        Não é ordenação externa: o chamador fornece a entrada já ordenada.
        """
        t = self._tree
        t.begin_load()  # recarga não deve apagar árvore válida.
        leaves = _SlottedWriter(t, t.leaf_type)
        previous, total = None, 0
        try:
            for total, rec in enumerate(recs, 1):
                raw = self._entries.encode(rec, None if self.spec.unique else total)
                full = self._entries.order_key(raw)
                key = full if self.spec.unique else full[:-4]
                if previous is not None:
                    if key < previous:
                        raise ValueError("bulk_load exige registros ordenados pela chave")
                    if self.spec.unique and key == previous:
                        raise DuplicateKey("chave repetida na B+ primária UNIQUE")
                previous = key
                leaves.append(raw)
            # C_g é garantia pelo maior registro permitido, não máximo efetivo.
            extra = 0 if self.spec.unique else 4
            largest = min(self._entries.codec.max_size + extra, SlottedPage.max_record(t.bp.block_size))
            guaranteed = (t.bp.block_size - SlottedPage.HEADER) // (largest + 4)
            leaves.repair_tail((guaranteed + 1) // 2, fixed=False)
            t.finish_load(leaves, total)
        except Exception as error:
            t.reset_failed_load(error)
            raise

    def scan(self):
        """Folhas em ordem, (RID,registro); L leituras frias, um pin; fechar ao abandonar."""
        source = self._tree.leaf_entries()
        try:
            for ptr, raw in source:
                yield ptr, self._entries.decode(raw)
        finally:
            source.close()

    def search(self, key):
        """D14: igualdade → (RID,registro); NULL vazio; fechar ao abandonar."""
        self._tree.require_open()
        if key is not None:
            yield from self.range(key, key)

    def range(self, lo, hi, lo_inc=True, hi_inc=True):
        """D14: faixa ordenada; None sem limite, invertida vazia.

        Tipo inválido/NaN: ValueError do codec P2. Custo frio: h−1 internos
        se lo existe, mais folhas visitadas; sem lo visita só folhas.
        """
        self._tree.require_open()
        field = self._entries.field
        low = None if lo is None else encode_key(field, lo)
        high = None if hi is None else encode_key(field, hi)
        source = self._tree.selected_entries(low, high, lo_inc, hi_inc)
        try:
            for ptr, raw in source:
                yield ptr, self._entries.decode(raw)
        finally:
            source.close()

    def fetch(self, ptr):
        """D04/D14: RID → registro em uma folha; RID inexistente gera KeyError.

        As folhas primárias são o intervalo contíguo finalizado em D12.
        Recusa meta/internos antes de pedir uma página a P1.
        """
        t = self._tree
        t.require_open()
        try:
            block, slot = ptr
        except (TypeError, ValueError):
            raise KeyError(ptr) from None
        if (type(block) is not int or type(slot) is not int or slot < 0 or
                not t.meta.first_leaf <= block < t.meta.first_leaf + t.meta.n_leaf_pages):
            raise KeyError(ptr)
        with t.bp.page(t.fid, block, t.leaf_type) as page:
            sp = SlottedPage(page.data)
            if slot >= sp.n_slots() or (raw := sp.get(slot)) is None:
                raise KeyError(ptr)
            return self._entries.decode(raw)

    def encode_ptr(self, ptr):
        return _encode_rid(ptr)

    def decode_ptr(self, b):
        return _decode_rid(b)

    def insert(self, rec):
        _read_only("insert")

    def delete(self, ptr):
        _read_only("delete")

    def reorganize(self):
        _read_only("reorganize")

    def stats(self):
        """D13: registros/blocos/altura da primária aberta; nenhum I/O."""
        return self._tree.stats()

    def close(self):
        """Flush/fechamento P1, sem pins próprios persistentes; idempotente."""
        self._tree.close()
