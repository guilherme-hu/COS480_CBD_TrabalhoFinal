# Estado da parte P6 — atualizado em 29/11 (fechamento)

**Parte concluída.** Todas as issues da P6 estão fechadas (#3–#27, #36, #90, #94, #114, #115).
A rodada final em escala 1 está versionada, e o relatório técnico (PDF de 26 páginas) está em
`docs/relatorio/relatorio.pdf`. O post-mortem está em `ai/P6/post_mortem.md`.

## Pronto (com teste que prova)
- Base e carga de trabalho no escopo, plano físico com 26 variantes (23 + 4 de manutenção, B+ só
  em massa) e carga física pela pilha real: `tests/test_data_preparation.py`.
- Matriz de 237 experimentos (121 joins, 98 seleções, 18 fatores) e orquestrador (CSV §6.3,
  validação SQLite, repetições, `--resume` com conferência de configuração): `tests/test_matrix.py`,
  `tests/test_run.py`.
- Experimento de política (#16, D-P6-15) e manutenção +10%/−10% (#17, D-P6-12):
  `tests/test_policy.py`, `tests/test_maintenance.py`.
- Integração ponta a ponta com a pilha real (#15, D-P6-14): `tests/integration/test_bench_e2e.py`.
- Estresse ingênuo × refatorado do orquestrador (#18): `tests/stress/test_p6_stress.py`, `ai/P6/stress.md`.
- Rodada final (#20, #21, D-P6-17): 237 experimentos, 891 medições, 235 válidas e 2 N/A, em
  33,5 min. Estimado × medido sem pendências (`results/compare_cost.csv`).
- Relatório (#24–#26): capítulos 1–6, partes geradas, figuras, recomendações e PDF.

## Em andamento
- Nada.

## Falta
- **Rever com o integrante as decisões provisórias** D-P6-15, D-P6-16 e D-P6-17 (abaixo).
- Fora da P6: P1 consolida os post-mortems (#72); slides e ensaio (#73, PR #117 em rascunho, do P2).


## Requisitos do enunciado cobertos
| Enunciado § | Onde está | Teste que prova |
| :--- | :--- | :--- |
| §6.4 base universitária | `bench/schema.py`, `bench/generator.py` | `test_schema_is_architecture_contract`, `test_generator_types_uniqueness_and_determinism` |
| §5.1 NATURAL JOIN, 3 combinações de tamanho | `bench/workload.py` (`JOINS`) | `test_all_workload_results_against_python` |
| §5.1 algoritmos × configurações a–e | `bench/matrix.py` (`join_experiments`) | `test_join_matrix_size`, `test_config_paths_match_architecture` |
| §5.1.3 interna × externa | linhas `outer_*`/`build_*` da matriz | `test_join_matrix_size` |
| §5.2 seleções (UNIQUE =, NOT UNIQUE faixa), caminhos a–c, 1% e 50%; §4.2 secundário clustering sobre B+ e hash | `bench/workload.py`, `bench/matrix.py` | `test_select_matrix_counts`, `test_select_values_come_from_workload` |
| §5 verificação contra referência (SQLite) | `bench/sqlite_ref.py`, `bench/run.py` (`valid`) | `test_validation_detects_extra_or_missing_tuple_without_touching_counters` |
| §6 repetições até < 5% no tempo, mínimo 3, contadores idênticos | `bench/run.py` (`stable`, `run`) | `test_stable_measure_stops_at_three`, `test_unstable_time_repeats_until_ten`, `test_io_divergence_is_flagged_nondeterministic` |
| §6 retomada da rodada sem misturar bases | `bench/run.py` (`dataset`, `load_previous`, `last_attempt`) | `test_rows_carry_dataset_and_resume_refuses_other_dataset`, `test_resume_retries_error_but_not_na`, `test_resume_drops_truncated_last_line_and_checks_header`, `test_summary_refuses_mixed_datasets_and_filters_by_dataset` |
| §6.1.2 contagem de blocos/buffer por operação | `bench/run.py` (`measure`) + `cbd/engine.py` | `test_row_counts_whole_output_inside_window`, `test_cold_flushes_before_resetting` |
| §7.3 folha de rosto com nome e DRE de todos | `bench/report.py` (`cover`, `members`) | `test_cover_has_every_member_with_dre` |
| §7.2.2 relatório: base e metodologia | `docs/relatorio/03_base.md`, `04_metodologia.md`, `gerado/` | `test_base_tables_come_from_base_stats`, `test_generated_parts_are_up_to_date` |
| §6.1.3 / §7.2.2.b estimado × medido com motivo | `bench/compare_cost.py` | `test_each_reason_rule`, `test_unexplained_listed_separately_and_rules_do_not_overreach` |
| §7.2.2.b gráficos com medido ao lado do estimado | `bench/plots.py` | `test_one_command_writes_every_figure`, `test_join_series_takes_the_13_configs_and_marks_na` |
| §6 um fator por vez (bloco, toss, prefetch, WORK) | `bench/matrix.py` (`factor_experiments`) | `test_each_factor_row_changes_only_its_factor`, `test_factor_rows_reuse_main_matrix_queries` |
| §7.2.2.a opções de projeto justificadas com as preteridas | `docs/relatorio/02_opcoes_de_projeto.md`, `bench/report.py` (`decision_cards`, `decisions_section`) | `test_every_decision_card_is_justified_in_the_design_chapter`, `test_malformed_cards_raise_instead_of_vanishing` |
| §6.1.3 / §7.2.2.b–c resultados, recomendações e PDF | `bench/report.py` (`results_section`), `docs/relatorio/05_resultados.md`, `06_conclusao.md`, `relatorio.pdf` | `test_results_section_marks_winner_status_and_eq_mean`, `test_tied_algorithms_are_all_marked_as_winners`, `test_generated_parts_are_up_to_date` |
| §6 rodada final completa, ≤ 4 h | `results/raw/final.csv`, `results/summary.csv` (D-P6-17) | 235 linhas `valid = True`, 2 N/A; 33,5 min (PR #129) |
| §6 matriz ponta a ponta com a pilha real, base reaberta com outra política, `--resume` | `tests/integration/test_bench_e2e.py` (D-P6-14) | `test_whole_matrix_is_valid_with_the_real_stack`, `test_every_join_variant_runs`, `test_reopen_the_base_with_another_policy_without_regenerating`, `test_resume_does_not_duplicate` |
| §6.2 política de substituição mais apropriada por operação | `bench/matrix.py` (`policy_experiments`, `POLICY_BY_OPERATION`), `bench/policy.py`, `results/policy/` (D-P6-15) | `test_policy_experiments_cover_every_operation_with_both_policies`, `test_choose_fewest_reads_then_seeks_then_lru`, `test_matrix_rows_take_the_policy_of_their_operation`, `test_run_refuses_a_matrix_without_the_policy_measured_on_this_base` |
| §6.1.1 ocupação antes/depois da manutenção (+10%/−10%) | `bench/maintenance.py`, `results/occupancy.csv` (D-P6-12) | `test_occupancy_csv_before_and_after_on_every_maintenance_copy`, `test_maintain_really_deletes_and_inserts`, `test_same_seed_same_maintenance_and_other_seed_changes_it`, `test_btree_rows_are_bulk_only_with_measured_height` |

## Desvios ou dúvidas sobre o contrato
- `Experiment.op`/`cost_fn` guardam o **nome** da função; `bench/run.py` resolve por `OPERATORS`.
- CLI: `python -m bench.run --data <pasta>` em vez de `--scale`.
- Nas configs b–e o nested-loop medido é o indexado (D-P4-01); o relatório declara isso.
- O guia P6 §4.3 citava `info={"sel": ...}` nas `*_cost`; a arquitetura §7 não tem: vale a arquitetura.

## Armadilhas conhecidas / bugs abertos
- A rodada exige `bench/policy_choice.json` medido na mesma base. Numa base nova, rode
  `--only policy` e `python -m bench.policy` antes, ou use `--default-policy` em desenvolvimento.
- `--resume` precisa de `--output` e recusa linhas medidas com outra configuração (política,
  áreas, toss, prefetch).
- A validação compara `(count, soma dos hash_value da PK lógica)`: uma coluna não-chave errada
  passa (limitação declarada no relatório).
- `compare_cost`: os limiares (10% ou 1 bloco; hits ≥ 10% dos pedidos ao buffer) são do P6, não
  dos livros.
- Política e manutenção aparecem no relatório como tabelas, sem figura própria.
- O `#19` leu "os scans" do guia §4.4 como as faixas em `cr` pelo caminho a.
- Na pasta local podem existir cópias " 2" não versionadas de arquivos da P4. Elas inflam a
  contagem da suíte; conte numa worktree limpa.

## Decisões provisórias a rever
- **D-P6-15** (política por operação): regra aplicada pelo agente. O ponto a discutir é se
  diferenças ≤ 0,3% (hash join, sort-merge) devem virar LRU (opção C do cartão).
- **D-P6-16** (janela das 3 últimas repetições): adotada para a rodada não gastar 10 repetições
  por um tempo fora da curva.
- **D-P6-17** (escala 1): os volumes do enunciado, 33,5 min de rodada.
