# Post-mortem — P4 (Raphael)

## O que foi construído

A parte P4 fornece o adaptador de caminhos de acesso, seleções por igualdade
e faixa, a ordenação externa consumida pelo sort-merge da P5 e nested-loop
em blocos e indexado. Os operadores devolvem iteradores e têm estimadores
de custo em blocos. O trabalho local inclui testes de escopo, vida útil de
cursores, orçamento WORK e estresse com SQLite.

## Prompts-chave e código bruto devolvido

1. Iniciar o trabalho pelo adaptador #54. [`access_v1.py`](raw/access_v1.py).
2. Implementar seleções e nested-loop #59/#60, definindo o externo automático
   e o limite de lote. [`selection_v1.py`](raw/selection_v1.py) ·
   [`nested_loop_v1.py`](raw/nested_loop_v1.py).
3. Finalizar a ordenação externa #58 com bytes codificados e fusão final
   com até `M` entradas. [`external_sort_v1.py`](raw/external_sort_v1.py).

O [log de prompts](prompts.md) registra as instruções completas. A versão
[`nested_loop_unbounded_baseline.py`](raw/nested_loop_unbounded_baseline.py)
foi criada para a comparação controlada da #64. O código inicial histórico
de nested-loop também foi executado no estresse e permanece preservado.

## Defeitos que a IA cometeu

| Defeito | Categoria | Como foi achado | Correção | Teste que impede a volta |
| :--- | :--- | :--- | :--- | :--- |
| Adaptador reavaliava o `JoinSide` mutável depois de validar. | Corretude | Dois testes alteraram o caminho ou a coluna antes de consumir o iterador e reproduziram `KeyError`. | Guardar arquivo e índice no momento da validação. | `test_cursor_keeps_the_validated_access_path` |
| B+ podia repassar nulos na faixa, quando o cursor os expunha. | SQL e cursores | Dublês expuseram a entrada nula em primário e secundário. | Filtrar a chave nula antes de entregar ou buscar o registro. | `test_unbounded_range_filters_nullable_keys_even_if_cursor_yields_them` |
| Extremo inclusivo e listas de ponteiros ficavam fora da estimativa de faixa. | Modelo de custo | Faixas equivalentes estimavam 0 e 2 matches. A revisão de I/O também detectou páginas de ponteiros ausentes. | Tratar intervalo pontual com cardinalidade média e estimar os blocos de ponteiros na faixa. | `test_range_cost_counts_matches_at_an_included_extreme`, `test_select_costs_use_documented_block_models` |
| Estimativa hash contava mais páginas que o máximo da cadeia. | Modelo de custo | Um bucket e dois overflows produziram estimativa de cinco leituras. | Limitar a estimativa a `1 + overflow_blocks`. | `test_hash_eq_cost_respects_the_largest_possible_chain` |
| BNL arredondava duas vezes e a estimativa ignorava o teto em registros. | I/O e memória | 501 registros em 62 páginas abriam lote extra. Outro teste exigia quatro passadas em vez de três previstas. | Calcular o teto em inteiros e incluir o limite em registros no custo. | `test_p4_historical_bnl_extra_pass`, `test_block_cost_accounts_for_rounded_record_limit` |
| Sort falhava na validação e deixava cursor já aberto. | Liberação de recursos | Testes consumiram uma linha, então passaram chave ou orçamento inválidos. | Validar dentro do contexto de fechamento do cursor. | `test_external_sort_validation_closes_started_input` |
| Fetch em B+ cobrado pela altura; o RID do P3 é físico (29/11). | Modelo de custo | Revisão da P5 e medição com a B+ real: 833 leituras para 1.500 ponteiros | D-P4-04: um bloco por fetch | `test_fetch_cost_uses_storage_layout` |
| Igualdade pela B+ secundária sem a página auxiliar de RIDs (29/11). | Modelo de custo | Medição com a B+ real: 3 estimados, 4 medidos | D-P4-05 | `test_eq_parts_secondary_btree_aux_pages_and_areas` e o teste físico |
| `sort_ptrs` desligado sobre B+ por supor ponteiro lógico (29/11). | Contrato entre camadas | Medição: 833 com e sem ordenação | D-P4-06 | `test_btree_rids_are_sorted_like_heap` |
| INL e fetch secundário sem reuso no buffer; primeira correção quebrava o teto (29/11). | Modelo de custo | Matriz da bancada (2.007 × 12) e teste do P2 (50 × 46,9) | D-P4-07 e D-P4-08, teto por área | `test_inl_cost_is_an_upper_bound` e testes unitários de `_inl_inner_reads` |
| Custo médio usado como teto no INL com interno NOT UNIQUE (29/11, já existia). | Modelo de custo | Revisor independente: 410 × 461 (B+) e 2.602 × 2.854 (hash) | Folha a mais e cadeia máxima no teto | `test_inl_cost_is_an_upper_bound` |
| O teto ainda usava médias de chaves e dados de catálogo defasáveis (30/11). | Modelo de custo | B+ primária com chave concentrada: 129 × 253. Estatísticas mantidas após deleções e inserções esconderam o grupo maior. | D-P4-08 usa contagens físicas, limites por área e unicidade efetiva. | `test_inl_cost_bounds_a_skewed_key` e `test_inl_cost_bounds_changes_after_analyze` |
| A3 deixava de cobrar o efeito de fronteira. | Modelo de custo | B+ NOT UNIQUE a frio: 3 estimadas e 5 medidas para 24 registros. | Adicionar uma folha ao custo médio e limitar pelo total de folhas. | `test_select_eq_primary_btree_non_unique_cost_includes_group_boundary` |

