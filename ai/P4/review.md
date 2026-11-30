# Revisão do código gerado — P4

## 18/11/2026 — Adaptador (#54)

### O cursor reavaliava um caminho já validado

- **Arquivo:** `raw/access_v1.py`, `read_ordered`, `lookup`, `_ordered` e
  `_matching` (linhas 47–91). Categoria: corretude.
- **Detecção:** revisão independente de corretude. `JoinSide` é mutável.
  Se o chamador pedia `read_ordered` com `PRIMARY` e depois mudava o caminho
  para `SCAN`, consumir o cursor disparava `KeyError`. A revisão reproduziu
  um efeito equivalente ao mudar a coluna de um `lookup` secundário.
- **Correção:** resolver o arquivo e, quando houver, o índice na criação
  do cursor. Abrir o cursor da camada 3 somente na primeira iteração.
  `test_cursor_keeps_the_validated_access_path` demonstra os dois casos.

### Consultas com múltiplos resultados e buscas redundantes

- **Arquivo:** `tests/test_access.py`, `test_access_paths`. Categoria:
  cobertura de corretude e contagem.
- **Detecção:** revisões de contrato e I/O. Os casos de busca esgotada
  tinham no máximo uma linha. O teste também aceitava `fetch` repetido
  porque só verificava o nome do método. Um operador que perdia detalhes
  ou buscava o mesmo ponteiro duas vezes poderia passar.
- **Correção:** testar busca primária e secundária com duas linhas de mesma
  chave e conferir quais ponteiros foram buscados, na ordem e uma vez cada.

### Integração com a camada 3

- **Arquivo:** `tests/test_access.py`, `test_access_with_real_heap_and_btree`.
  Categoria: cobertura de contagem física.
- **Detecção:** revisão independente de I/O. O teste inicial resfriava o
  cache uma vez e verificava apenas os resultados e o total de pins final.
- **Correção:** usar cache frio por operação e declarar as leituras previstas
  para o heap de um bloco e a B+ de uma folha. Conferir pins após cada
  consumo ou fechamento. Os testes com armazenamento real seguem pendentes.

### Despacho da varredura física com caminho primário

- **Arquivo:** `tests/test_access.py`, `test_scan_always_reads_physical_order`.
- **Detecção:** a revisão dos testes confirmou em memória que substituir
  `scan()` por `range()` só em `PRIMARY` B+ passava com os casos iniciais.
  Isso pode trocar as dicas de cache usadas pela varredura física.
- **Correção:** exercitar `read_all` com caminho primário em hash e B+ e
  exigir exatamente uma chamada a `scan()`.

### Ponteiro opaco no caminho secundário

- **Detecção:** a revisão dos testes confirmou em memória que converter o
  ponteiro para `int` antes do `fetch` passava nos dublês iniciais. Isso
  quebraria o `RID` de heap/hash e a tupla da B+ (arquitetura §5.4).
- **Correção:** usar os dois formatos de ponteiro nos dublês de índice e
  verificar que `fetch` recebe cada ponteiro no formato original.

## 18/11/2026 — Seleções (#59)

- **Faixa em B+ e nulos** (`raw/selection_v1.py`, `_primary_range` e
  `_secondary`). A revisão observou que a varredura exclui nulos e os
  adaptadores de faixa dependiam de o cursor também fazer isso. Um dublê que
  entrega a chave nula reproduz saída incompatível com o filtro SQL. A
  seleção deve aplicar a mesma regra de nulos em todos os caminhos.
- **Extremo inclusivo na estimativa** (`_range_share`). Uma faixa como
  `cr >= max(cr)` era estimada sem resultados porque o intervalo recortado
  tinha largura zero. A consulta pode encontrar o máximo. O caso pontual
  deve usar a média de registros por valor distinto quando o extremo pertence
  ao intervalo.
- **Listas de ponteiros no custo secundário** (`select_range_cost`). A
  revisão de I/O mostrou que o modelo contava folhas e fetches, mas fora
  das folhas o índice também precisa ler listas de ponteiros. O modelo
  deve incluir a proporção estimada de `overflow_blocks` no intervalo.
- **Contrato da bancada.** A revisão confirmou que passar `sort_ptrs` aos
  estimadores da arquitetura resulta em `TypeError`. O ajuste entre partes
  permanece na #36 e em `PENDENCIAS_EXTERNAS.md`.
