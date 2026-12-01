"""Testes do estimado × medido (P6 §7, issue #22) com linhas sintéticas do summary.csv."""
import json

import pytest

from bench.compare_cost import compare, ratio


def row(exp_id, reads, est_reads, writes=0, est_writes=0, **kw):
    base = {'exp_id': exp_id, 'status': 'ok', 'kind': 'join', 'algorithm': 'hash_join',
            'io.reads': reads, 'est.reads': est_reads, 'io.writes': writes, 'est.writes': est_writes,
            'est.formula': 'f', 'bp.DATA.hits': 0, 'bp.DATA.misses': reads, 'info_json': '{}'}
    base.update({k.replace('__', '.'): v for k, v in kw.items()})
    return {k: str(v) for k, v in base.items()}


def by_id(rows):
    lines, unexplained = compare(rows)
    return {l['exp_id']: l for l in lines}, [l['exp_id'] for l in unexplained]


def test_ratio_edges():
    assert ratio(0, 0) == 1.0 and ratio(5, 0) == float('inf') and ratio(None, 3) is None
    assert ratio(90, 100) == pytest.approx(.9)


def test_tolerance_is_ten_percent_or_one_block():
    lines, unexplained = by_id([row('dez', 110, 100), row('um', 3, 2), row('fora', 112, 100)])
    assert lines['dez']['within_tolerance'] and lines['um']['within_tolerance']
    assert not lines['fora']['within_tolerance'] and unexplained == ['fora']


def test_each_reason_rule():
    rows = [
        # BNL: interno ficou em DATA -> leu bem menos que a fórmula e com muitos hits.
        row('buffer', 500, 1000, bp__DATA__hits=400, bp__DATA__misses=500, algorithm='nl_join'),
        # Temporários descartados: gravou menos que o estimado.
        row('temp', 1000, 1000, writes=100, est_writes=400),
        # Faixa com estimativa uniforme por min/max errando.
        row('faixa', 300, 150, kind='select', sel_type='range_nonunique', algorithm='select_range',
            path='SECONDARY'),
        # Skew: fallback para nested-loop no hash join.
        row('skew', 5000, 1000, writes=900, est_writes=900, info_json=json.dumps({'skew_fallback': 2})),
    ]
    lines, unexplained = by_id(rows)
    assert 'reaproveitamento do buffer' in lines['buffer']['reason']
    assert 'temporárias' in lines['temp']['reason']
    assert 'não uniforme' in lines['faixa']['reason']
    assert 'skew' in lines['skew']['reason']
    assert unexplained == []


def test_unexplained_listed_separately_and_rules_do_not_overreach():
    rows = [
        # Leu MAIS que a fórmula com hits altos: reaproveitamento não explica.
        row('mais', 1500, 1000, bp__DATA__hits=400, bp__DATA__misses=1100),
        # Gravou MAIS que o estimado: temporários descartados não explicam.
        row('gravou_mais', 1000, 1000, writes=700, est_writes=400),
        # Seleção por igualdade fora da tolerância: a regra de distribuição é só para faixa.
        row('igualdade', 9, 3, kind='select', sel_type='eq_unique'),
    ]
    _, unexplained = by_id(rows)
    assert unexplained == ['mais', 'gravou_mais', 'igualdade']


def test_skips_rows_without_measure_or_estimate():
    na = {'exp_id': 'na', 'status': 'N/A', 'est.reads': '', 'io.reads': ''}
    err = {'exp_id': 'err', 'status': 'error', 'est.reads': '', 'io.reads': ''}
    lines, unexplained = compare([na, err, row('ok', 10, 10)])
    assert [l['exp_id'] for l in lines] == ['ok'] and unexplained == []


def test_tolerance_is_relative_to_the_estimate_on_both_sides():
    # 89 × 100 está 11% abaixo: fora (uma tolerância relativa ao medido aceitaria).
    lines, _ = by_id([row('abaixo', 89, 100), row('acima', 110, 100)])
    assert not lines['abaixo']['within_tolerance'] and lines['acima']['within_tolerance']


def test_output_ratios_are_measured_over_estimated():
    lines, _ = by_id([row('r', 150, 100, writes=30, est_writes=60)])
    assert lines['r']['ratio_reads'] == pytest.approx(1.5)
    assert lines['r']['ratio_writes'] == pytest.approx(.5)


def test_reason_of_one_metric_does_not_explain_the_other():
    rows = [
        # Gravações abaixo (temporários) não explicam leituras 3× acima.
        row('le_mais', 3000, 1000, writes=100, est_writes=400),
        # Leituras abaixo com hits altos não explicam gravações 9× acima.
        row('grava_mais', 500, 1000, writes=900, est_writes=100,
            bp__DATA__hits=400, bp__DATA__misses=500),
    ]
    lines, unexplained = by_id(rows)
    assert unexplained == ['le_mais', 'grava_mais']
    assert 'temporárias' in lines['le_mais']['reason']       # o motivo parcial continua visível


def test_rules_need_their_condition():
    rows = [
        # Leu menos sem hits: não é reaproveitamento do buffer.
        row('sem_hits', 500, 1000, bp__DATA__hits=0, bp__DATA__misses=500),
        # D-P6-13: altura da B+ no info não explica nada, nem diferente da "esperada"
        # (os estimadores já usam a altura medida da árvore montada em massa).
        row('altura', 9, 6, info_json=json.dumps({'height': 4, 'expected_height': 3})),
        # Faixa pelo SCAN: custo b_r, a distribuição não importa.
        row('faixa_scan', 4000, 1962, kind='select', sel_type='range_nonunique', path='SCAN'),
        # Recursão sem fallback de skew (ex.: WORK = 16) é prevista pela fórmula.
        row('recursao', 3000, 2000, info_json=json.dumps({'levels': 1})),
    ]
    _, unexplained = by_id(rows)
    assert unexplained == ['sem_hits', 'altura', 'faixa_scan', 'recursao']


