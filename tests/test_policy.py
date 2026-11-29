"""Experimento e escolha da política por operação (#16, D-P6-15)."""
import json

import pytest

from bench import matrix
from bench import policy as pol
from bench.matrix import (POLICY_KEYS, join_experiments, load_policy_choice, policy_experiments,
                          policy_key, select_experiments)
from cbd.contracts import PageType, Policy

WORKLOAD = [dict(id='range_cr_0.5', kind='select', sel_type='range_nonunique', column='cr',
                 operator='>=', value=5.0, selectivity=.5)]
BLOCKS = {'aluno__heap': 1664, 'inscricao__heap': 3449}


def test_policy_experiments_cover_every_operation_with_both_policies():
    exps = policy_experiments(WORKLOAD, BLOCKS)
    assert len(exps) == 22
    assert len({e.exp_id for e in exps}) == 22
    # toss sempre off: com toss_immediate o MRU empataria com o LRU por construção (D-P1-09).
    assert {e.toss for e in exps} == {False}
    by_policy = {p: {e.exp_id.split('.', 2)[2] for e in exps if e.policy == p}
                 for p in (Policy.LRU, Policy.MRU)}
    assert by_policy[Policy.LRU] == by_policy[Policy.MRU]   # mesma linha com as duas políticas
    keys = {policy_key(e.algorithm, e.config, e.path) for e in exps if '.flood.' not in e.exp_id}
    assert keys == set(POLICY_KEYS)


def test_flood_case_uses_data_just_below_the_inner_relation():
    flood = [e for e in policy_experiments(WORKLOAD, BLOCKS) if '.flood.' in e.exp_id]
    assert len(flood) == 2
    # Interno do BNL = o lado com mais blocos (D-P4-01): inscricao, 3449 -> DATA = 3445.
    assert matrix.FLOOD_MARGIN == 4                                  # P4 §6.2: b_inner − 4
    assert {e.areas[PageType.DATA] for e in flood} == {3449 - 4}
    assert {e.areas[PageType.WORK] for e in flood} == {matrix.BASE_AREAS[PageType.WORK]}
    assert {e.algorithm for e in flood} == {'nl_join'} and {e.config for e in flood} == {'a'}


@pytest.mark.parametrize('alg, config, path, key', [
    ('nl_join', 'a', '', 'nl_join.block'), ('nl_join', 'b', '', 'nl_join.indexed'),
    ('nl_join', 'e', '', 'nl_join.indexed'), ('hash_join', 'a', '', 'hash_join'),
    ('select_range', 'a', 'SCAN', 'select.scan'), ('select_eq', 'b', 'PRIMARY', 'select.index'),
    ('select_range', 'c', 'SECONDARY', 'select.index')])
def test_policy_key(alg, config, path, key):
    assert policy_key(alg, config, path) == key


def test_matrix_rows_take_the_policy_of_their_operation(monkeypatch):
    chosen = {k: Policy.LRU for k in POLICY_KEYS} | {'nl_join.block': Policy.MRU}
    monkeypatch.setattr(matrix, 'POLICY_BY_OPERATION', chosen)
    joins = join_experiments()
    assert {e.policy for e in joins if e.algorithm == 'nl_join' and e.config == 'a'} == {Policy.MRU}
    assert {e.policy for e in joins if not (e.algorithm == 'nl_join' and e.config == 'a')} == {Policy.LRU}
    assert {e.policy for e in select_experiments(WORKLOAD)} == {Policy.LRU}


def test_load_policy_choice_defaults_to_lru(tmp_path):
    assert set(load_policy_choice(tmp_path / 'absent.json').values()) == {Policy.LRU}
    path = tmp_path / 'c.json'
    path.write_text(json.dumps({'choice': {'hash_join': 'MRU'}}))
    loaded = load_policy_choice(path)
    assert loaded['hash_join'] is Policy.MRU and loaded['sort_merge_join'] is Policy.LRU


def _row(policy, exp_id, reads, seeks=0, algorithm='hash_join', config='a', path='', **extra):
    return dict(exp_id=f'policy.{policy.lower()}.{exp_id}', status='ok', valid='True', variant='v',
                area_data='128', algorithm=algorithm, config=config, path=path,
                **{'io.reads': str(reads), 'io.seeks': str(seeks)}, **extra)


def _all_keys(reads):
    """Duas linhas (LRU, MRU) por chave, com `reads[key] = (lru, mru)` ou empate em 10."""
    specs = {'nl_join.block': ('nl_join', 'a', ''), 'nl_join.indexed': ('nl_join', 'b', ''),
             'sort_merge_join': ('sort_merge_join', 'a', ''), 'hash_join': ('hash_join', 'a', ''),
             'select.scan': ('select_range', 'a', 'SCAN'), 'select.index': ('select_range', 'c', 'SECONDARY')}
    rows = []
    for key, (alg, config, path) in specs.items():
        lru, mru = reads.get(key, (10, 10))
        rows += [_row('LRU', f'x.{key}', lru, algorithm=alg, config=config, path=path),
                 _row('MRU', f'x.{key}', mru, algorithm=alg, config=config, path=path)]
    return rows