- **Limite de overflow no hash NOT UNIQUE** (`select_eq_cost`). A média
  de overflow somada ao espaço dos repetidos estimava cinco leituras para
  um único balde com dois blocos de overflow. A estimativa da cadeia fica
  limitada pelo total de blocos que uma cadeia pode ter.
- **Indicador de ordenação sem resultados** (`_report`). A revisão confirmou
  que uma faixa vazia aparecia como `sort_ptrs_applied=True` mesmo sem montar
  lote. O indicador deve começar falso e mudar ao produzir uma linha do lote.
- **Cobertura de despacho e lotes.** A revisão dos testes apontou que trocar
  uma igualdade indexada por varredura ainda devolveria a mesma tupla, e que
  ordenar somente o primeiro lote passaria na comparação por conjunto.
  Os testes passam a exigir as chamadas exatas e a ordem de todos os lotes.
- **Cobertura de `close()` e custo de igualdade secundária.** Remover o
  fechamento explícito passava porque o dublê era destruído no CPython.
  O teste guarda uma referência ao cursor e verifica que foi liberado.
  A estimativa A4 agora é conferida tanto para hash quanto para B+.

## 18/11/2026 — Nested-loop (#60)

- **Passadas subestimadas quando o limite por registros é arredondado**
  (`raw/nested_loop_v1.py`, `_block` e `nl_join_cost`). A revisão encontrou
  um caso com quatro linhas em três blocos, `M = 3` e `bfr = 4/3`. O lote
  aceita no máximo um registro e o operador varre o interno quatro vezes,
  mas a estimativa do livro previa três. O custo deve usar o máximo entre
  a conta por blocos e a conta por registros, com o mesmo limite de lote.
  A ocupação variável por bytes ainda pode fazer o medido divergir.
- **Arredondamento binário do limite médio** (`raw/nested_loop_v1.py`,
  `_block`). Com 501 linhas em 62 páginas, `int(62 × (501/62))` pode dar
  500. A divisão inteira de `k × n_records` por `n_blocks` implementa
  `floor(k × bfr)` sem arredondamento anterior.
- **Dublê de índice ligava um nome indefinido** (`tests/test_nested_loop.py`,
  `make_side`). Os casos `SECONDARY` falharam com `NameError` no primeiro
  teste. O índice do dublê deve usar `table.data`, o arquivo criado para a tabela.
- **Cenário LRU × MRU mascarado pelo pin do externo** (`test_bnl_flooding`).
  Na revisão por traço de frames, o cenário com quatro blocos internos e
  três frames DATA podia produzir as mesmas quinze leituras nas duas
  políticas. O teste agora usa seis blocos internos e cinco frames para
  expor reuso mesmo quando um frame está fixado pelo externo. A contagem
  real segue pendente.
- **Cobertura do BNL por posição, ocupação e duração de lotes.** As
  mutações poderiam passar quando todas as chaves ocupavam o primeiro
  campo, um lote ficava retido após seu uso ou o limite incluía somente
  cargas estritamente menores que a página. Os testes cobrem posições
  distintas, encaixe exato, referência a lotes descartados e externo vazio.

## 18/11/2026 — Ordenação externa (#58)

- **Cursor aberto após falha de validação** (`raw/external_sort_v1.py`,
  `external_sort`). A revisão reproduziu um cursor já consumido até a
  primeira linha que permanecia aberto se `mem` fosse inválido ou a chave
  não existisse. A validação precisa estar dentro do contexto que fecha a
  entrada, antes de reservar WORK.
- **Orçamento da fonte.** Um `TempFile.scan()` já utiliza uma página
  WORK. `mem = eng.M` não deixa espaço para o sort e para essa fonte. A
  arquitetura dá `mem` ao sort, e a P5 usa fontes em DATA e INDEX. O guia
  e os testes explicitam o caso de uma fonte WORK com orçamento separado.
- **Estimado × medido.** O modelo recebe só os blocos da entrada. O mesmo
  conjunto de registros pode ocupar um número diferente de blocos depois
  de ordenado (o empacotamento depende da ordem). O custo em blocos assume
  blocagem comparável entre as passadas e precisa dizer isso expressamente.
