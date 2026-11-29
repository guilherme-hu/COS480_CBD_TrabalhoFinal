"""Escolha da política de substituição por operação (#16, P6 §4.4). Camada 1, dono: P6.

Lê o `summary.csv` do experimento de política (`python -m bench.run --only policy`) e grava:
- `bench/policy_choice.json`: a política de cada chave de `POLICY_KEYS`, que a matriz usa
  (`bench.matrix.POLICY_BY_OPERATION`);
- `results/policy/choice.csv`: a tabela do relatório, uma linha por (operação, linha da matriz)
  com as leituras e seeks de cada política, mais o caso de flooding do BNL.
Decisões: D-P6-15 (regra de escolha). Ver docs/decisoes/P6.md.
Regra: em cada chave, vence a política com menos `io.reads` somadas sobre as linhas da chave
(o resultado do trabalho é o número de blocos transferidos); empate em leituras -> menos
`io.seeks`; empate nos dois -> LRU, a política geral dos livros (SKS §13.5.1). O flooding
não entra na soma: ele usa DATA = b_inner − 4, que a matriz não usa; vai para a tabela como
demonstração do caso de livro.
"""
import argparse
import csv
import json
from pathlib import Path

from bench.matrix import POLICY_CHOICE, POLICY_KEYS, POLICY_LEVELS, policy_key
from bench.run import read_rows
from cbd.contracts import Policy

POLICIES = tuple(p.value for p in POLICY_LEVELS)
AREAS = ('DATA', 'INDEX', 'WORK')


def _parse(row):
    """(política, flood, exp_id da matriz) de um exp_id `policy.<p>[.flood].<exp_id>`."""
    _, name, rest = row['exp_id'].split('.', 2)
    flood = rest.startswith('flood.')
    return name.upper(), flood, rest.removeprefix('flood.')


def choose(rows):
    """(escolha, tabela) a partir das linhas do summary.csv do experimento.

    escolha = {chave: Policy}; tabela = linhas do choice.csv. ValueError se faltar uma
    política para alguma linha, se alguma linha não for ok/valid (a escolha não pode sair
    de uma medição errada) ou se uma chave de POLICY_KEYS não tiver medição.
    """
    cells = {}
    for row in rows:
        if not row['exp_id'].startswith('policy.'):
            continue
        if row['status'] != 'ok' or row['valid'] != 'True':
            raise ValueError(f"{row['exp_id']}: status={row['status']} valid={row['valid']}; "
                             'meça de novo antes de escolher')
        policy, flood, exp_id = _parse(row)
        key = 'flood' if flood else policy_key(row['algorithm'], row['config'], row['path'])
        cells.setdefault((key, exp_id), {})[policy] = row
    table, totals = [], {}
    for (key, exp_id), by_policy in sorted(cells.items()):
        missing = set(POLICIES) - set(by_policy)
        if missing:
            raise ValueError(f'{exp_id}: falta medir {sorted(missing)}')
        line = dict(key=key, exp_id=exp_id, variant=by_policy[POLICIES[0]]['variant'],
                    area_data=by_policy[POLICIES[0]]['area_data'])
        for policy in POLICIES:
            reads, seeks = (int(float(by_policy[policy][c])) for c in ('io.reads', 'io.seeks'))
            line[f'{policy}.reads'], line[f'{policy}.seeks'] = reads, seeks
            # Hits por área: mostram ONDE a política fez diferença (cada área tem a sua).
            for area in AREAS:
                value = by_policy[policy].get(f'bp.{area}.hits', '')
                line[f'{policy}.{area}.hits'] = int(float(value)) if value not in ('', None) else ''
            if key != 'flood':
                total = totals.setdefault(key, {}).setdefault(policy, [0, 0])
                total[0] += reads
                total[1] += seeks
        table.append(line)
    absent = set(POLICY_KEYS) - set(totals)
    if absent:
        raise ValueError(f'chaves sem medição: {sorted(absent)}')
    # D-P6-15: menos leituras; depois menos seeks; depois LRU (ordem de POLICY_LEVELS).
    choice = {key: Policy(min(POLICIES, key=lambda p: (*totals[key][p], POLICIES.index(p))))
              for key in POLICY_KEYS}
    return choice, table, totals


def write(choice, table, totals, choice_path, table_path, dataset):
    choice_path.write_text(json.dumps({
        'rule': 'D-P6-15: menos io.reads somadas por chave; empate -> menos io.seeks; empate -> LRU',
        'dataset': dataset,
        'choice': {k: v.value for k, v in choice.items()},
        'totals': {k: {p: dict(reads=r, seeks=s) for p, (r, s) in v.items()} for k, v in totals.items()},
    }, indent=2, ensure_ascii=False) + '\n')
    table_path.parent.mkdir(parents=True, exist_ok=True)
    columns = ['key', 'exp_id', 'variant', 'area_data'] + [f'{p}.{c}' for p in POLICIES
                                                            for c in ('reads', 'seeks')]
    columns += [f'{p}.{a}.hits' for p in POLICIES for a in AREAS]
    with table_path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns + ['chosen'])
        writer.writeheader()
        for line in table:
            chosen = '' if line['key'] == 'flood' else choice[line['key']].value
            writer.writerow(dict(line, chosen=chosen))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--summary', type=Path, default=Path('results/policy/summary.csv'))
    parser.add_argument('--choice', type=Path, default=POLICY_CHOICE)
    parser.add_argument('--table', type=Path, default=Path('results/policy/choice.csv'))
    args = parser.parse_args()
    rows = read_rows(args.summary)
    datasets = {r['dataset'] for r in rows}
    if len(datasets) != 1:
        parser.error(f'{args.summary}: esperava uma base só, achei {sorted(datasets)}')
    choice, table, totals = choose(rows)
    write(choice, table, totals, args.choice, args.table, datasets.pop())
    for key in POLICY_KEYS:
        t = totals[key]
        print(f"{key:16} {' '.join(f'{p}={t[p][0]}' for p in POLICIES)} -> {choice[key].value}")
    for line in table:
        if line['key'] == 'flood':
            print(f"flood (DATA={line['area_data']}) "
                  + ' '.join(f"{p}={line[f'{p}.reads']}" for p in POLICIES))


if __name__ == '__main__':
    main()
