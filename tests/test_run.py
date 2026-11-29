"""Testes do orquestrador (P6 §6, issue #11) com Engine e operadores dublês.

Os dublês simulam contadores para provar o PROTOCOLO (o que entra na janela
medida); medições de verdade só com a pilha real (tests/integration).
"""
import csv
from pathlib import Path as FsPath
from types import SimpleNamespace

import pytest

from bench.generator import Dataset
from dataclasses import replace

from bench.matrix import Experiment, Side, join_experiments
import bench.run as runmod
from bench.run import (COLUMNS, CsvLog, EngineCache, PinLeak, measure, read_rows, report_invalid,
                       run, summarize, load_previous, stable)
from bench.sqlite_ref import output_signature
from cbd.contracts import Cost, NotApplicable, Path, Policy, TableStats

ALUNOS = list(Dataset(.002).records('aluno'))


class FakeEngine:
    def __init__(self):
        self.reads = self.writes = self.pins = 0
        self.cold_calls = 0
        self.catalog = SimpleNamespace(table=self.table)
        self.bp = SimpleNamespace(pinned=lambda: self.pins)

    def table(self, name):
        def stats():
            self.reads += 0  # stats() lê metadados; se lesse blocos, apareceria aqui
            return TableStats(len(ALUNOS), 7, 14.0, 150.0, {}, {}, {})
        return SimpleNamespace(name=name, stats=stats)

    def cold(self):
        self.cold_calls += 1
        self.reads = self.writes = 0

    def snapshot(self):
        return {'io.reads': self.reads, 'io.writes': self.writes, 'bp.requests': self.reads,
                'bp.WORK.requests': 0}


def select_exp(**kw):
    side = Side('aluno', 'aluno__heap', 'cr', Path.SCAN, 'HEAP')
    base = dict(exp_id='select.x.a_scan', kind='select', op='select_range', cost_fn='select_range_cost',
                args=dict(table=side, column='cr', lo=None, hi=5.0, path=Path.SCAN),
                config='a', algorithm='select_range', sel_type='range_nonunique', selectivity=.5,
                path='SCAN', query_id='range_cr_0.5')
    base.update(kw)
    return Experiment(**base)


def lazy_scan(eng, rows, reads_per_row=1):
    """Operador dublê lazy: cada registro devolvido custa 1 leitura."""
    def op(eng_, **kwargs):
        for row in rows:
            eng.reads += reads_per_row
            yield row
    return op


def test_row_counts_whole_output_inside_window():
    eng = FakeEngine()
    rows = [r for r in ALUNOS if r[8] <= 5.0]

    def cost(eng_, **kwargs):
        eng.reads += 100          # se o custo entrasse na janela, io.reads ficaria 100 + len(rows)
        return Cost(reads=42, formula='b_r')

    row = measure(eng, select_exp(), functions={'select_range': lazy_scan(eng, rows), 'select_range_cost': cost})
    assert row['status'] == 'ok'
    assert row['result_rows'] == len(rows) > 0          # iterador consumido até o fim
    assert row['io.reads'] == len(rows)                 # nem o custo nem stats() na contagem
    assert row['checksum'] == output_signature(dict(kind='select', r_table='aluno'), rows)[1]
    assert (row['est.reads'], row['est.formula']) == (42, 'b_r')
    assert 'cost_fn alterou contadores' in row['note']
    assert eng.cold_calls == 1
    assert (row['r_rows'], row['r_blocks']) == (len(ALUNOS), 7)


def test_not_applicable_in_cost_or_operator_becomes_na_row():
    eng = FakeEngine()

    def refuse(*a, **k):
        raise NotApplicable('faixa em hash primário')

    def lazy_refuse(eng_, **k):
        yield from ()
        raise NotApplicable('sem caminho')

    ok_cost = lambda *a, **k: Cost(reads=1)
    r1 = measure(eng, select_exp(), functions={'select_range': lazy_scan(eng, []), 'select_range_cost': refuse})
    r2 = measure(eng, select_exp(), functions={'select_range': lazy_refuse, 'select_range_cost': ok_cost})
    assert (r1['status'], r2['status']) == ('N/A', 'N/A')
    assert 'hash primário' in r1['note'] and 'sem caminho' in r2['note']