def test_choose_fewest_reads_then_seeks_then_lru():
    rows = _all_keys({'nl_join.block': (100, 60), 'hash_join': (50, 70)})
    # Empate em leituras, seeks decide.
    rows += [_row('LRU', 'y.smj', 5, seeks=9, algorithm='sort_merge_join'),
             _row('MRU', 'y.smj', 5, seeks=3, algorithm='sort_merge_join')]
    choice, table, totals = pol.choose(rows)
    assert choice['nl_join.block'] is Policy.MRU
    assert choice['hash_join'] is Policy.LRU
    assert choice['sort_merge_join'] is Policy.MRU          # 15 = 15 leituras; 9 > 3 seeks
    assert choice['select.scan'] is Policy.LRU              # empate total -> LRU
    assert totals['nl_join.block'] == {'LRU': [100, 0], 'MRU': [60, 0]}


def test_flood_rows_go_to_the_table_but_not_to_the_choice():
    rows = _all_keys({})
    rows += [_row('LRU', 'flood.join.large_large.a.nl_join', 10, algorithm='nl_join'),
             _row('MRU', 'flood.join.large_large.a.nl_join', 1, algorithm='nl_join')]
    choice, table, totals = pol.choose(rows)
    assert choice['nl_join.block'] is Policy.LRU            # o flood (MRU muito melhor) não conta
    flood = [line for line in table if line['key'] == 'flood']
    assert len(flood) == 1 and (flood[0]['LRU.reads'], flood[0]['MRU.reads']) == (10, 1)


def test_choose_refuses_invalid_rows_and_missing_measurements():
    rows = _all_keys({})
    rows[0]['valid'] = 'False'
    with pytest.raises(ValueError, match='meça de novo'):
        pol.choose(rows)
    with pytest.raises(ValueError, match='falta medir'):
        pol.choose(_all_keys({})[1:])
    with pytest.raises(ValueError, match='sem medição'):
        pol.choose([r for r in _all_keys({}) if r['algorithm'] != 'hash_join'])


def test_write_produces_the_file_the_matrix_reads(tmp_path):
    choice, table, totals = pol.choose(_all_keys({'hash_join': (9, 3)}))
    pol.write(choice, table, totals, tmp_path / 'c.json', tmp_path / 't.csv', 'abc')
    assert load_policy_choice(tmp_path / 'c.json')['hash_join'] is Policy.MRU
    assert (tmp_path / 't.csv').read_text().splitlines()[0].endswith('chosen')


def test_flood_inner_follows_the_operator_on_a_tie():
    # D-P4-01: com b_r = b_s o externo é r, então o interno (e a base do DATA) é s.
    flood = [e for e in policy_experiments(WORKLOAD, {'aluno__heap': 100, 'inscricao__heap': 100})
             if '.flood.' in e.exp_id]
    assert {e.areas[PageType.DATA] for e in flood} == {96}
    uneven = [e for e in policy_experiments(WORKLOAD, {'aluno__heap': 500, 'inscricao__heap': 80})
              if '.flood.' in e.exp_id]
    assert {e.areas[PageType.DATA] for e in uneven} == {496}       # interno = aluno (maior)


def test_choose_sums_every_row_of_a_key():
    # Revisão #18: sobrescrever em vez de somar passava. Só a última linha daria MRU; a soma dá LRU.
    rows = _all_keys({}) + [_row('LRU', 'z.hj', 1), _row('MRU', 'z.hj', 100),
                            _row('LRU', 'zz.hj', 50), _row('MRU', 'zz.hj', 5)]
    choice, _, totals = pol.choose(rows)
    assert choice['hash_join'] is Policy.LRU
    assert totals['hash_join']['LRU'][0] == 10 + 1 + 50
    assert 'flood' not in totals


def test_reads_decide_before_seeks():
    rows = [r for r in _all_keys({}) if r['algorithm'] != 'hash_join']
    rows += [_row('LRU', 'h', 10, seeks=1), _row('MRU', 'h', 5, seeks=9)]
    assert pol.choose(rows)[0]['hash_join'] is Policy.MRU


def test_factor_rows_inherit_the_policy_of_their_operation(monkeypatch):
    monkeypatch.setattr(matrix, 'POLICY_BY_OPERATION', {k: Policy.MRU for k in POLICY_KEYS})
    assert {e.policy for e in matrix.factor_experiments(WORKLOAD)} == {Policy.MRU}


def test_run_refuses_a_matrix_without_the_policy_measured_on_this_base(tmp_path, monkeypatch):
    import sys
    from bench import run as runmod
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'workload.json').write_text('[]')
    choice = tmp_path / 'choice.json'
    monkeypatch.setattr(matrix, 'POLICY_CHOICE', choice)
    for content in (None, {'choice': {}, 'dataset': 'outra'}):
        if content is not None:
            choice.write_text(json.dumps(content))
        monkeypatch.setattr(sys, 'argv', ['run', '--data', str(data), '--output', str(tmp_path / 'r.csv')])
        with pytest.raises(SystemExit) as stop:
            runmod.main()
        assert stop.value.code == 2
    # Com a escolha medida nesta mesma base, a rodada segue (aqui sem consultas: só linhas error).
    choice.write_text(json.dumps({'choice': {}, 'dataset': runmod.dataset_id(data / 'workload.json')}))
    monkeypatch.setattr(sys, 'argv', ['run', '--data', str(data), '--only', 'selects',
                                      '--output', str(tmp_path / 'ok.csv'),
                                      '--summary', str(tmp_path / 'summary.csv')])
    runmod.main()
    assert (tmp_path / 'ok.csv').exists()
