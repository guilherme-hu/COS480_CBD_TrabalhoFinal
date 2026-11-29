"""Bancada ponta a ponta com a pilha real (issue #15, guia P6 §8). Camada 1, dono: P6.

Rede de segurança do grupo: prepara uma base minúscula, carrega pela pilha real (P1–P3) e
roda a matriz INTEIRA (joins, seleções e fatores) pelo orquestrador, com os operadores
reais de P4/P5 e a validação contra o SQLite. Rode antes de cada PR ao `main`:

    python -m pytest -q tests/integration/test_bench_e2e.py

D-P6-14: escala 0,01 e M = 8 páginas de WORK, em B = 4096 (D-P1-01). Em 0,002 o construtor
do hash join (aluno, 4 blocos) cabe em M − 2 = 6 e GRACE, bucket-join e prepartitioned nunca
rodam; em 0,01 (aluno ≈ 17 blocos, inscricao ≈ 35) todas as variantes dos três joins rodam.
"""
from collections import Counter, defaultdict
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from bench import run as runmod
from bench.build import load_physical_folder, prepare
from bench.generator import BASE_COUNTS, Dataset
from bench.sqlite_ref import SQLiteReference
from bench.matrix import factor_experiments, join_experiments, select_experiments
from cbd.contracts import PageType, Policy

SCALE, WORK = .01, 8          # D-P6-14
# Únicas recusas esperadas na matriz: o hash primário não faz busca por faixa (§4.2).
EXPECTED_NA = {'select.range_cr_0.01.b_hash', 'select.range_cr_0.5.b_hash'}


def with_work(exp, work=WORK):
    """A linha da matriz com WORK = `work`. As linhas do fator WORK mantêm o próprio nível:
    elas existem justamente para variar M (P6 §4.4)."""
    if '.work_' in exp.exp_id:
        return exp
    return replace(exp, areas={**exp.areas, PageType.WORK: work})


class RecordingEngines(runmod.EngineCache):
    """EngineCache que anota, por experimento, o M que o buffer ABERTO tem de fato
    (`bp.capacity(WORK)`), em vez do metadado da linha (`exp.areas`), que o CSV repete."""

    def __init__(self, db_root):
        super().__init__(db_root)
        self.work = {}

    def get(self, exp):
        eng = super().get(exp)
        self.work[exp.exp_id] = eng.bp.capacity(PageType.WORK)
        return eng


def content_digest(tables):
    """SHA-256 de todos os registros de todas as tabelas, na ordem de geração."""
    digest = hashlib.sha256()
    for name, records in tables:
        digest.update(name.encode())
        for record in records:
            digest.update(repr(record).encode())
    return digest.hexdigest()


@pytest.fixture(scope='module')
def bench_run(tmp_path_factory):
    """Base preparada e carregada uma vez; a matriz inteira medida uma vez."""
    root = tmp_path_factory.mktemp('bench_e2e')
    data = root / 'data'
    prepare(data, Dataset(SCALE), work_pages=WORK)
    load_physical_folder(data, (4096,), WORK)
    workload = json.loads((data / 'workload.json').read_text())
    exps = [with_work(e) for e in
            join_experiments() + select_experiments(workload) + factor_experiments(workload)]
    raw = root / 'raw.csv'
    engines, log = RecordingEngines(data), runmod.CsvLog(raw)
    dataset = runmod.dataset_id(data / 'workload.json')
    try:
        invalid = runmod.run(exps, engines, log, runmod.expected_results(workload), dataset=dataset)
    finally:
        engines.close()
        log.close()
    return dict(data=data, workload=workload, exps=exps, raw=raw, dataset=dataset,
                invalid=invalid, rows=runmod.read_rows(raw), work=engines.work)