def test_pin_leak_aborts():
    eng = FakeEngine()

    def leaky(eng_, **k):
        eng.pins = 1
        yield ALUNOS[0]

    with pytest.raises(PinLeak):
        measure(eng, select_exp(), functions={'select_range': leaky,
                                             'select_range_cost': lambda *a, **k: Cost(reads=1)})


def test_join_resolves_sides_and_output_signature():
    eng = FakeEngine()
    exp = next(e for e in join_experiments() if e.exp_id == 'join.large_large.a.hash_join')
    inscricoes = list(Dataset(.002).records('inscricao'))
    by_dre = {r[0]: r for r in ALUNOS}
    output = [by_dre[i[0]] + i for i in inscricoes]
    seen = {}

    def op(eng_, r, s, info):
        seen.update(r=r, s=s)
        info['variant'] = 'grace'
        yield from output

    row = measure(eng, exp, functions={'hash_join': op, 'hash_join_cost': lambda *a, **k: Cost(reads=3)})
    assert (seen['r'].table.name, seen['r'].column, seen['r'].path) == ('aluno__heap', 'dre', Path.SCAN)
    assert seen['s'].table.name == 'inscricao__heap'
    assert row['result_rows'] == len(output) and row['variant'] == 'grace'
    assert row['checksum'] == output_signature(dict(kind='join', r_table='aluno', s_table='inscricao'), output)[1]
    assert (row['r_org'], row['s_org'], row['config']) == ('HEAP', 'HEAP', 'a')


def test_csv_header_matches_guide(tmp_path):
    text = FsPath('docs/implementacao/P6_bancada_relatorio.md').read_text()
    block = text.split('### 6.3 CSV')[1].split('```')[1]
    guide = [c.strip() for c in block.replace('\n', ',').split(',') if c.strip()]
    assert list(COLUMNS) == guide
    log = CsvLog(tmp_path / 'raw.csv')
    log.write({'exp_id': 'x', 'rep': 1})
    log.close()
    log = CsvLog(tmp_path / 'raw.csv')          # reabrir não repete o cabeçalho
    log.write({'exp_id': 'y', 'rep': 1})
    log.close()
    rows = list(csv.reader(open(tmp_path / 'raw.csv')))
    assert rows[0] == guide and [r[0] for r in rows[1:]] == ['x', 'y']


def test_engine_cache_reopens_only_when_config_changes():
    opened = []

    class Dummy:
        def __init__(self, b, c):
            opened.append((b, c.policy))

        def close(self):
            pass

    cache = EngineCache('data', open_engine=Dummy)
    lru, mru = select_exp(), select_exp(policy=Policy.MRU)
    cache.get(lru), cache.get(lru), cache.get(mru), cache.get(mru)
    assert opened == [(4096, Policy.LRU), (4096, Policy.MRU)]


def test_operator_bug_is_recorded_not_fatal_unless_pins_leak():
    eng = FakeEngine()
    ok_cost = lambda *a, **k: Cost(reads=1)

    def buggy(eng_, **k):
        yield ALUNOS[0]
        raise IndexError('offset fora do bloco')

    row = measure(eng, select_exp(), functions={'select_range': buggy, 'select_range_cost': ok_cost})
    assert row['status'] == 'error' and 'IndexError' in row['note']
    assert row.get('result_rows') is None          # resultado parcial nunca é gravado como medida

    def buggy_leak(eng_, **k):
        eng.pins = 2
        raise KeyError('x')
        yield

    with pytest.raises(PinLeak):
        measure(eng, select_exp(), functions={'select_range': buggy_leak, 'select_range_cost': ok_cost})


