# Pendências externas — P4

Conferido em 29/11/2026 com `origin/main` em `6830d68`, na branch
`p4/59-btree-pendencias`. **Todas as dependências externas da P4 estão
fechadas.** O histórico do quadro de 26/11 está no fim deste arquivo.

| P4 | Dependência | Situação em 29/11 | Evidência |
| :--- | :--- | :--- | :--- |
| #54 · Adaptador B+ | P3 #49 e #53 (fechadas) | Resolvida | `test_access_with_real_btree` roda e passa; `test_p4_real_btree_paths_and_cursor_cleanup` do P3 cobre `read_ordered` e `lookup` em B+ primária e secundária |
| #58 · Consumo no sort-merge | P5 #66 (fechada, PR #123) | Resolvida | O sort-merge da P5 divide `mem` entre os sorts e fecha os cursores; `test_external_sort_interleaves_two_real_work_streams` passa |
| #59 · B+ e faixa por índice | P3 #49 e #53 | Resolvida nesta branch | `test_p4_real_btree_selections_cost_and_sort_ptrs`: igualdade primária 2 = 2, secundária 4 = 4, faixa de 50% dentro de ±10%; com `sort_ptrs`, menos da metade das leituras. Decisões D-P4-04 a D-P4-07 |
| #59 · Argumentos dos estimadores | P6 #36 (fechada) | Resolvida | `bench/run.py` separa `OPERATOR_ONLY_ARGS = {'sort_ptrs'}` |
| #60 · Casos B+ e cobertura da matriz | P3 e P6 | Resolvida nesta branch | Matriz completa na base pequena com carga física e B+ real (`--default-policy`): 149 experimentos da P4, 831 execuções válidas contra o SQLite, nested-loop em a–e, nenhum INL acima do estimado e nenhum experimento fora de ±15% depois de D-P4-08 |
| #60 · Política oficial | P6 #16 (fechada) | Resolvida | `bench/policy_choice.json`: MRU no nested-loop em blocos, LRU no indexado, MRU nas seleções por índice |
| #67 · Aceite do grupo | P1 #72 | Só falta o aceite pelo PR desta branch | O #72 (post-mortem do grupo) depende da P4, não o contrário |

## Histórico (quadro de 26/11/2026)

Em 26/11 as pendências eram: a B+ do P3 ausente (#54, #59, #60), o
sort-merge da P5 ausente (#58), o `sort_ptrs` passado aos estimadores pela
bancada (#36) e a escolha de política na matriz (#16). As verificações que a
`main` já liberava naquela data continuam válidas e estão em
[stress.md](stress.md) e no [estado da P4](ESTADO.md).
