"""B+ secundária NOT UNIQUE: persistência e carga D-P3-08…12.

Uma entrada por chave; grupos em slotted pages auxiliares compartilhadas.
Consultas públicas/stats/manutenção continuam lacunas L05 explícitas.
"""
from cbd.contracts import IndexKind, PageType, RecordTooLarge
from cbd.files.btree_core import _pending, _SlottedWriter, _TreeStorage
from cbd.files.btree_node import _SecondaryEntries, _TreeMeta
from cbd.records.codec import encode_key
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
        _pending("L05", "busca pública do grupo secundário")

    def range(self, lo, hi, lo_inc=True, hi_inc=True):
        _pending("L05", "faixa pública do secundário")

    def insert(self, key, ptr):
        _pending("L05", "API final de recusa de insert no secundário")

    def delete(self, key, ptr):
        _pending("L05", "API final de recusa de delete no secundário")

    def stats(self):
        _pending("L05", "mapeamento público das estatísticas do secundário")

    def close(self):
        """Flush/fechamento pelo buffer; idempotente."""
        self._tree.close()