def test_sort_ptrs_goes_to_the_operator_but_not_to_the_cost_function():
    # Achado da P4 (PR #108, PENDENCIAS_EXTERNAS): measure passava sort_ptrs também ao
    # cost_fn, e select_range_cost (arquitetura §7) não tem esse parâmetro: todas as
    # linhas _sorted/_unsorted saíam status=error com TypeError. O dublê de custo tem a
    # assinatura exata da arquitetura, sem **kwargs, para o TypeError aparecer.
    eng = FakeEngine()
    side = Side('aluno', 'aluno__heap', 'cr', Path.SECONDARY, 'HEAP')
    exp = select_exp(args=dict(table=side, column='cr', lo=None, hi=5.0, path=Path.SECONDARY,
                               sort_ptrs=True), path='SECONDARY', sort_ptrs=True)
    seen = {}

    def cost(eng_, table, column, lo, hi, lo_inc=True, hi_inc=True, path=Path.SCAN):
        return Cost(reads=3, formula='A6')

    def op(eng_, table, column, lo, hi, lo_inc=True, hi_inc=True, path=Path.SCAN,
           sort_ptrs=False, info=None):
        seen['sort_ptrs'] = sort_ptrs
        yield from ()

    row = measure(eng, exp, functions={'select_range': op, 'select_range_cost': cost})
    assert row['status'] == 'ok', row['note']
    assert seen == {'sort_ptrs': True} and row['est.reads'] == 3


def test_cost_fn_bug_is_recorded_like_operator_bug():
    # Revisão do PR #33: KeyError no cost_fn derrubava a rodada inteira, enquanto o
    # mesmo erro no operador virava status=error. As duas falhas são do dono do
    # operador e devem ser tratadas igual; o operador nem chega a rodar.
    eng = FakeEngine()
    ran = []

    def broken_cost(*a, **k):
        raise KeyError('n_blocks')

    def op(eng_, **k):
        ran.append(1)
        yield from ()

    row = measure(eng, select_exp(), functions={'select_range': op, 'select_range_cost': broken_cost})
    assert row['status'] == 'error' and row['note'].startswith('cost_fn: KeyError')
    assert ran == [] and row.get('result_rows') is None


def test_validation_detects_extra_or_missing_tuple_without_touching_counters():
    rows = [r for r in ALUNOS if r[8] <= 5.0]
    expected = output_signature(dict(kind='select', r_table='aluno'), rows)
    ok_cost = lambda *a, **k: Cost(reads=1)
    results = {}
    for label, out, exp_sig in (('ok', rows, expected), ('menos', rows[:-1], expected),
                                ('mais', rows + [rows[0]], expected), ('sem_validar', rows, None)):
        eng = FakeEngine()
        row = measure(eng, select_exp(), functions={'select_range': lazy_scan(eng, out),
                                                   'select_range_cost': ok_cost}, expected=exp_sig)
        results[label] = row
    assert results['ok']['valid'] is True
    assert results['menos']['valid'] is False and results['mais']['valid'] is False
    assert results['sem_validar']['valid'] == ''
    # Validar não muda nenhum contador medido.
    keys = [c for c in COLUMNS if c.startswith(('io.', 'bp.'))]
    assert [results['ok'].get(k) for k in keys] == [results['sem_validar'].get(k) for k in keys]


def test_run_collects_invalid_rows(tmp_path, capsys):
    eng = FakeEngine()
    rows = ALUNOS[:5]
    exp = select_exp()
    log = CsvLog(tmp_path / 'raw.csv')
    cache = SimpleNamespace(get=lambda e: eng)
    invalid = run([exp], cache, log, {exp.query_id: (999, 0)},
                  functions={'select_range': lazy_scan(eng, rows),
                             'select_range_cost': lambda *a, **k: Cost(reads=1)})
    log.close()
    assert [r['exp_id'] for r in invalid] == [exp.exp_id]
    assert report_invalid(invalid) == 1
    assert 'INVÁLIDO select.x.a_scan' in capsys.readouterr().out


def test_unknown_query_id_is_an_error_row_and_run_continues(tmp_path):
    # Revisão do PR #33: expected[exp.query_id] com id fora do workload.json levantava
    # KeyError e derrubava a rodada. Matriz e workload fora de sincronia viram linha
    # error (sem medir: não haveria como validar) e a rodada segue.
    eng = FakeEngine()
    lost, good = select_exp(exp_id='select.lost', query_id='nao_existe'), select_exp()
    log = CsvLog(tmp_path / 'raw.csv')
    run([lost, good], SimpleNamespace(get=lambda e: eng), log, {good.query_id: (5, 0)},
        functions={'select_range': lazy_scan(eng, ALUNOS[:5]),
                   'select_range_cost': lambda *a, **k: Cost(reads=1)})
    log.close()
    with (tmp_path / 'raw.csv').open(newline='') as handle:
        rows = {r['exp_id']: r for r in csv.DictReader(handle)}
    assert rows['select.lost']['status'] == 'error' and 'nao_existe' in rows['select.lost']['note']
    assert rows['select.lost']['io.reads'] == ''
    assert rows[good.exp_id]['status'] == 'ok'