def test_whole_matrix_is_valid_with_the_real_stack(bench_run):
    rows, exps = bench_run['rows'], bench_run['exps']
    assert len(exps) == 237                        # 121 joins + 98 seleções + 18 fatores
    assert bench_run['invalid'] == []
    by_exp = defaultdict(list)
    for row in rows:
        by_exp[row['exp_id']].append(row)
    # Toda linha da matriz foi medida (nenhuma pulada em silêncio).
    assert set(by_exp) == {e.exp_id for e in exps}
    bad = [(r['exp_id'], r['status'], r['note']) for r in rows
           if not (r['status'] == 'ok' and r['valid'] == 'True') and r['exp_id'] not in EXPECTED_NA]
    assert bad == []
    # As N/A esperadas são N/A pelo motivo certo (e uma vez só: N/A é final).
    for exp_id in EXPECTED_NA:
        assert [r['status'] for r in by_exp[exp_id]] == ['N/A']
        assert 'faixa' in by_exp[exp_id][0]['note']
    # Repetições do enunciado §6: ≥ 3, com contadores de I/O idênticos (senão nondeterministic).
    for exp_id, reps in by_exp.items():
        if exp_id not in EXPECTED_NA:
            assert len(reps) >= runmod.MIN_REPS, exp_id
            assert runmod.diverging_counters(reps) == [], exp_id
    # Nenhuma função de custo leu blocos (#36, critério 4).
    assert not [r['exp_id'] for r in rows if 'cost_fn alterou' in r['note']]
    # M = 8 de fato, lido do buffer aberto (não do metadado da linha): WORK = 8 em todo
    # experimento medido, e os níveis 16/64/256 só nas linhas do fator WORK.
    work = bench_run['work']
    assert set(work) == {e.exp_id for e in exps}      # run() abre o engine até para as N/A
    assert {w for exp_id, w in work.items() if '.work_' not in exp_id} == {WORK}
    assert {w for exp_id, w in work.items() if '.work_' in exp_id} == {16, 64, 256}
    assert {r['block_size'] for r in rows} == {'4096'}


def test_every_join_variant_runs(bench_run):
    # D-P6-14: a escala foi escolhida para estas variantes rodarem com a pilha real.
    seen = defaultdict(set)
    for r in bench_run['rows']:
        if r['kind'] == 'join':
            seen[r['algorithm']].add(r['variant'])
    assert seen['nl_join'] == {'block', 'indexed'}
    assert seen['sort_merge_join'] == {'ordered', 'sort-one', 'sort-both'}
    assert seen['hash_join'] == {'in-memory', 'grace', 'bucket-join', 'prepartitioned'}
    # A ordenação externa faz pelo menos uma passada de fusão em algum sort-merge.
    passes = {json.loads(r['info_json']).get('passes') for r in bench_run['rows']
              if r['algorithm'] == 'sort_merge_join' and r['status'] == 'ok'}
    assert max(p or 0 for p in passes) >= 1


def test_reopen_the_base_with_another_policy_without_regenerating(bench_run):
    # Guia P6 §8: a mesma base física serve a outra política, sem gerar nem carregar de novo.
    # Para a troca de política ter efeito observável, o BNL roda com a área DATA (16 páginas)
    # menor que a relação interna (inscricao, 35 blocos): o caso de flooding do P6 §4.4.
    # LRU: cada passada sobre a interna expulsa o que a seguinte vai pedir, então tudo é miss:
    #   b_r + ceil(b_r / (M - 2)) * b_s = 17 + ceil(17 / 6) * 35 = 17 + 3 * 35 = 122 leituras.
    # MRU: expulsa o bloco recém-usado e mantém o começo da interna entre passadas: menos leituras.
    data = bench_run['data']
    files = sorted((data / 'db_4k').rglob('*'))
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}
    ref_before = (data / 'ref.sqlite').stat().st_mtime_ns
    exp = next(e for e in bench_run['exps'] if e.exp_id == 'join.large_large.a.nl_join')
    exp = replace(exp, areas={**exp.areas, PageType.DATA: 16})
    expected = runmod.expected_results(bench_run['workload'])[exp.query_id]
    rows = {}
    for policy in (Policy.LRU, Policy.MRU):
        engines = runmod.EngineCache(data)       # engine novo: a base é reaberta do disco
        try:
            rows[policy] = runmod.measure(engines.get(replace(exp, policy=policy)),
                                          replace(exp, policy=policy), expected=expected)
        finally:
            engines.close()
    for policy, row in rows.items():
        assert (row['status'], row['valid'], row['variant']) == ('ok', True, 'block'), policy
        assert (row['r_blocks'], row['s_blocks']) == (17, 35)
    assert rows[Policy.LRU]['io.reads'] == 17 + 3 * 35
    assert rows[Policy.LRU]['bp.DATA.hits'] == 0
    assert rows[Policy.MRU]['io.reads'] < rows[Policy.LRU]['io.reads']
    # A medição só lê: nenhum arquivo da base mudou, e a referência não foi recriada.
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in before} == before
    assert (data / 'ref.sqlite').stat().st_mtime_ns == ref_before


