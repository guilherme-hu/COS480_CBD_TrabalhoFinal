# Post-mortem — P6 (Bernardo Brandão Pozzato C. Costa)

## O que foi construído

A bancada de teste inteira (camada 1):
- **Base e carga de trabalho.** Gerador determinístico da base universitária e referência SQLite
  com as respostas esperadas. Plano físico com 26 variantes por tabela/organização, carregado pela
  pilha real (P1–P3).
- **Experimentos.** Matriz de 237 experimentos: 121 joins nas configurações a–e e 3 combinações de
  tamanho, 98 seleções e 18 de fator único. Mais o experimento de política (22 medições) e a carga
  de manutenção +10%/−10%.
- **Medição.** Orquestrador com janela de medição cold → snapshot, 3 a 10 repetições, validação
  contra o SQLite, `--resume` e `summary.csv`.
- **Análise.** Estimado × medido com motivo por regra, figuras e relatório técnico gerado (capítulos
  em Markdown, tabelas e índice de cartões gerados, PDF).
- **Rodada final.** Escala 1, 891 medições em 33,5 min: 235 linhas válidas e 2 N/A esperadas, sem
  nenhuma diferença estimado × medido sem motivo. Refeita em 30/11 depois do #134 e do #136 (#70):
  879 medições em 34,9 min, as mesmas 235 válidas e 2 N/A. As novas estimativas do INL (D-P4-08)
  deixaram 7 diferenças sem motivo, explicadas por uma regra nova do `compare_cost`.

## Prompts-chave e o código bruto devolvido

1. "Pode ir resolvendo as issues de forma a implementar minha parte" (08/11). Daí saiu a primeira
   versão de matriz e orquestrador: [run_v1.py](raw/run_v1.py), [matrix_joins_v1.py](raw/matrix_joins_v1.py),
   [matrix_selects_v1.py](raw/matrix_selects_v1.py) e [matrix_factors_v1.py](raw/matrix_factors_v1.py).
2. Estimado × medido, figuras e relatório (09–19/11): [compare_cost_v1.py](raw/compare_cost_v1.py),
   [plots_v1.py](raw/plots_v1.py), [report_v1.py](raw/report_v1.py) e [report_decisoes_v1.py](raw/report_decisoes_v1.py).
3. "Fecha o que falta" (29/11), com as decisões delegadas: [policy_v1.py](raw/policy_v1.py) e
   [maintenance_v1.py](raw/maintenance_v1.py), além da rodada final e do fechamento do relatório.

## Defeitos que a IA cometeu

Lista completa em [review.md](review.md); abaixo, os que mais pesariam no resultado.