- **Cobertura de streaming e ocupação.** A revisão fez três mutações em
  memória que passavam: materializar a fusão intermediária em uma lista,
  desconsiderar o slot e zerar os seeks. Agora o teste verifica leitores
  abertos na primeira gravação de uma fusão, a cobrança de cabeçalho e
  slot e os seeks estimados para seis e cinquenta blocos.
- **Cobertura da posição da coluna.** Fixar a primeira coluna em uma
  mutação passava porque todos os casos usavam a chave nessa posição. Um
  teste em múltiplos runs pede ordenação pelo segundo campo.

## 18/11/2026 — Estresse e integração (#64)

- A primeira mensagem de diagnóstico do BNL usava uma seta Unicode. Com
  stdout redirecionada em CP1252, o teste falhava durante a impressão, depois
  das verificações. Substituímos a seta por texto compatível com o terminal.
- O teste de sort que usa a FK concentrada preservava todas as tuplas, mas
  uma mutação que ordenava sempre por uma coluna constante também passava.
  Incluímos um caso com `codigo` embaralhado na mesma base e comparamos com
  a ordem do SQLite. A fonte de teste também limita quantas linhas podem ser
  puxadas antes de criar o primeiro run, detectando `list(source)` no operador.
- O teste original de BNL mantinha a FK concentrada no interno. O teste
  adicional põe o detalhe no externo para validar múltiplos registros
  da mesma chave no lote e a orientação `r_rec + s_rec` com lados invertidos.
- O primeiro teste físico de sort aceitava números de I/O incompatíveis
  com os 150 blocos de runs iniciais. A asserção agora inclui o limite
  inferior de páginas que saem de WORK e precisam ser relidas. Os imports
  da pilha real são testados antes de pedir o diretório temporário no Windows.
- A revisão demonstrou que observar os lotes não detecta, isoladamente,
  a retenção de todos os lotes antigos em outro contêiner. O relatório
  atribui o pico ao lote observado. O teste unitário com referências
  fracas verifica separadamente a liberação dos lotes antigos.
- A primeira asserção de leitura antecipada só verificava até o primeiro
  temporário. Um mutante materializava as 591 linhas restantes logo depois
  e passava. Comparamos agora, para cada registro da ingestão, o total já
  consumido e o total gravado nos runs iniciais.

## 26/11/2026 — Integração com a `main` 3d0eb70

- **Geometria do estresse usava o layout antigo do estimador da P6.**
  `tests/stress/test_p4_stress.py` esperava três cursos por página. A
  primeira rodada física achou 113 blocos para 450 cursos. A P2 usa
  inteiros de quatro bytes, prefixos compactos e cabeçalho de dez bytes.
  O teste passa a usar o codec e o layout reais para montar 150 blocos
  por lado. Nenhum estimador compartilhado precisou ser alterado.
- **Asserções de I/O permitiam perder uma passada de fusão.** A revisão
  simulou contadores com 150 transferências a menos e o estresse ainda
  aceitava. Nos cenários densos e fixos de 50 e 150 páginas, a rodada física
  observou exatamente o limite previsto. Os testes agora exigem as
  contagens calculadas para LRU, sem prefetch nem toss-immediate.

## 27/11/2026 — Revisão do PR #108 pelo P6 (revisores independentes)

- **Lote do BNL dependia de estatísticas (médio).** `nested_loop.py`,
  `_record_limit`: o teto de registros por lote vinha de `TableStats`. Numa
  tabela carregada por `Table.insert` sem `analyze`, `n_records = 0`, o teto
  virava 1 e o BNL fazia uma passada por registro externo. Exemplo: 300
  registros externos, WORK = 5, deram 300 passadas e 8.116 leituras, contra
  6 passadas e 178 leituras depois do `analyze`. A conta por bytes (D-P4-02)
  já garante as M − 2 páginas. **Correção:** sem estatísticas (n_records ou
  n_blocks zero), o lote fica só com o limite por bytes. Com estatísticas
  desatualizadas mas não vazias, o teto ainda pode errar: marcado como
  `LIMITAÇÃO` no código.
  Teste: `test_block_nl_join_batch_does_not_depend_on_empty_stats`.
