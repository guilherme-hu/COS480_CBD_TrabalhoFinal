"""Experimento LRU x MRU x toss nos joins da P5 (pilha real, cache frio)."""
import sys, tempfile, pathlib
from collections import Counter
sys.path.insert(0, ".")
from cbd.contracts import BufferConfig, Field, FType, JoinSide, Org, OrgSpec, PageType, Path, Policy, Schema, StorageConfig
from cbd.engine import Engine
from cbd.exec.hash_join import hash_join, hash_join_cost
from cbd.exec.sort_merge import sort_merge_join, sort_merge_join_cost
from cbd.records.hashing import hash_value

def load(eng, name, rows, unique):
    schema = Schema(name, (Field("k", FType.INT, nullable=not unique, unique=unique), Field("payload", FType.CHAR, 1200)))
    t = eng.catalog.create_table(schema, OrgSpec(Org.HEAP))
    eng.catalog.load_table(name, rows)
    return JoinSide(t, "k", Path.SCAN)

groups = [[] for _ in range(12)]; key = 0
while any(len(g) < 15 for g in groups):
    g = groups[hash_value(key, 100) % 12]
    if len(g) < 15: g.append(key)
    key += 1
keys = sorted(k for g in groups for k in g)
balanced = ([(k, f"r{i}") for i, k in enumerate(keys)], [(k, f"s{i}") for i, k in enumerate(keys * 2)], True, False, 20)
# skew no construtor: 40 linhas com a mesma chave (40 blocos) > M-2=4 -> recursão e laço em blocos
skew = ([(7, f"r{i}") for i in range(40)], [(k, f"s{k}") for k in range(80)], False, True, 6)

for label, (rr, ss, ur, us, M), ops in (("balanceado", balanced, (hash_join, sort_merge_join)), ("skew", skew, (hash_join,))):
    for op in ops:
        for pol in (Policy.LRU, Policy.MRU):
            for toss in (False, True):
                with tempfile.TemporaryDirectory() as d:
                    cfg = BufferConfig(policy=pol, toss_immediate=toss); cfg.areas[PageType.WORK] = M
                    eng = Engine(StorageConfig(d, 2048), cfg)
                    try:
                        r, s = load(eng, "r", rr, ur), load(eng, "s", ss, us)
                        eng.cold(); info = {}
                        n = sum(1 for _ in op(eng, r, s, info=info))
                        sn = eng.snapshot()
                        print(f"{label:10} {op.__name__:16} M={M:2} {pol.value:3} toss={toss!s:5} var={info.get('variant','-'):14} pares={n:5} reads={sn['io.reads']:5} writes={sn['io.writes']:5} hits={sn.get('bp.hits', sn.get('hits','?'))}")
                    finally:
                        eng.close()