def test_generator_is_deterministic(bench_run, tmp_path):
    # Guia P6 §8 / issue #15: "gerador determinístico (hash do conteúdo)". O hash cobre TODOS
    # os campos de todas as tabelas, não só a chave que o checksum da validação usa.
    tables = sorted(BASE_COUNTS)
    here = content_digest((t, Dataset(SCALE).records(t)) for t in tables)
    # Outro processo, com outro PYTHONHASHSEED: pega uso de hash()/set na geração (AGENTS §0.7).
    code = ('import sys; sys.path.insert(0, sys.argv[1]); '
            'from tests.integration.test_bench_e2e import content_digest, SCALE; '
            'from bench.generator import BASE_COUNTS, Dataset; '
            'print(content_digest((t, Dataset(SCALE).records(t)) for t in sorted(BASE_COUNTS)))')
    root = str(Path(__file__).resolve().parents[2])
    other = subprocess.run([sys.executable, '-c', code, root], capture_output=True, text=True, check=True,
                           env={**os.environ, 'PYTHONHASHSEED': '12345'}, cwd=root).stdout.strip()
    assert other == here
    # A base carregada no teste é a mesma que o gerador produz agora (lida do ref.sqlite).
    with SQLiteReference(bench_run['data'] / 'ref.sqlite') as ref:
        assert content_digest((t, ref.records(t)) for t in tables) == here
    # E preparar de novo dá a mesma carga de trabalho e o mesmo id de base no CSV.
    again = tmp_path / 'again'
    prepare(again, Dataset(SCALE), work_pages=WORK)
    assert runmod.dataset_id(again / 'workload.json') == bench_run['dataset']


def test_resume_does_not_duplicate(bench_run, tmp_path):
    exps, rows = bench_run['exps'], bench_run['rows']
    expected = runmod.expected_results(bench_run['workload'])
    # 1) CSV completo: retomar não mede nada de novo.
    full = tmp_path / 'full.csv'
    full.write_bytes(bench_run['raw'].read_bytes())
    engines, log = runmod.EngineCache(bench_run['data']), runmod.CsvLog(full)
    try:
        runmod.run(exps, engines, log, expected, previous=runmod.load_previous(full),
                   dataset=bench_run['dataset'])
    finally:
        engines.close()
        log.close()
    assert len(runmod.read_rows(full)) == len(rows)
    # 2) Rodada que caiu no meio de uma gravação: as primeiras 40 linhas mais meia linha.
    # Retomar as 30 primeiras experiências completa as que faltam sem repetir (exp_id, rep).
    lines = bench_run['raw'].read_bytes().split(b'\n')
    cut = tmp_path / 'cut.csv'
    cut.write_bytes(b'\n'.join(lines[:41]) + b'\n' + lines[41][:20])
    subset = exps[:30]
    engines, log = runmod.EngineCache(bench_run['data']), runmod.CsvLog(cut)
    try:
        previous = runmod.load_previous(cut)
        assert len(previous) == 40
        runmod.run(subset, engines, log, expected, previous=previous, dataset=bench_run['dataset'])
    finally:
        engines.close()
        log.close()
    resumed = runmod.read_rows(cut)
    # A retomada mediu de verdade o que faltava (não só releu as 40 linhas).
    assert len(resumed) > len(previous)
    keys = Counter((r['exp_id'], r['rep']) for r in resumed)
    assert max(keys.values()) == 1
    assert {r['exp_id'] for r in resumed} == {e.exp_id for e in subset}
    assert all(r['status'] == 'ok' and r['valid'] == 'True' for r in resumed)
