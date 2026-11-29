"""B+ primária bulk-only (P3), persistência/carga/scan D-P3-01…12.

Usa P1 e os formatos P2. APIs finais de busca/fetch/stats e rejeição de
manutenção continuam L05 do P3_PLANO_ATUAL; não é integração completa.
"""
from cbd.contracts import DuplicateKey, Org
from cbd.files.btree_core import _pending, _SlottedWriter, _TreeStorage
from cbd.files.btree_node import _decode_rid, _encode_rid, _PrimaryEntries, _TreeMeta
from cbd.records.slotted_page import SlottedPage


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
        """L05: validação/limites de consultas públicas ainda não aprovados."""
        _pending("L05", "busca pública por igualdade")

    def range(self, lo, hi, lo_inc=True, hi_inc=True):
        _pending("L05", "busca pública por faixa")

    def fetch(self, ptr):
        _pending("L05", "API pública de referências e fetch")

    def encode_ptr(self, ptr):
        return _encode_rid(ptr)

    def decode_ptr(self, b):
        return _decode_rid(b)

    def insert(self, rec):
        _pending("L05", "API final de recusa de insert")

    def delete(self, ptr):
        _pending("L05", "API final de recusa de delete")

    def reorganize(self):
        _pending("L05", "API final de recusa de reorganize")

    def stats(self):
        _pending("L05", "mapeamento público das estatísticas da B+ primária")

    def close(self):
        """Flush/fechamento P1, sem pins próprios persistentes; idempotente."""
        self._tree.close()