- **Custo da igualdade em hash primário NOT UNIQUE contava a cadeia duas vezes
  (médio).** `selection.py`, `select_eq_cost`: somava à cadeia média
  (`1 + overflow/N`, que já inclui os blocos de overflow onde ficam as
  repetições) mais `⌈matches/bfr⌉ − 1`. O teto usava `1 + overflow` do arquivo
  todo em vez da maior cadeia (`max_chain`). Exemplo: 4 buckets e 600
  registros dão 9,5 estimado e 8,5 medido. No INL com interno hash, 1.199,75
  estimado e 799 medido. **Correção:** `min(max(cadeia média, folhas do
  resultado), 1 + max_chain)`, porque a busca lê a cadeia inteira do bucket
  (`max_chain` da P2 conta só os blocos de overflow da maior cadeia).
  Teste: `test_primary_hash_not_unique_eq_cost_counts_the_chain_once`.
  Resíduo: no INL com interno hash (16 buckets, 2.000 registros), a estimativa
  passou de 1.199,75 para 699,75 contra 799 medidos. A cadeia média pesa todos
  os buckets igualmente, mas as chaves caem mais nas cadeias longas. Para
  acertar, seria preciso a cadeia média ponderada por registros, que a P2 não
  guarda. Fica como diferença a explicar no estimado × medido.
- **Também apontados, sem correção neste PR (baixos):**
  - o custo do INL conta buscas para chaves externas NULL, que a execução
    pula (superestima em FK anulável);
  - `info["sort_ptrs_applied"]` fica False numa faixa vazia;
  - `_fetch` com `sort_ptrs` reserva WORK inteira;
  - não há teste N2 do ganho de `sort_ptrs` com o buffer real (o guia previa
    `test_sort_ptrs`);
  - a bancada passava `sort_ptrs` ao estimador: era defeito da P6, corrigido
    na `bench/run.py` (branch `p6/36-sort-ptrs-custo`).

## 29/11/2026 — Integração com a B+ real do P3 (#54, #59)

Sessão conduzida por Enzo (P5) a pedido de Raphael (P4), com Claude Code
(Claude Opus 5.5). Medição a frio na pilha real, B=2048, 3.000 alunos com `cr`
em 101 valores (`uniform(0, 10)` com uma casa), área DATA de 128 quadros.

| Seleção | Estimado | Medido |
| :--- | ---: | ---: |
| `dre` igualdade, B+ primária | 2 | 2 |
| `dre` igualdade, heap + B+ secundária | 3 | 4 |
| `cr` faixa 50%, heap + B+ secundária | 1.509,5 | 844 |
| `cr` faixa 50%, heap + B+ secundária, `sort_ptrs` | 1.509,5 | 262 |
| `cr` faixa 50%, B+ em `dre` + B+ secundária em `cr` | 3.009,5 | 833 |
| o mesmo com `sort_ptrs` | 3.009,5 | 833 |

- **`fetch_cost` cobrava a altura da B+ (alto).** `access.py`, `fetch_cost`:
  `table.data.height` para BTREE. O `BTreeFile.fetch` do P3 usa RID físico
  (D-P3-04) e lê só a folha, sem descida. Detectado na revisão da P5 (R-P5-19)
  e confirmado aqui: 1.500 ponteiros custaram 833 leituras, não 3.000.
  **Correção:** D-P4-04, um bloco por fetch em toda organização.
- **Igualdade em B+ secundária esquecia a página auxiliar (médio).**
  `selection.py`, `select_eq_cost`: `levels + overflow/distinct` dá 2,005,
  mas o índice do P3 guarda os RIDs de cada chave em páginas auxiliares
  (D-P3-08). Toda busca com resultado lê ao menos uma. **Correção:** D-P4-05.
- **`sort_ptrs` ignorado sobre B+ (médio).** `_can_sort_ptrs` excluía BTREE
  porque a P4 supunha ponteiro lógico `(chave, sequência)`. O P3 adotou RID
  físico `(bloco, slot)`, igual ao heap. Sobre B+ o `sort_ptrs` não tinha
  efeito: 833 nos dois casos. **Correção:** D-P4-06.
- **Fetch secundário sem reuso no buffer (médio).** O estimador cobra um
  bloco por ponteiro. Com o heap de cerca de 250 páginas e 128 quadros, boa
  parte das páginas é reencontrada no buffer: 844 medidos contra 1.509,5.
  **Correção:** D-P4-07, o mesmo modelo LRU de referências independentes da
  D-P5-17, quando o estimador recebe `eng`.