def test_invalid_or_unmeasured_rows_are_pending_not_compared():
    # P6 §5: valid=False bloqueia o relatório; nunca sai como "dentro da tolerância".
    bad = row('invalida', 10, 10, valid='False')
    empty = row('sem_medida', 10, 10)
    empty['io.reads'] = ''
    lines, unexplained = compare([bad, empty, row('boa', 10, 10, valid='True')])
    assert [l['exp_id'] for l in lines] == ['boa']
    assert [(l['exp_id'], l['reason'].split(' ')[0]) for l in unexplained] == [
        ('invalida', 'resultado'), ('sem_medida', 'linha')]


def test_error_rows_with_numbers_are_skipped():
    err = row('err', 50, 10)
    err['status'] = 'error'
    lines, unexplained = compare([err])
    assert lines == [] and unexplained == []


def test_sorted_pointers_explain_only_reading_less_than_the_estimate():
    # O estimador da P4 assume 1 bloco por ponteiro (fetch convencional). Com sort_ptrs,
    # ponteiros do mesmo bloco saem de 1 leitura: medido < estimado é esperado. A regra
    # não pode explicar o contrário (ler MAIS que o estimado) nem a linha sem ordenação.
    sel = dict(kind='select', algorithm='select_eq', sel_type='eq_unique', path='SECONDARY')
    rows = [row('sorted_less', 40, 400, sort_ptrs=True, **sel),
            row('sorted_more', 800, 400, sort_ptrs=True, **sel),
            row('unsorted_less', 40, 400, sort_ptrs=False, **sel)]
    lines, unexplained = by_id(rows)
    assert 'ponteiros ordenados' in lines['sorted_less']['reason']
    assert set(unexplained) == {'sorted_more', 'unsorted_less'}



# ---------------------------------------------------------------- regras da rodada final (#21)

def test_index_hits_explain_the_indexed_nested_loop():
    # INL real da rodada final: 99 987 hits em INDEX e só 1 561 em DATA (abaixo de 10% dos pedidos
    # de DATA). A regra antiga, só com DATA, deixava a linha sem motivo.
    line = row('inl', 54451, 151664, algorithm='nl_join', bp__hits=101548, bp__requests=155999,
               bp__DATA__hits=1561, bp__DATA__misses=54438)
    lines, unexplained = by_id([line])
    assert 'reaproveitamento do buffer' in lines['inl']['reason'] and unexplained == []


def test_temp_pages_kept_explain_reads_only_up_to_the_writes_saved():
    rows = [
        # Hash join real: 1 366 gravações a menos e 1 366 leituras a menos.
        row('hj', 11584, 12950, writes=5150, est_writes=6516),
        # Leu 3 000 a menos mas só deixou de gravar 300: o motivo não cobre as leituras.
        row('demais', 7000, 10000, writes=700, est_writes=1000),
    ]
    lines, unexplained = by_id(rows)
    assert 'não são relidas' in lines['hj']['reason'] and unexplained == ['demais']


def test_unique_equality_by_scan_depends_on_the_record_position():
    rows = [row('eq_scan', 45, 832, kind='select', sel_type='eq_unique', path='SCAN'),
            row('eq_index', 9, 3, kind='select', sel_type='eq_unique', path='SECONDARY')]
    lines, unexplained = by_id(rows)
    assert 'posição do registro' in lines['eq_scan']['reason'] and unexplained == ['eq_index']


# ---------------------------------------------------------- refazer a rodada após o #136 (#70)

def test_hash_inner_ceiling_of_the_indexed_nested_loop():
    # D-P4-08: o INL cobra cada busca no hash pela cadeia mais longa (teto). Linha real da nova
    # rodada: curso ⋈ aluno com aluno em hash por curso, 2 + 50 × 206 = 10 302 estimadas contra
    # 1 694 lidas (a cadeia média, 34, dá 1 702). Zero hits: só a regra do teto explica.
    inl = dict(algorithm='nl_join', variant='indexed', r_org='HEAP', s_org='HASH',
               info_json=json.dumps({'outer': 'r'}))
    rows = [
        row('teto', 1694, 10302, **inl),
        # O teto passou do medido para baixo: não é o motivo, fica pendente.
        row('acima', 12000, 10302, **inl),
        # Interno em B+ (r externo, s em BTREE): a regra não vale.
        row('btree', 1694, 10302, **{**inl, 's_org': 'BTREE'}),
        # Externo s: o interno é r, que é heap; s em hash não importa.
        row('outro_lado', 1694, 10302, **{**inl, 'info_json': json.dumps({'outer': 's'})}),
        # Interno em hash com N e seed iguais aos do outro lado (c_hash_eq) também é hash.
        row('hash_eq', 27832, 32253, **{**inl, 'r_org': 'HASH_EQ', 's_org': 'HASH_EQ'}),
    ]
    lines, unexplained = by_id(rows)
    assert 'cadeia mais longa' in lines['teto']['reason']
    assert 'cadeia mais longa' in lines['hash_eq']['reason']
    assert set(unexplained) == {'acima', 'btree', 'outro_lado'}
