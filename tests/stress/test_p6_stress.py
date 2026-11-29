"""Estresse do orquestrador (#18, AGENTS §7 N5): versão bruta × refatorada.

Uma rodada de 300 experimentos com dublês e falhas sorteadas (`random.Random(seed)`):
operador que levanta exceção, saída malformada, NotApplicable, resultado errado,
contagem não determinística e tempos com pontos fora da curva. A mesma rodada passa
pela versão bruta (`ai/P6/raw/run_v1.py`, nunca editada) e pela atual (`bench/run.py`).
Os números da tabela de `ai/P6/stress.md` saem de `python -m tests.stress.test_p6_stress`.
"""
from dataclasses import replace
import importlib.util
from pathlib import Path
import random
from types import SimpleNamespace

import pytest

import bench.run as runmod
from bench.matrix import Experiment, Side
from bench.sqlite_ref import output_signature
from cbd.contracts import Cost, NotApplicable, Path as AccessPath, TableStats

ROOT = Path(__file__).resolve().parents[2]
N_EXPS = 300
FAULTS = (('exception', .08), ('malformed', .04), ('not_applicable', .05),
          ('wrong_result', .05), ('nondeterministic', .05))
ROWS = [(i, f'{i:011d}', 'n', '2000-01-01', 'M', 'e', None, 1, float(i % 10), None) for i in range(5)]
SIGNATURE = output_signature(dict(kind='select', r_table='aluno'), ROWS)


def load_v1():
    spec = importlib.util.spec_from_file_location('run_v1', ROOT / 'ai/P6/raw/run_v1.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Engine:
    def __init__(self):
        self.reads = self.pins = 0
        self.catalog = SimpleNamespace(table=lambda name: SimpleNamespace(
            stats=lambda: TableStats(5, 1, 5.0, 100.0, {}, {}, {})))
        self.bp = SimpleNamespace(pinned=lambda: self.pins)

    def cold(self):
        self.reads = 0

    def snapshot(self):
        return {'io.reads': self.reads, 'io.writes': 0}


def experiments():
    side = Side('aluno', 'aluno__heap', 'cr', AccessPath.SCAN, 'HEAP')
    base = Experiment(exp_id='', kind='select', op='select_range', cost_fn='select_range_cost',
                      args=dict(table=side, column='cr', lo=None, hi=5.0, path=AccessPath.SCAN),
                      algorithm='select_range', sel_type='range_nonunique', path='SCAN', query_id='q')
    return [replace(base, exp_id=f'select.s{i:03d}.a_scan') for i in range(N_EXPS)]


def plan(seed):
    """exp_id -> falha sorteada (ou None) e um gerador de tempos com pontos fora da curva."""
    rng = random.Random(seed)
    faults = {}
    for exp in experiments():
        draw, fault = rng.random(), None
        for name, p in FAULTS:
            if draw < p:
                fault = name
                break
            draw -= p
        faults[exp.exp_id] = fault
    return faults, rng


def functions(eng, faults, rng):
    calls = {}

    def op(eng_, info=None, **kwargs):
        exp_id = op.current
        calls[exp_id] = calls.get(exp_id, 0) + 1
        fault = faults[exp_id]
        if fault == 'not_applicable':
            raise NotApplicable('recusado pelo dublê')
        eng.pins += 1                              # segura uma página enquanto produz
        try:
            for i, row in enumerate(ROWS):
                eng.reads += 1
                if fault == 'exception' and i == 2:
                    raise RuntimeError('bug do operador')
                if fault == 'malformed' and i == 2:
                    yield 42                       # não é tupla: quebra no consumidor
                    continue
                if fault == 'wrong_result' and i == 4:
                    continue                       # perde uma linha
                yield row
            if fault == 'nondeterministic' and calls[exp_id] > 1:
                eng.reads += 1
        finally:
            eng.pins -= 1

    return {'select_range': op, 'select_range_cost': lambda *a, **k: Cost(reads=5)}, op


def run_round(version, seed, v1=None):
    """Mede a rodada inteira; devolve as métricas da tabela de stress.md."""
    faults, rng = plan(seed)
    eng = Engine()
    fns, op = functions(eng, faults, rng)
    rows, aborted = [], None
    log = SimpleNamespace(write=rows.append)
    clock = iter(t for _ in range(10 ** 6) for t in (0.0, rng.choice((1.0,) * 9 + (1.3,))))
    exps = experiments()
    original_measure = (v1 or runmod).measure

    def measure(eng_, exp, *a, **k):
        op.current = exp.exp_id
        return original_measure(eng_, exp, *a, **k)

    module = v1 or runmod
    old_clock, old_measure = getattr(module, 'clock', None), module.measure
    module.measure = measure
    if version == 'refatorado':
        runmod.clock = lambda: next(clock)
    try:
        if version == 'ingênuo':
            v1.run(exps, SimpleNamespace(get=lambda e: eng), log, fns)
        else:
            runmod.run(exps, SimpleNamespace(get=lambda e: eng), log, {'q': SIGNATURE}, fns)
    except Exception as error:          # noqa: BLE001 - a métrica é justamente o aborto
        aborted = f'{type(error).__name__} no experimento {len({r["exp_id"] for r in rows}) + 1}'
    finally:
        module.measure = old_measure
        if old_clock is not None:
            runmod.clock = old_clock
    measured = {r['exp_id'] for r in rows}
    expected_bad = {k for k, v in faults.items() if v in ('wrong_result', 'nondeterministic')}
    flagged = {r['exp_id'] for r in rows
               if r.get('status') == 'nondeterministic' or r.get('valid') is False}
    return dict(
        version=version, aborted=aborted or 'não',
        measured=f'{len(measured)}/{N_EXPS}',
        errors=sum(1 for r in rows if r.get('status') == 'error'),
        na=sum(1 for r in rows if r.get('status') == 'N/A'),
        bad_detected=f'{len(flagged & expected_bad)}/{len(expected_bad)}',
        reps=round(len(rows) / max(1, len(measured)), 2),
        pins=eng.pins)


@pytest.mark.stress
@pytest.mark.parametrize('seed', [1, 2, 3])
def test_refactored_round_survives_every_fault(seed):
    out = run_round('refatorado', seed)
    faults, _ = plan(seed)
    assert out['aborted'] == 'não' and out['measured'] == f'{N_EXPS}/{N_EXPS}'
    assert out['errors'] == sum(1 for v in faults.values() if v in ('exception', 'malformed'))
    assert out['na'] == sum(1 for v in faults.values() if v == 'not_applicable')
    found, total = out['bad_detected'].split('/')
    assert found == total
    assert out['pins'] == 0


@pytest.mark.stress
def test_naive_round_aborts_and_misses_wrong_results():
    out = run_round('ingênuo', 1, load_v1())
    assert out['aborted'] != 'não'
    assert out['bad_detected'].startswith('0/')


if __name__ == '__main__':
    v1 = load_v1()
    print('| Versão | Seed | Rodada abortou? | Medidos | error | N/A | Inválidos/não det. detectados | Repetições por exp. |')
    print('| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: |')
    for seed in (1, 2, 3):
        for version in ('ingênuo', 'refatorado'):
            o = run_round(version, seed, v1 if version == 'ingênuo' else None)
            print(f"| {version} | {seed} | {o['aborted']} | {o['measured']} | {o['errors']} | {o['na']} | "
                  f"{o['bad_detected']} | {o['reps']} |")