- **Faixa de 1% acima do estimado (explicação, sem correção).** 56 registros
  contra 30 estimados: `cr` tem valores discretos e a faixa inclui os empates
  nas pontas. A fórmula supõe valores contínuos e uniformes (D-P6-03).
- **Custo do INL sem reuso entre buscas (alto, achado na matriz).**
  `nested_loop.py`, `nl_join_cost`: `b_ext + n_ext × c` supõe que cada busca
  lê `c` blocos do disco. Na matriz da base pequena com a B+ real (805
  execuções da P4, todas válidas contra o SQLite), 16 experimentos INL
  ficaram muito acima do medido, por exemplo `join.large_large.b_r_btree`:
  2.007 estimados contra 12 medidos. O interno inteiro cabe no buffer depois
  das primeiras buscas. Na escala real o erro é menor, mas a raiz e os nós
  internos continuam sendo relidos de graça a cada busca, então a fórmula
  superestima cerca de `altura` vezes. **Correção:** D-P4-08.
- **Primeira versão de D-P4-08 quebrava o teto do INL (médio, achado pela
  suíte).** O modelo LRU por conjunto de páginas ficou abaixo do medido em
  `test_e2e_p4_nested_loop_over_heap_hash_and_hash_index` (P2), com áreas
  DATA e INDEX de 3 quadros: 50 medidos contra 46,9 estimados, 499 contra
  496,3 e 58 contra 53. Com tão poucos quadros, o cursor do externo expulsa
  páginas do interno, e o modelo não vê essa disputa. O teste do P2 se apoia
  na propriedade do custo original da P4 (medido ≤ estimado no INL).
  **Correção:** D-P4-08 passa a ser um teto por área do buffer, que mantém a
  propriedade. O teste do P2 não foi alterado.
- **Revisor independente de corretude e I/O (29/11), sobre D-P4-04 a 08.**
  Achados confirmados pelos scripts do revisor e pelo código:
  1. *Alto.* O ramo "não cabe" do INL não era teto com interno NOT UNIQUE em
     B+ primária: 410 estimados contra 461 a 473 medidos (DATA de 3 a 8
     quadros). A3 usa `⌈média/bfr⌉` folhas por busca, mas a busca do P3 lê
     uma folha a mais quando o grupo cruza folhas e para confirmar o fim do
     grupo. O defeito já existia no custo original (`n × c` com `c` médio);
     a promessa de teto de D-P4-08 o tornou visível.
  2. *Alto.* O mesmo ramo com hash primário NOT UNIQUE e buckets desiguais:
     2.602 contra 2.854. A cadeia média subestima porque os buckets com mais
     chaves externas são os de cadeia mais longa.
  3. *Médio.* `_eq_parts` com B+ primária vazia dava `levels − 1 = −1` e um
     estimado negativo (−495 contra 5 medidos).
  4. *Médio.* `est.seeks` do INL continuava `n × seeks` sem reuso: 1.001
     seeks estimados para 4 leituras (3 seeks medidos).
  5. *Baixo.* `_fetch_reads` usava `eng.bp` sem checar, e `select_eq_cost`
     quebrava com `eng` sem buffer antes do fallback documentado.
  6. *Baixo, sem correção.* Igualdade pela B+ secundária com grupos que cruzam
     duas auxiliares: 1.520 estimados contra 1.527 em 10 buscas. Limitação.
  7. *Informativo, sem correção.* `sort_ptrs` com WORK=1 e área DATA menor que
     o arquivo: 700 leituras com ordenação contra 521 sem. Cada lote varre as
     páginas em ordem e o LRU perde tudo entre lotes. Com WORK ≥ 2, melhora
     (430 e 188). Registrado em D-P4-06.
  **Correção:** para o INL, folhas de B+ NOT UNIQUE com `⌈média/bfr⌉ + 1` e
  hash primário com a cadeia máxima (`1 + max_chain`); `max(0, …)` nos níveis;
  seeks do INL limitados às leituras estimadas; `getattr(eng, "bp", None)`.