def _run_with_times(tmp_path, monkeypatch, times, exps, previous=(), stop_after=None):
    """Roda `run` com tempos de relógio controlados; `stop_after` simula a queda."""
    ticks = iter([t for dt in times for t in (0.0, dt)])
    monkeypatch.setattr(runmod, 'clock', lambda: next(ticks))
    eng, calls = FakeEngine(), []

    def op(eng_, **k):
        if stop_after is not None and len(calls) == stop_after:
            raise KeyboardInterrupt
        calls.append(1)
        yield from lazy_scan(eng, ALUNOS[:3])(eng_)

    log = CsvLog(tmp_path / 'raw.csv')
    sig = output_signature(dict(kind='select', r_table='aluno'), ALUNOS[:3])
    try:
        run(exps, SimpleNamespace(get=lambda e: eng), log, {e.query_id: sig for e in exps},
            functions={'select_range': op, 'select_range_cost': lambda *a, **k: Cost(reads=1)},
            previous=previous)
    except KeyboardInterrupt:
        pass
    finally:
        log.close()
    return read_rows(tmp_path / 'raw.csv')


def test_stable_measure_stops_at_three(tmp_path, monkeypatch):
    rows = _run_with_times(tmp_path, monkeypatch, [1.0, 1.01, 1.02, 9, 9], [select_exp()])
    assert [r['rep'] for r in rows] == ['1', '2', '3']
    assert all(r['valid'] == 'True' for r in rows)


def test_unstable_time_repeats_until_ten(tmp_path, monkeypatch):
    rows = _run_with_times(tmp_path, monkeypatch, [1.0, 2.0] * 6, [select_exp()])
    assert len(rows) == runmod.MAX_REPS == 10


def test_resume_after_crash_does_not_duplicate(tmp_path, monkeypatch):
    exps = [select_exp(exp_id=f'select.x.{i}') for i in range(3)]
    times = [1.0] * 30
    first = _run_with_times(tmp_path, monkeypatch, times, exps, stop_after=4)   # cai no meio do 2º
    assert [(r['exp_id'], r['rep']) for r in first] == [
        ('select.x.0', '1'), ('select.x.0', '2'), ('select.x.0', '3'), ('select.x.1', '1')]
    rows = _run_with_times(tmp_path, monkeypatch, times, exps, previous=first)
    pairs = [(r['exp_id'], r['rep']) for r in rows]
    assert len(pairs) == len(set(pairs)) == 9          # 3 experimentos × 3 repetições, sem repetir
    assert sorted(pairs) == sorted((f'select.x.{i}', str(k)) for i in range(3) for k in (1, 2, 3))


def test_na_row_written_once(tmp_path, monkeypatch):
    monkeypatch.setattr(runmod, 'clock', lambda: 0.0)
    eng, log = FakeEngine(), CsvLog(tmp_path / 'raw.csv')

    def refuse(*a, **k):
        raise NotApplicable('faixa em hash')

    exp = select_exp()
    run([exp], SimpleNamespace(get=lambda e: eng), log, {exp.query_id: (0, 0)},
        functions={'select_range': lazy_scan(eng, []), 'select_range_cost': refuse})
    log.close()
    rows = read_rows(tmp_path / 'raw.csv')
    assert [(r['status'], r['rep']) for r in rows] == [('N/A', '1')]
    # e o --resume não tenta de novo
    log = CsvLog(tmp_path / 'raw.csv')
    run([exp], SimpleNamespace(get=lambda e: eng), log, {exp.query_id: (0, 0)},
        functions={'select_range': lazy_scan(eng, []), 'select_range_cost': refuse}, previous=rows)
    log.close()
    assert len(read_rows(tmp_path / 'raw.csv')) == 1


