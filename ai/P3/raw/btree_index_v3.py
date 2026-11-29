"""B+ secundária NOT UNIQUE: persistência/carga/stats D-P3-08…13.

Uma entrada por chave; grupos em slotted pages auxiliares compartilhadas.
Consultas públicas continuam lacunas L05; manutenção individual é recusada.
"""
from cbd.contracts import IndexKind, PageType, RecordTooLarge
from cbd.files.btree_core import _pending, _read_only, _SlottedWriter, _TreeStorage
from cbd.files.btree_node import _SecondaryEntries, _TreeMeta
from cbd.records.codec import decode_key, encode_key
from cbd.records.slotted_page import SlottedPage


class BTreeIndex:
    """Index secundário NOT UNIQUE; consumidores recebem Ptr opaco de data."""

    def __init__(self, bp, name, spec, key_field, data):
        if spec.kind is not IndexKind.BTREE or spec.unique:
            raise ValueError("BTreeIndex oferece apenas BTREE secundária NOT UNIQUE")
        if data.schema.get(spec.column) != key_field:
            raise ValueError("campo do índice incompatível com arquivo de dados")
        self.spec, self.data = spec, data
        self._entries = _SecondaryEntries(key_field)
        if not 0 < data.ptr_size <= SlottedPage.max_record(bp.block_size):
            raise RecordTooLarge("referência não cabe numa auxiliar")
        if self._entries.size > SlottedPage.max_record(bp.block_size):
            raise RecordTooLarge("entrada secundária não cabe na folha")
        context = _TreeMeta.context(3, data.schema, key_field)
        self._tree = _TreeStorage(bp, name, context, self._entries)

    @classmethod
    def create(cls, bp, name, spec, key_field, data):
        """Cria BPT1 secundário vazio em INDEX, sem folhas/auxiliares; zero leituras."""
        result = cls(bp, name, spec, key_field, data)
        result._tree.create()
        return result

    @classmethod
    def open(cls, bp, name, spec, key_field, data):
        """Abre BPT1 secundário conferindo contexto; uma leitura fria de meta."""
        result = cls(bp, name, spec, key_field, data)
        result._tree.open()
        return result

    def bulk_load(self, pairs):
        """Fluxo ordenado (chave,Ptr), sem lista integral de grupo, D08–D12.

        Mantém apenas chave/início/contador atuais e dois escritores sem pins
        retidos. Auxiliares são imutáveis antes da correção das folhas.
        """
        t = self._tree
        t.begin_load()
        leaves = _SlottedWriter(t, PageType.INDEX)
        auxiliary = _SlottedWriter(t, PageType.INDEX)
        key = start = None
        count = groups = references = 0
        try:
            for value, ptr in pairs:
                encoded = encode_key(self._entries.field, value)
                if key is not None and encoded < key:
                    raise ValueError("bulk_load exige pares ordenados pela chave")
                if key is not None and encoded != key:
                    leaves.append(self._entries.encode(key, count, start))
                    groups += 1
                    count = 0
                raw = self.data.encode_ptr(ptr)
                if len(raw) != self.data.ptr_size:
                    raise ValueError("codec do arquivo de dados mudou largura do Ptr")
                if count == 0xFFFFFFFF or references == 0xFFFFFFFF:
                    raise ValueError("quantidade de referências excede u32, sem wrap")
                position = auxiliary.append(raw)
                if count == 0:
                    start = position
                key = encoded
                count += 1
                references += 1
            if key is not None:
                leaves.append(self._entries.encode(key, count, start))
                groups += 1
            capacity = (t.bp.block_size - SlottedPage.HEADER) // (self._entries.size + 4)
            leaves.repair_tail((capacity + 1) // 2, fixed=True)
            t.finish_load(leaves, groups, auxiliary, references)
        except Exception as error:
            t.reset_failed_load(error)
            raise

    def _read_group(self, count, start):
        """Leitor interno D08/D09: começa no slot indicado e para após count Ptrs.

        Um pin auxiliar; nunca entrega bytes/view depois de liberar página.
        Exceções internas ainda não são a política pública de L05.
        """
        t = self._tree
        t.require_open()
        block, slot, remaining = start.block, start.slot, count
        while remaining:
            if not block:
                raise ValueError("cadeia auxiliar termina antes da quantidade do grupo")
            with t.bp.page(t.fid, block, PageType.INDEX) as page:
                sp = SlottedPage(page.data)
                if not 0 <= slot < sp.n_slots():
                    raise ValueError("início de grupo fora dos slots auxiliares")
                while slot < sp.n_slots() and remaining:
                    raw = sp.get(slot)
                    if raw is None or len(raw) != self.data.ptr_size:
                        raise ValueError("RID auxiliar inválido")
                    ptr = self.data.decode_ptr(bytes(raw))
                    slot += 1
                    remaining -= 1
                    yield ptr
                block, slot = sp.next, 0

    def search(self, key):
        """D14: igualdade → Ptrs do grupo; NULL vazio; fechar ao abandonar."""
        self._tree.require_open()
        if key is None:
            return
        source = self.range(key, key)
        try:
            for _, ptr in source:
                yield ptr
        finally:
            source.close()

    def range(self, lo, hi, lo_inc=True, hi_inc=True):
        """D14: (valor,Ptr) ordenados; None sem limite, invertida vazia.

        Custo: internos de descida quando há lo, folhas e auxiliares visitadas.
        Até dois pins próprios por cursor: folha e auxiliar; fecha ambos.
        """
        self._tree.require_open()
        field = self._entries.field
        low = None if lo is None else encode_key(field, lo)
        high = None if hi is None else encode_key(field, hi)
        source = self._tree.selected_entries(low, high, lo_inc, hi_inc)
        try:
            for _, raw in source:
                key, count, start = self._entries.decode(raw)
                value = decode_key(field, key)
                refs = self._read_group(count, start)
                try:
                    for ptr in refs:
                        yield value, ptr
                finally:
                    refs.close()
        finally:
            source.close()

    def insert(self, key, ptr):
        _read_only("insert no secundário")

    def delete(self, key, ptr):
        _read_only("delete no secundário")

    def stats(self):
        """D13: records=chaves distintas, references=RIDs; nenhum I/O."""
        return self._tree.stats()

    def close(self):
        """Flush/fechamento pelo buffer; idempotente."""
        self._tree.close()