| Defeito | Categoria | Como foi achado | Correção | Teste que impede a volta |
| :--- | :--- | :--- | :--- | :--- |
| Exceção num operador derrubava a rodada inteira | corretude | autorrevisão (08/11) e estresse (a versão bruta aborta entre o 3º e o 9º de 300) | status `error` e a rodada segue | `test_operator_bug_is_recorded_not_fatal_unless_pins_leak`, `tests/stress/test_p6_stress.py` |
| Regra dos 5% aceitava contagens diferentes entre repetições | contagem de I/O | revisão do P2 (PR #35) | contadores idênticos em todas as repetições, senão `nondeterministic` | `test_io_divergence_is_flagged_nondeterministic` |
| `summary.csv` e `--resume` misturavam bases diferentes | corretude | revisão do P2 (PR #35) | `dataset` (hash do `workload.json`) em cada linha | `test_rows_carry_dataset_and_resume_refuses_other_dataset` |
| `--resume` reaproveitava linhas de outra política/áreas | corretude | 2 revisores independentes (#18) | `config_mismatch` recusa | `test_resume_refuses_rows_measured_with_another_configuration` |
| Saída malformada virava `PinLeak` em vez de `error` | corretude | revisor independente (#18) | fechar o gerador antes de conferir pins | `test_malformed_output_becomes_error_row_not_pinleak` |
| Matriz rodava toda em LRU sem aviso se faltasse a escolha de política | aderência | 2 revisores independentes (#18) | `bench.run` recusa sem a escolha medida na mesma base | `test_run_refuses_a_matrix_without_the_policy_measured_on_this_base` |
| `measure` passava `sort_ptrs` ao `cost_fn` | contrato | P4, rodando o estimador real (PR #108) | `OPERATOR_ONLY_ARGS` | `test_sort_ptrs_goes_to_the_operator_but_not_to_the_cost_function` |
| Teste de integração conferia M e política só no metadado da linha | qualidade de teste | revisores + mutação (#15) | M lido de `bp.capacity(WORK)`; política provada por *flooding* | `test_whole_matrix_is_valid_with_the_real_stack`, `test_reopen_the_base_with_another_policy_without_regenerating` |
| Manutenção: testes não viam índice, intercalação nem janela de I/O (4 mutações sobreviviam) | qualidade de teste | revisor de testes (#18) | 4 testes novos; as 4 mutações morrem | `tests/test_maintenance.py` |
| PK `(dre, turma)` repetida nas inscrições novas | corretude | revisor independente (#18) | sorteio até a PK não existir | `test_new_inscricoes_never_repeat_the_primary_key` |
| Afirmações do relatório que não batiam com as tabelas (3) | documentação | conferência contra as tabelas antes do PR (#26) | texto corrigido | — (revisão manual) |

## Refatorações e por quê

- **Orquestrador:** o bruto media 1 vez e gravava. O atual repete de 3 a 10 vezes e compara os
  contadores. Também valida contra o SQLite fora da janela, grava `N/A`/`error` sem parar,
  retoma do ponto de queda e confere base e configuração. Tudo isso por corretude: sem essas
  partes, uma rodada de 33 min parava no primeiro bug de operador e nenhum resultado errado era
  detectado.
- **Regra de parada (D-P6-16):** passou para a janela das 3 últimas repetições, por tempo de
  rodada. No experimento de política, 6 de 22 linhas iam a 10 repetições por um único tempo fora
  da curva.
- **`compare_cost`:** três regras novas depois da rodada final, cada uma conferida nos contadores
  do buffer antes de virar regra: hits de todas as áreas, temporárias não relidas e posição do
  registro no scan. O objetivo era explicar as diferenças, não escondê-las.

## Evidência: ingênuo × refatorado

[stress.md](stress.md): 300 experimentos com falhas sorteadas, em 3 seeds.

| Versão | Rodada abortou? | Medidos | Inválidos/não determinísticos detectados |
| :--- | :--- | ---: | ---: |
| ingênuo (seed 1) | TypeError no 9º | 8/300 | 0/37 |
| refatorado (seed 1) | não | 300/300 | 37/37 |
| ingênuo (seed 2) | RuntimeError no 3º | 2/300 | 0/32 |
| refatorado (seed 2) | não | 300/300 | 32/32 |

## Estimado × medido

Das 235 linhas comparadas, **166 ficaram dentro da tolerância** (10% ou 1 bloco) e as 69 restantes
têm motivo. Bateu exato em BNL, scans e GRACE com heap (ex.: BNL `a`, 94 787 = 94 787 com LRU;
hash join `a`, 15 403 contra 15 471). Ficou longe, por motivo conhecido:
- **INL** (de 1,2× a 27× abaixo do estimado; 27× em c B+–B+, onde as buscas chegam em ordem): a fórmula não assume reuso, e a raiz e o nível interno da
  B+ ficam no buffer (99 987 hits em INDEX numa linha).
- **Faixa em `cr` por índice:** a distribuição normal truncada foge da estimativa uniforme
  min/max.
- **Joins sobre arquivo hash:** as temporárias que ficam em WORK não são gravadas nem relidas
  (1 366 a menos nas duas métricas).

## Decisões que mudaríamos hoje

- **D-P6-15:** o integrante manteve a regra única (menor contagem) por consistência e registrou
  a divergência do livro no hash join e no sort-merge (MRU por ≤ 0,3%). Hoje, eu deixaria essa
  observação escrita desde a primeira versão do cartão.
- **Política e manutenção:** ter figura própria para os dois desde o começo, em vez de só tabela.
- **Rodada final antes:** rodar em escala 1 assim que a pilha ficou completa. As três regras do
  `compare_cost` e os defeitos do `--resume` só apareceram com a base real.

## Lições sobre usar IA nesta parte

- **O que achou defeitos foi pedir revisão a quem não viu o raciocínio.** Os quatro revisores de
  contexto limpo acharam os defeitos de `--resume`, `PinLeak` e PK repetida, que a autorrevisão
  tinha deixado passar.
- **Mutação mede teste melhor que cobertura.** 13 de 25 mutações sobreviviam a testes que
  "passavam".
- **A IA escreve números plausíveis com facilidade.** Três frases do relatório estavam erradas
  ("uma ordem de grandeza" eram 6×). Toda afirmação numérica precisa ser conferida contra a tabela
  gerada.
- **Dublês escondem divergência de contrato.** O `sort_ptrs` no `cost_fn` só apareceu com o
  estimador real da P4.
- **Delegar decisões acelera, mas cria dívida.** As 3 decisões provisórias desta sessão (D-P6-15,
  16, 17) foram revistas com o integrante no mesmo dia. Na revisão apareceu um erro do agente: o
  cartão D-P6-17 dizia "volumes do enunciado", e a proposta não fixa volumes.