- **Revisor independente de testes (29/11).** Mutações que sobreviviam nos
  testes da P4: tirar as páginas do externo da conta da área DATA (só um teste
  do P2 pegava); `<=` virar `<` na comparação com a capacidade;
  `min(acessos, páginas)` virar `páginas`; `_data_pages` da B+ usar
  `blocks − meta`; rótulo de área trocado; `upper` sem o −1; hash sem descontar
  a meta; índice hash com cadeia média; página auxiliar com piso. Causa: o
  único INL exato tinha conjuntos de uma página e área DATA folgada, e o teste
  de teto não tinha banda inferior. Também apontou que os números do teste
  físico dependiam do `BufferConfig()` padrão sem afirmá-lo, e que o critério
  da #59 (±1 bloco em A5; "≈ n" sem `sort_ptrs`) foi revisto por D-P4-07/08.
  **Correção:** testes unitários com estatísticas fixas para `_eq_parts`,
  `_fetch_reads` e `_inl_inner_reads` (fronteira da capacidade, externo na
  área DATA, `min`, áreas, `leaf_blocks` × `blocks − meta`, cadeia máxima,
  auxiliar com `aux = 5, distinct = 3` e `aux = 0`); `areas[DATA] = 128` e
  `M = 64` afirmados no teste físico; valores exatos no teste sem buffer. A
  revisão dos critérios da #59 vai na descrição do PR.

## Revisão da P4 em 30/11/2026

- **Teto do INL abaixo da leitura real com chave concentrada.** Em
  `cbd/exec/selection.py`, `_eq_parts` usava `n/V` para dimensionar as folhas
  e os fetches. Em B+ primária física, com 2.999 de 3.000 registros na chave
  consultada, a estimativa de 129 blocos ficou abaixo dos 253 medidos, tanto
  com 3 quanto com 512 quadros DATA. A junção retornou as linhas esperadas e
  liberou os pins. **Correção prevista:** limites conservadores por grupo e
  pelo total da junção, com regressão também nos índices secundários.
- **Tolerância de A6 dependia da política.** Em
  `tests/integration/test_p4_physical.py`, o cenário de 50% usava LRU. A mesma
  faixa com MRU, escolhida pela P6 para seleções por índice, mediu 760 e
  767 leituras contra 869,5 estimadas. **Correção prevista:** registrar o
  modelo como aproximação e verificar as duas políticas. Na A5, preservar
  ±1 bloco em uma faixa de cardinalidade conhecida e manter o teste com
  empates na faixa de 50%.
- **Estatísticas desatualizadas depois de mutações.** Os revisores do
  fechamento reproduziram o problema usando `Table.delete` e
  `Table.insert` sem `analyze`: 120 linhas em 10 páginas continuaram com
  a mesma contagem, mas as 120 chaves distintas viraram uma. O limite
  baseado no catálogo estimou 3 leituras e o INL mediu 12. A correção usa
  as contagens físicas atuais e só limita a repetição por chave quando
  existe uma restrição UNIQUE aplicada pela organização ou por um índice.
- **Igualdade na B+ primária NOT UNIQUE (A3) subestimava a fronteira do
  grupo.** O revisor mediu 4 a 5 leituras em chaves com 24 linhas em duas
  folhas, contra 3 estimadas. A sentinela da busca pode começar na folha
  anterior e a parada pode visitar a seguinte. O modelo médio passa a
  contar uma folha de fronteira adicional, limitada ao total de folhas,
  e a regressão física confere ±1 bloco.
- **Total de nós internos da B+ depende de uma chave opcional.** O
  revisor reproduziu 124 estimadas e 466 medidas ao expor apenas as
  chaves do contrato. A altura limita a descida, enquanto o total de
  páginas internas é `blocks - meta_blocks - leaf_blocks`.
- **Nome de chave no heap não garante unicidade.** Uma especificação de
  heap com chave e flag UNIQUE aceita duplicatas, pois a organização
  não aplica a restrição. A revisão mediu 1.002 leituras contra 212
  estimadas. A prova de unicidade passa a exigir hash/B+ primária ou
  um índice secundário UNIQUE.

Os revisores também confirmaram a consequência de usar um teto baseado
em restrições reais. Em um heap externo de 1.000 linhas e sem índice
UNIQUE, a estimativa para B+ primária interna foi 250.007 contra 257
leituras medidas. A medição avalia a carga daquela execução. O teto
considera as repetições permitidas pelo caminho físico. Esse trade-off
está em D-P4-08 e no registro de estresse.
