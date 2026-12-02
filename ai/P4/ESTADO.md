# Estado da parte P4 — atualizado em 30/11/2026

## Pronto (com teste que prova)

- #54. B+ primária e secundária testadas pelo adaptador com P3 real.
  Os casos de heap e hash e o encerramento dos cursores estão cobertos.
- #58. Ordenação em WORK, encerramento e contagem testados a frio.
  O sort-merge do P5 (#66) consome a ordenação e divide a reserva.
- #59. A3 e A5 têm casos frios controlados com tolerância de um bloco.
  A faixa de 50% também mede o erro de A5 com empates em cr e o modelo
  aproximado de A6 com LRU/MRU. Com três quadros DATA, os RIDs ordenados
  leram até os blocos do arquivo, e o caminho convencional se aproximou
  de uma leitura por ponteiro. A bancada filtra `sort_ptrs` dos estimadores.
- #60. INL com teto físico por área em cache frio, incluindo chaves
  concentradas e dados alterados desde o último analyze. As regressões
  verificam as tuplas, I/O e zero pins. A rodada diagnóstica em escala
  0,002 teve 137 resultados válidos contra SQLite e dois N/A esperados.
  Nos 36 casos de INL, nenhum medido superou o estimado.
- #64. Estresse da P4 com seed explícita, M = 3, 150 páginas por lado
  e SQLite. BNL revisado com 22.650 leituras e sort com 1.050 leituras
  e 900 gravações. O BNL ingênuo executável excedeu a reserva. Veja
  [stress.md](stress.md) e os testes em `tests/stress/test_p4_stress.py`.
- #67. Cartões, [post-mortem](post_mortem.md), guia de estudo, prompts,
  bruto e histórico de revisão reunidos no PR #136.
- Validação da branch de integração com a main 5467024: 1.134 testes
  aprovados e um pulado (geração opcional de PDF). Das verificações da
  P4, 34 casos de integração física e estresse passaram.

## Em andamento

- Revisão e integração do PR #136 em main. O aceite técnico, os testes
  e as decisões atribuíveis à P4 estão neste PR.

## Falta

- P6. Atualizar as medições da rodada final e tabelas do relatório com a
  versão integrada e a política escolhida.
- P1. Consolidar o estresse do sistema (#70) e incorporar este registro
  ao post-mortem do grupo (#72).
- Grupo. Aprovar e integrar o PR #136, com o fechamento das issues pelo
  merge. Veja [Pendências externas](PENDENCIAS_EXTERNAS.md).

## Requisitos do enunciado cobertos

| Enunciado § | Onde está | Teste que prova |
| :--- | :--- | :--- |
| §5.1 Leitura das entradas e buscas diretas | `cbd/exec/access.py` | `test_access_paths`, `test_access_with_real_heap_and_hash` e `test_access_with_real_btree`. |
| §5.1 Nested-loop em blocos e indexado | `cbd/exec/nested_loop.py` | `test_bnl_exact_cost`, `test_bnl_flooding`, `test_inl_real_index_counts_and_agrees_with_block`, `test_inl_cost_bounds_a_skewed_key`, `test_inl_cost_bounds_changes_after_analyze` e `test_p4_nested_loop_through_the_bench_with_available_storage`. |
| §5.1 Orientação e consultas mestre-detalhe | `cbd/exec/nested_loop.py`, `bench/workload.py`, `bench/matrix.py` | `test_outer_choice_and_cost_use_the_same_plan` prova a escolha, e a integração com a bancada cobre as três consultas lógicas e orientações forçadas. A base pequena serve para integração, e a rodada final com a revisão do estimador é da P6. |
| §5.1 Ordenação externa para sort-merge | `cbd/exec/external_sort.py` | `test_external_sort_with_real_storage` mede I/O e `test_external_sort_interleaves_two_real_work_streams` prova que dois fluxos cabem na área WORK real. Consumido pelo sort-merge da P5 (#66). |
| §5.2 Igualdade em `dre` e faixa em `cr`, caminhos a–c | `cbd/exec/selection.py` e `bench/matrix.py` | `test_p4_heap_and_primary_hash_selections_through_the_bench`, `test_p4_secondary_hash_selection_against_sqlite`, `test_p4_real_btree_selections_cost_and_sort_ptrs`, `test_select_eq_primary_btree_non_unique_cost_includes_group_boundary` e a matriz física da bancada com faixas de 1% e 50%. |
| §5 Comparação com referência | `bench/sqlite_ref.py`, `bench/run.py` e testes P4 de integração e estresse | `test_p4_bnl_stress_physical` compara as tuplas inteiras e a assinatura, e `test_p4_sort_stress_physical` compara a ordenação. A bancada valida contagem e assinatura de chaves. |
| §7.2.3 Bruto, revisão e estresse | `ai/P4/raw/`, `ai/P4/stress.md` e `ai/P4/post_mortem.md` | `test_p4_historical_bnl_extra_pass` comprova uma varredura a menos. `test_p4_bnl_stress_physical` mede os três BNLs e `test_p4_sort_stress_physical` mede o sort. |

## Desvios ou dúvidas sobre o contrato

- A bancada usa as assinaturas existentes e filtra `sort_ptrs` dos
  estimadores (#36). As linhas ordenadas trazem o estimado convencional.
- O teto do INL vale para leituras em cache frio com dados físicos. Seeks
  e o fallback sem estatísticas físicas continuam aproximações.
- Sem uma restrição UNIQUE efetiva, entradas externas podem repetir a
  chave mais frequente. O teto pode ficar alto quando DATA não comporta
  os arquivos. A rodada final deve interpretar esse valor como limite.

## Armadilhas conhecidas / bugs abertos

- O custo da ordenação assume blocagem comparável entre passadas. Os
  números físicos de estresse valem no cenário controlado com LRU,
  prefetch desligado e páginas densas.
- A faixa por índice usa um modelo médio, sensível à seletividade real,
  à ordem dos acessos e à política do buffer.
- A base de escala 0,002 verifica integração e resultados. A campanha
  física final segue as condições de tamanho definidas pela P6.

## Decisões provisórias a rever

Nenhuma. A P4 assumiu D-P4-04 a D-P4-07 e revisou D-P4-08 em 30/11.
As propostas originais de Enzo por delegação permanecem atribuídas a ele
nos [cartões de decisão](../../docs/decisoes/P4.md).