def test_summary_uses_medians_and_latest_file(tmp_path):
    raw = tmp_path / 'raw'
    old, new = CsvLog(raw / '2026-11-10_all.csv'), CsvLog(raw / '2026-11-18_all.csv')
    old.write({'exp_id': 'e1', 'rep': 1, 'status': 'ok', 'valid': True, 'io.reads': 1, 'io.writes': 0, 'time_s': 9})
    for rep, (reads, t) in enumerate([(10, 3.0), (10, 1.0), (10, 2.0)], 1):
        new.write({'exp_id': 'e1', 'rep': rep, 'status': 'ok', 'valid': True,
                   'io.reads': reads, 'io.writes': 0, 'time_s': t})
    new.write({'exp_id': 'e2', 'rep': 1, 'status': 'N/A', 'note': 'faixa em hash'})
    old.close(), new.close()
    assert summarize(sorted(raw.glob('*.csv')), tmp_path / 'summary.csv') == 2
    rows = {r['exp_id']: r for r in read_rows(tmp_path / 'summary.csv')}
    assert (rows['e1']['n_reps'], float(rows['e1']['io.reads']), float(rows['e1']['time_s'])) == ('3', 10, 2.0)
    assert rows['e1']['valid'] == 'True'
    assert (rows['e2']['status'], rows['e2']['n_reps'], rows['e2']['note']) == ('N/A', '0', 'faixa em hash')


# ---------------------------------------------------------------- revisão do PR #35

def _ok_row(exp_id, rep, reads, t=1.0, dataset='aaa'):
    return {'exp_id': exp_id, 'rep': rep, 'status': 'ok', 'valid': True, 'dataset': dataset,
            'io.reads': reads, 'io.writes': 0, 'time_s': t}


def test_summary_refuses_mixed_datasets_and_filters_by_dataset(tmp_path):
    # Reprodução da revisão: rodada real e rodada minúscula com o mesmo exp_id.
    raw = tmp_path / 'raw'
    real, tiny = CsvLog(raw / '2026-11-09_all.csv'), CsvLog(raw / 'tiny_all.csv')
    for rep in (1, 2, 3):
        real.write(_ok_row('e1', rep, 9999, dataset='real'))
        tiny.write(_ok_row('e1', rep, 7, dataset='tiny'))
    real.close(), tiny.close()
    with pytest.raises(ValueError, match='bases'):
        summarize(sorted(raw.glob('*.csv')), tmp_path / 's.csv')
    summarize(sorted(raw.glob('*.csv')), tmp_path / 's.csv', dataset='real')
    assert float(read_rows(tmp_path / 's.csv')[0]['io.reads']) == 9999


def test_rows_carry_dataset_and_resume_refuses_other_dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(runmod, 'clock', lambda: 0.0)
    eng, exp = FakeEngine(), select_exp()
    sig = output_signature(dict(kind='select', r_table='aluno'), ALUNOS[:3])
    kw = dict(functions={'select_range': lazy_scan(eng, ALUNOS[:3]),
                         'select_range_cost': lambda *a, **k: Cost(reads=1)})
    log = CsvLog(tmp_path / 'raw.csv')
    run([exp], SimpleNamespace(get=lambda e: eng), log, {exp.query_id: sig}, dataset='abc', **kw)
    log.close()
    rows = read_rows(tmp_path / 'raw.csv')
    assert rows and {r['dataset'] for r in rows} == {'abc'}
    with pytest.raises(ValueError, match='base'):
        run([exp], SimpleNamespace(get=lambda e: eng), CsvLog(tmp_path / 'other.csv'),
            {exp.query_id: sig}, dataset='xyz', previous=rows, **kw)


def test_io_must_be_identical_across_repetitions():
    # Reprodução da revisão: 1000, 1020, 1040 leituras passavam pela regra dos 5%.
    assert not stable([_ok_row('e', i, r) for i, r in enumerate((1000, 1020, 1040), 1)])
    assert stable([_ok_row('e', i, 1000, t) for i, t in enumerate((1.0, 1.01, 1.02), 1)])