Mais detalhes, incluindo lacunas encontradas por mutação, em [review.md](review.md).

## Refatorações e por quê

- Fixar a escolha do acesso evita que uma mutação tardia do `JoinSide`
  altere a leitura no meio da operação. Os cursores são fechados em erro e
  no consumo parcial.
- O BNL usa lotes limitados pelos bytes codificados e por um teto de
  registros calculado em inteiros. A estrutura em memória agrupa por chave
  dentro do lote. Cada lote continua a percorrer a relação interna.
- O sort alterna formação de runs com fusões de até `M − 1` entradas
  quando há uma gravação. A fusão final entrega tuplas diretamente e pode
  manter até `M` entradas abertas.

## Evidência: ingênuo × refatorado

Na rodada de 26/11 com P1/P2 disponíveis, as três versões devolveram as
mesmas **600 tuplas** que o SQLite com `M = 3` e 150 páginas físicas por
tabela. O controle ingênuo reteve **600 registros externos** (300.000
bytes codificados e slots). As duas versões em blocos retiveram no máximo
**4 por lote** (2.000 bytes) com `curso` externo. Com `disciplina` no
externo, o revisado manteve até **4 registros** da mesma chave por lote e
preservou o resultado.

No cenário de 501 registros em 62 páginas, com `M = 64`, o primeiro BNL
histórico fez **duas varreduras lógicas** do interno. O revisado fez **uma**.
As quatro tuplas coincidiram com o SQLite em ambos. Essa é uma melhoria
observada sobre o bruto original. A evidência de memória sobre o controle
e as contagens completas estão em [stress.md](stress.md).

## Estimado × medido

| Cenário | Estimativa sem reuso | Verificado localmente | Medição física |
| :--- | :--- | :--- | :--- |
| BNL revisado, 150 blocos por lado, `M = 3` | 22.650 leituras | 150 varreduras e resultado SQLite igual. | 22.650 leituras, zero gravações |
| BNL com 501 registros em 62 páginas | 63 leituras | Histórico fez duas passadas e revisado uma. Contando blocos sem reuso, a execução histórica corresponderia a 64 leituras. | Caso de regressão lógica |
| Sort de 150 blocos, `M = 3` | 1.050 leituras e 900 gravações | 75 runs, seis fusões e 600 registros ordenados como no SQLite. | 1.050 leituras e 900 gravações |
| BNL em cinco frames DATA | 21 leituras sem reuso | As políticas usam a mesma orientação e as mesmas tuplas. | LRU 21, MRU 17 |
| INL com hash secundário | Cinco leituras sem reuso; três com D-P4-08 | A segunda busca repete a mesma chave. | Três leituras, pois índice e heap ainda estão no buffer |
| Igualdade em `dre`, B+ primária e secundária (29/11) | 2 e 4 | 3.000 alunos, B=2048 | 2 e 4 |
| Faixa de 50% em `cr` pela B+ secundária (29/11) | 869,5 (modelo LRU) | heap e B+ como arquivo de dados | 844 e 833; com `sort_ptrs`, 262 e 261 |
| Matriz completa, base pequena com B+ real (29/11) | 149 experimentos | 800 execuções válidas contra o SQLite | nenhum fora de ±15%; nenhum INL acima do estimado |
| INL com B+ primária e chave concentrada (30/11) | 129 antes, 253 depois | 2.999 linhas retornadas e zero pins | 253 leituras com 3 e 512 quadros DATA |
| Matriz P4 em escala 0,002, uma execução por caso (30/11) | 139 casos, 36 INL | 137 válidos contra SQLite e 2 N/A esperados | 36 INL dentro do teto, com desvio de até 15% nessa base |

O número de passadas é observável sem disco real. Uma diferença física
também pode vir do buffer, como reuso de páginas ou temporários descartados
antes da gravação, ou da ocupação dos blocos após ordenar registros variáveis.
As medições de 30/11 representam a revisão do teto. O
[relatório de estresse](stress.md) inclui um caso maior em que a
garantia é conservadora e reporta o resultado sob MRU. A rodada final
em escala é da P6.
Ver [pendências externas](PENDENCIAS_EXTERNAS.md).

## Decisões que mudaríamos hoje

- Testaríamos cedo a estimativa de todas as orientações do BNL como
  comparação com a heurística escolhida. Com `M = 64`, lados de 63 e 120
  blocos podem estimar 303 leituras com o menor externo e 246 com o maior.
  A escolha atual mantém a política simples. As orientações forçadas
  permitem conferir o desvio na bancada.
- Antes de variar `sort_ptrs` na matriz, exercitaríamos os argumentos
  reais da bancada com o estimador para detectar a diferença de contrato.
  O alinhamento foi feito pela P6 na #36.
- Mediríamos cedo o reuso do buffer no INL: a fórmula do livro, `b + n·c`,
  chegou a 2.007 estimados contra 12 medidos com a B+ real. E trataríamos o
  custo de uma busca NOT UNIQUE como média ou teto de forma explícita, porque
  misturar os dois quebrou a promessa de teto do INL.

## Lições sobre usar IA nesta parte

Testes de resultado precisam conferir conteúdo, multiplicidade e ordem dos
campos. Testes de memória precisam limitar a entrada consumida por lote e
verificar que lotes antigos foram liberados. O SQLite confirma a semântica,
e as métricas da pilha real confirmam quantos blocos foram transferidos.
Guardar a primeira versão e reproduzir a falha antes de corrigi-la permite
explicar de onde veio a melhora na apresentação.