def test_io_divergence_is_flagged_nondeterministic(tmp_path, monkeypatch):
    monkeypatch.setattr(runmod, 'clock', lambda: 0.0)
    eng, exp, calls = FakeEngine(), select_exp(), []

    def drifting(eng_, **k):       # 2ª repetição lê 1 bloco a mais (ex.: cold() incompleto)
        calls.append(1)
        eng.reads += len(calls) > 1
        yield from lazy_scan(eng, ALUNOS[:3])(eng_)

    sig = output_signature(dict(kind='select', r_table='aluno'), ALUNOS[:3])
    log = CsvLog(tmp_path / 'raw.csv')
    invalid = run([exp], SimpleNamespace(get=lambda e: eng), log, {exp.query_id: sig},
                  functions={'select_range': drifting, 'select_range_cost': lambda *a, **k: Cost(reads=1)})
    log.close()
    rows = read_rows(tmp_path / 'raw.csv')
    assert [r['status'] for r in rows] == ['ok', 'nondeterministic']
    assert 'io.reads' in rows[1]['note']
    assert [r['status'] for r in invalid] == ['nondeterministic']
    summarize([tmp_path / 'raw.csv'], tmp_path / 's.csv')
    assert read_rows(tmp_path / 's.csv')[0]['status'] == 'nondeterministic'


def test_resume_retries_error_but_not_na(tmp_path, monkeypatch):
    monkeypatch.setattr(runmod, 'clock', lambda: 0.0)
    eng, exp = FakeEngine(), select_exp()
    sig = output_signature(dict(kind='select', r_table='aluno'), ALUNOS[:3])
    log = CsvLog(tmp_path / 'raw.csv')
    # Linha como measure() grava (base_row traz a configuração, que o --resume confere).
    log.write(dict(runmod.base_row(exp, 1), status='error', note='IndexError: antes da correção'))
    log.close()
    log = CsvLog(tmp_path / 'raw.csv')
    run([exp], SimpleNamespace(get=lambda e: eng), log, {exp.query_id: sig},
        functions={'select_range': lazy_scan(eng, ALUNOS[:3]),
                   'select_range_cost': lambda *a, **k: Cost(reads=1)},
        previous=read_rows(tmp_path / 'raw.csv'))
    log.close()
    rows = read_rows(tmp_path / 'raw.csv')
    # O operador foi corrigido: mede 3 repetições novas, numeradas depois do erro.
    assert [(r['rep'], r['status']) for r in rows] == [('1', 'error'), ('2', 'ok'), ('3', 'ok'), ('4', 'ok')]
    summarize([tmp_path / 'raw.csv'], tmp_path / 's.csv')
    out = read_rows(tmp_path / 's.csv')[0]
    assert (out['status'], out['n_reps'], out['valid']) == ('ok', '3', 'True')


def test_resume_drops_truncated_last_line_and_checks_header(tmp_path):
    path = tmp_path / 'raw.csv'
    log = CsvLog(path)
    log.write(dict(_ok_row('e1', 1, 10), note='linha 1\nlinha 2'))   # quebra de linha vira espaço
    log.close()
    with path.open('a') as handle:
        handle.write('e1,2,ok,,')                                     # queda no meio da gravação
    rows = load_previous(path)
    assert [r['rep'] for r in rows] == ['1'] and rows[0]['note'] == 'linha 1 linha 2'
    assert path.read_text().endswith('\n')
    log = CsvLog(path)
    log.write(_ok_row('e1', 2, 10))
    log.close()
    assert [r['rep'] for r in read_rows(path)] == ['1', '2']
    bad = tmp_path / 'bad.csv'
    bad.write_text('exp_id,rep\ne1,1\n')
    with pytest.raises(ValueError, match='cabeçalho'):
        load_previous(bad)


# --- Issue #36, critério 1: a matriz bate com os operadores reais de P4/P5 ---------------
# Os testes acima usam dublês. Estes importam de verdade cada operador e função de custo
# que a matriz referencia e conferem, com inspect.signature().bind, que eles aceitam os
# argumentos que measure() vai passar. Um parâmetro renomeado em cbd/exec (ex.: `build`
# virar `build_side`) só apareceria como status=error no meio da rodada; aqui falha antes.
# Pula sozinho enquanto o módulo de cbd/exec não existir (pytest.importorskip).

@pytest.fixture(scope='module')
def all_experiments(tmp_path_factory):
    import json
    from bench.build import prepare
    from bench.matrix import factor_experiments, select_experiments
    folder = tmp_path_factory.mktemp('wl36')
    prepare(folder, Dataset(.002))
    workload = json.loads((folder / 'workload.json').read_text())
    return join_experiments() + select_experiments(workload) + factor_experiments(workload)


def test_every_matrix_operator_is_mapped(all_experiments):
    names = {e.op for e in all_experiments} | {e.cost_fn for e in all_experiments}
    assert {n.removesuffix('_cost') for n in names} <= set(runmod.OPERATORS)
    # cada operador tem a função de custo de mesmo nome (arquitetura §7)
    assert all(e.cost_fn == f'{e.op}_cost' for e in all_experiments)


@pytest.mark.parametrize('op', sorted(runmod.OPERATORS))
def test_real_operator_accepts_matrix_args(op, all_experiments):
    import inspect
    pytest.importorskip(runmod.OPERATORS[op])
    exps = [e for e in all_experiments if e.op == op]
    assert exps, f'{op} está em OPERATORS mas a matriz não o usa'
    operator, cost_fn = runmod.load_function(op), runmod.load_function(f'{op}_cost')
    for exp in exps:
        args = dict(exp.args)
        # mesmo filtro de measure(): sort_ptrs vai ao operador, não à função de custo
        cost_args = {k: v for k, v in args.items() if k not in runmod.OPERATOR_ONLY_ARGS}
        inspect.signature(operator).bind('eng', **args, info={})
        inspect.signature(cost_fn).bind('eng', **cost_args)


# ---------------------------------------------------------------- revisão independente (#18)

def test_malformed_output_becomes_error_row_not_pinleak():
    # A exceção nasce no consumidor (registro que não é tupla); o gerador segura um pin.
    eng = FakeEngine()

    def op(eng_, **k):
        eng.pins += 1
        try:
            yield 42
        finally:
            eng.pins -= 1
    row = measure(eng, select_exp(), functions={'select_range': op,
                                               'select_range_cost': lambda *a, **k: Cost(reads=1)})
    assert row['status'] == 'error' and eng.pins == 0


def test_resume_refuses_rows_measured_with_another_configuration():
    exp = select_exp()
    old = [dict(runmod.base_row(exp, i), dataset='d', status='ok', valid='True', time_s='1.0')
           for i in (1, 2, 3)]
    log = SimpleNamespace(write=lambda row: pytest.fail('não deveria medir'))
    for changed in (dict(policy=Policy.MRU), dict(toss=True), dict(prefetch=8),
                    dict(areas={**exp.areas, runmod.PageType.DATA: 16})):
        with pytest.raises(ValueError, match='outra configuração'):
            run([replace(exp, **changed)], None, log, {exp.query_id: (0, 0)}, previous=old, dataset='d')
    # A mesma configuração segue: 3 repetições estáveis, nada a medir.
    run([exp], None, log, {exp.query_id: (0, 0)}, previous=old, dataset='d')


def test_stability_window_is_the_last_three_repetitions(tmp_path, monkeypatch):
    # D-P6-16: um tempo fora da curva no começo não prende o experimento em 10 repetições.
    rows = _run_with_times(tmp_path, monkeypatch, [2.0, 1.0, 1.0, 1.0] + [1.0] * 6, [select_exp()])
    assert len(rows) == 4


def test_spread_of_exactly_five_percent_is_not_stable(tmp_path, monkeypatch):
    rows = _run_with_times(tmp_path, monkeypatch, [1.0, 1.05, 1.0, 1.0, 1.0] + [1.0] * 5, [select_exp()])
    # 1,05/1 − 1 = 0,05 não é < 5%: as janelas (1; 1,05; 1) e (1,05; 1; 1) são instáveis, e
    # só a 5ª repetição fecha uma janela estável (1; 1; 1).
    assert len(rows) == 5


def test_summary_uses_only_the_last_attempt_and_the_median(tmp_path):
    raw = tmp_path / 'raw'
    log = CsvLog(raw / 'a.csv')
    log.write(_ok_row('e1', 1, 10))
    log.write(dict(_ok_row('e1', 2, 10), valid=False))         # tentativa 1 terminou mal
    for rep, t in zip((3, 4, 5), (1.0, 1.0, 10.0)):
        log.write(_ok_row('e1', rep, 20, t=t))                  # tentativa 2
    log.close()
    summarize([raw / 'a.csv'], tmp_path / 's.csv')
    row = read_rows(tmp_path / 's.csv')[0]
    assert (row['n_reps'], float(row['io.reads']), float(row['time_s'])) == ('3', 20.0, 1.0)
