# Post-mortem de IA — Grupo 3 (COS480)

Análise crítica do uso de IA na construção do SGBD didático, exigida pelo enunciado §7.2.3.d. Consolidado
pela P1 (guia P1 §7) em 30/11/2026 a partir dos post-mortems de cada parte:

| Parte | Integrante | Camada | Post-mortem | Code review | Estresse |
| :--- | :--- | :--- | :--- | :--- | :--- |
| P1 | Vivian Maria da Silva e Souza | 4: arquivos e buffer pool | [post_mortem](ai/P1/post_mortem.md) | [review](ai/P1/review.md) | [stress](ai/P1/stress.md) |
| P2 | Guilherme En Shih Hu | 3: registros, heap, hash, catálogo | [post_mortem](ai/P2/post_mortem.md) | [review](ai/P2/review.md) | [stress](ai/P2/stress.md) |
| P3 | Gabriel Schmitz Corrêa Rizawinsk | 3: árvore B+ | [post_mortem](ai/P3/post_mortem.md) | [review](ai/P3/review.md) | [stress](ai/P3/stress.md) |
| P4 | Raphael Henrique da Silva Pereira | 2: seleção, ordenação, nested-loop | [post_mortem](ai/P4/post_mortem.md) | [review](ai/P4/review.md) | [stress](ai/P4/stress.md) |
| P5 | Enzo de Carvalho Sampaio | 2: hash join e sort-merge | [post_mortem](ai/P5/post_mortem.md) | [review](ai/P5/review.md) | [stress](ai/P5/stress.md) |
| P6 | Bernardo Brandão Pozzato C. Costa | 1: bancada e relatório | [post_mortem](ai/P6/post_mortem.md) | [review](ai/P6/review.md) | [stress](ai/P6/stress.md) |

Os logs completos de prompts estão em `ai/Px/prompts.md`, e o código bruto, nunca editado, em `ai/Px/raw/`.
O consolidado dos testes de estresse está em [`ai/STRESS.md`](ai/STRESS.md).

**Ferramentas.** Todo o código foi gerado com assistentes de IA (principalmente Claude Code), seguindo o
[`AGENTS.md`](AGENTS.md):

- cada decisão de projeto foi debatida com o integrante antes do código e registrada em `docs/decisoes/Px.md`;
- a primeira versão de cada componente foi guardada em `raw/`;
- cada defeito foi registrado no `review.md` **antes** da correção.

**Como citar um defeito.** Cada defeito citado aqui aponta para a entrada correspondente no `review.md` da
parte e para o teste que impede a volta. Como cada parte organizou o `review.md` de um jeito, a referência
muda de forma:

| Parte | Como a entrada do `review.md` é identificada |
| :--- | :--- |
| P1 | número da seção (§N) |
| P2 | linha da tabela, pela coluna "Arquivo:linha" |
| P3, P4, P6 | título datado da seção |
| P5 | código `R-P5-NN` |

---

## 1. Code review crítico: prompts-chave e código bruto

Para cada parte: os prompts mais instrutivos, no máximo 3, e um fragmento do código bruto **como a IA o
devolveu**, com o defeito que ele continha. Os textos completos dos prompts estão nos `prompts.md`.

### P1 — Arquivos e buffer pool

**Prompts-chave:**

1. Implementar a camada 4 (09/11). O bruto é o commit `ce1221b`, guardado em
   [`buffer_pool_v1_ce1221b.py`](ai/P1/raw/buffer_pool_v1_ce1221b.py).
2. Fechamento com quatro revisores independentes (22/11). Achou o prefetch que expulsava as próprias páginas
   e as pré-lidas órfãs.
3. "Vamos seguir o livro" (23/11). Redesenho do prefetch com cursor dono do pin (SKS §13.5.1.2), em
   [`buffer_pool_seq_scan_v1.py`](ai/P1/raw/buffer_pool_seq_scan_v1.py).

**Fragmento bruto** (`buffer_pool_v1_ce1221b.py:190`). As páginas pré-lidas entram com `pin_count=0`. O
próximo `_victim_or_none` do mesmo laço pode escolher exatamente a página que acabou de ser lida:

```python
def _prefetch(self, area, fid, start, k):
    for b in range(start, start + k):
        ...
        f = self._victim_or_none(area)      # pode devolver a página pré-lida na volta anterior
        raw = self.fm.read(fid, b)
        f.data[:] = raw
        self._install(f, area, fid, b, area.ptype, pin_count=0, dirty=False)
```

Num scan de 20 blocos com `k = 4` e 3 frames, o resultado foram **85 leituras em vez de 20**. Os testes de
conteúdo passavam, porque os dados lidos estavam certos. Só a contagem calculada à mão revelou o defeito
(review §1).

### P2 — Registros, heap, hash e catálogo

**Prompts-chave:**

1. Heap completo em loop autônomo, "revisar e corrigir até não achar mais nada" (24/11). Bruto em
   [`heap_v1.py`](ai/P2/raw/heap_v1.py). Foi o componente com mais defeitos achados depois, pelos revisores
   independentes.
2. Hash estático primário, depois do debate das decisões D-P2-14 a D-P2-17 (25–26/11). Bruto em
   [`hash_file_v1.py`](ai/P2/raw/hash_file_v1.py).
3. Hash ingênuo, pedido a um subagente sem acesso aos guias (26/11). Bruto em
   [`hash_file_naive_v1.py`](ai/P2/raw/hash_file_naive_v1.py).

**Fragmento bruto** (`hash_file_naive_v1.py:58`). Abrir o arquivo recontava os registros com um scan
inteiro:

```python
@classmethod
def open(cls, bp, name, schema, spec):
    h = cls(bp, bp.fm.open(name), schema, spec)
    # ponytail: n_records recontado com um scan (b blocos lidos); guardar no cabeçalho se pesar.
    h._n = sum(1 for _ in h.scan())
    return h
```

Abrir um arquivo de 3 000 registros com cache frio custava **127 leituras**. A versão refatorada lê **1**, só
o bloco de metadados (D-P2-17). A IA acertou a cadeia de overflow (o item de §7.1 que se esperava errado) e
errou o custo e o contrato: faltavam 4 chaves de `stats()`.

### P3 — Árvore B+

**Prompts-chave:**

1. Implementar gradualmente as decisões aprovadas, deixando as lacunas explícitas. Bruto em
   [`btree_core_v1.py`](ai/P3/raw/btree_core_v1.py) e [`btree_node_v1.py`](ai/P3/raw/btree_node_v1.py).
2. Persistência e construção (D09–D12) sobre P1 e P2 reais. Bruto em
   [`btree_core_v2.py`](ai/P3/raw/btree_core_v2.py) e [`btree_file_v2.py`](ai/P3/raw/btree_file_v2.py).
3. Estatísticas e leituras com testes reais. Bruto em [`btree_core_v4.py`](ai/P3/raw/btree_core_v4.py).

**Fragmento bruto** (`btree_core_v2.py:104`). Quando o arquivo já está aberto, o `fm.open` devolve o mesmo
descriptor de um objeto válido. Se a abertura for rejeitada, o `except` o fecha:

```python
def open(self):
    self.fid = self.bp.fm.open(self.name)       # pode ser o fid de outra árvore já aberta
    try:
        ...                                      # valida perfil e contagens
    except Exception:
        self.bp.close_file(self.fid)             # fecha também o arquivo da árvore válida
        self.fid = None
        raise
```

Basta uma abertura incompatível, como abrir como NOT UNIQUE uma árvore UNIQUE já aberta, para a árvore
válida parar de funcionar. No estresse de 100 ciclos, a versão bruta completa **0 ciclos** e a corrigida,
**100** (review "28/11 — Implementação D09–D12: abertura rejeitada fecha objeto válido").

### P4 — Seleção, ordenação externa e nested-loop

**Prompts-chave:**

1. Adaptador de caminhos de acesso (#54). Bruto em [`access_v1.py`](ai/P4/raw/access_v1.py).
2. Seleções e nested-loop, com o externo automático e o limite de lote (#59/#60). Bruto em
   [`selection_v1.py`](ai/P4/raw/selection_v1.py) e [`nested_loop_v1.py`](ai/P4/raw/nested_loop_v1.py).
3. Ordenação externa com bytes codificados e fusão de até M entradas (#58). Bruto em
   [`external_sort_v1.py`](ai/P4/raw/external_sort_v1.py).

**Fragmento bruto** (`nested_loop_v1.py:94` e `:156`). O operador limita o lote por registros, e a
estimativa ignora esse limite:

```python
record_limit = max(1, int(pages * plan.left_stats.bfr))    # int(62 × 501/62) pode dar 500
...
passes = ceil(outer_blocks / (eng.M - 2))                   # custo só por blocos
```

Com 501 registros em 62 páginas e `M = 64`, o operador fez **2 passadas** sobre o interno, e a estimativa
previa 1. Os dois erros vêm do mesmo ponto: o arredondamento do `bfr` médio, e não o teto em inteiros, e a
fórmula usando um limite diferente do operador (review "18/11 — Nested-loop (#60)").

### P5 — Hash join e sort-merge

**Prompts-chave:**

1. Implementar as issues atribuídas, começando pelo GRACE. Bruto em
   [`hash_join_grace_v1.py`](ai/P5/raw/hash_join_grace_v1.py) e
   [`hash_join_cost_v1.py`](ai/P5/raw/hash_join_cost_v1.py).
2. Seguir o aceite da #65 e usar GRACE com HASH incompatíveis. Bruto em
   [`hash_join_primary_v1.py`](ai/P5/raw/hash_join_primary_v1.py).
3. Completar a P5 com decisões delegadas. Bruto em [`sort_merge_v1.py`](ai/P5/raw/sort_merge_v1.py) e a
   versão ingênua em [`hash_join_ingenuo.py`](ai/P5/raw/hash_join_ingenuo.py).

**Fragmento ingênuo** (`hash_join_ingenuo.py:4`). Este é o hash join "de primeira", que materializa o lado
construtor inteiro num `dict` Python, fora da área WORK:

```python
groups = {}
with closing(read_all(r)) as records:
    for row in records:
        if row[ri] is not None:
            groups.setdefault(row[ri], []).append(row)    # cresce sem limite de M páginas
```

Com skew total e `M = 3`, ele retém **400 registros** do construtor, quando o orçamento é 1 por lote. É o
item de §7.1 "junções que usam estruturas da linguagem maiores que a área de buffer reservada". Na primeira
versão do GRACE havia um caso mais sutil do mesmo erro: uma referência do laço retinha um registro do lote
anterior (R-P5-01).

### P6 — Bancada e relatório

**Prompts-chave:**

1. "Pode ir resolvendo as issues de forma a implementar minha parte" (08/11). Bruto em
   [`run_v1.py`](ai/P6/raw/run_v1.py) e nas três `matrix_*_v1.py`.
2. Estimado × medido, figuras e relatório (09–19/11). Bruto em
   [`compare_cost_v1.py`](ai/P6/raw/compare_cost_v1.py) e [`report_v1.py`](ai/P6/raw/report_v1.py).
3. "Fecha o que falta" (29/11), com decisões delegadas. Bruto em [`policy_v1.py`](ai/P6/raw/policy_v1.py)
   e [`maintenance_v1.py`](ai/P6/raw/maintenance_v1.py).

**Fragmento bruto** (`run_v1.py:199`). O orquestrador mede cada experimento **uma vez**, e qualquer exceção
de operador sobe até aqui:

```python
def run(experiments, engines, log, functions=None):
    for exp in experiments:
        log.write(measure(engines.get(exp), exp, 1, functions))   # 1 repetição; exceção derruba tudo
```

Com 300 experimentos e falhas sorteadas, a versão bruta aborta entre o 3º e o 9º experimento e não detecta
nenhum resultado errado: não há validação contra o SQLite nem comparação entre repetições (review
"Exceção de operador derrubava a rodada inteira — corrigido (08/11, #11)").

---

## 2. Defeitos encontrados e justificativa de refatoração

### 2.1 Defeitos por item do checklist do enunciado (§7.1)

| Item de §7.1 | O que aconteceu no nosso código |
| :--- | :--- |
| Leitura de blocos fora do buffer pool | **Nenhum caso no código entregue.** O `grep` do `AGENTS.md` §2 (`fm.read/write` fora de `cbd/storage/`) foi rodado em toda revisão e no fechamento da #70, sempre limpo. |
| Pin sem unpin, página alterada sem dirty | Sim, em 4 partes: `unpin` que sobrescrevia `dirty` (P1 §7); cursor usado depois do `with` vazando pins (P1 §25); `delete` com RID mal tipado deixando a página fixada (P2); sort que deixava o cursor aberto numa falha de validação (P4). |
| Busca binária sobre registros em vez de blocos | Nenhum achado registrado. |
| B+ sem ocupação mínima, sem folhas encadeadas ou sem split até a raiz | A B+ é só de carga em massa (D-P3-01, decisão do grupo): não há split nem merge para errar. A ocupação mínima da cauda e o encadeamento são verificados por auditoria (PM05 do P3). |
| Hash que ignora a cadeia de overflow | O código da IA acertou a cadeia (P2 ingênuo). O erro apareceu no **custo**: a estimativa da igualdade contava mais páginas que a cadeia máxima permite (P4). Depois, 7 linhas do INL com interno em hash ficaram sem motivo no estimado × medido, porque o teto cobra a cadeia mais longa e o medido segue a média. Isso foi explicado no #137. |
| Junções com estruturas Python maiores que a área reservada | Sim: o hash join ingênuo (P5, 400 registros); o BNL sem teto (P4, 450 registros); uma referência do laço retendo o lote anterior (R-P5-01); o `TempHeap` com uma lista que cresce com os blocos (P2). |
| Campos variáveis fora da faixa do bloco | Sim, no codec e na slotted page (P2): item de LIST que atravessava o fim do campo sem ser detectado; `insert_at` com uma view da própria página, que a compactação corrompia. |

### 2.2 Defeitos mais instrutivos, por parte

A lista completa está em cada `review.md`: são 30 seções no P1, 127 achados no P2, 12 problemas
classificados no P3 (PM01–PM12), as seções datadas do P4, `R-P5-01` a `R-P5-19` no P5 e as seções datadas do
P6. Abaixo, os que mais pesariam no resultado se tivessem passado.

| Parte | Defeito | Categoria | Como foi achado | Entrada no `review.md` | Teste que impede a volta |
| :--- | :--- | :--- | :--- | :--- | :--- |
| P1 | Prefetch expulsava o que acabara de ler: 85 leituras num scan de 20 blocos | contagem de I/O | revisão do PR #2, medindo `io.reads` | §1 | `test_prefetch_nao_expulsa_o_que_acabou_de_ler`, `test_naive_vs_refactored_stress` |
| P1 | `unpin` sobrescrevia `dirty`: 100% das escritas de `mark_dirty()` perdidas | perda de dados | checklist do guia §5 e estresse de 1 milhão de operações | §7 | `test_dirty_eviction`, `test_naive_vs_refactored_stress` |
| P1 | `misses += 1` antes de escolher a vítima: `misses > io.reads` em `BufferFullError` | contagem | revisão do PR #2 | §2 | `test_buffer_full_nao_incrementa_misses` |
| P1 | Vítimas sujas gravadas entre as leituras do lote: 8 seeks em vez de 2 | contagem seq × rand | revisor de contratos, 22/11 | §18 | `test_prefetch_com_vitimas_sujas_le_lote_sequencial` |
| P1 | Proteção das pré-lidas por heurística sem dono, fora da semântica de pin do livro | projeto | pergunta do professor, 23/11 | §21 | `test_prefetch_dois_donos_so_sai_quando_os_dois_soltam` |
| P1 | Cursor usado depois do `with` vazava 4 pins | pin sem unpin | revisores de corretude e de testes, 23/11 | §25 | `test_cursor_fechado_levanta_erro` |
| P2 | `insert` lia `page.bno` depois do `unpin`: com MRU, o RID apontava para outro bloco | RID errado | 2ª revisão independente do heap | `cbd/files/heap.py:212-220` (`insert`, bloco novo) | `test_insert_returns_the_right_rid_when_the_frame_is_recycled` |
| P2 | `insert_at` com uma view da própria página: o `compact` movia os bytes antes da cópia | dado corrompido em silêncio | 2 revisores da #40 | `cbd/records/slotted_page.py:156-188` | `test_insert_at_with_a_view_of_the_same_page_that_compacts` |
| P2 | `reorganize` apagava o original antes de a cópia estar segura | perda de dados | `/code-review high` do PR #102 | `cbd/files/hash_file.py:381` (`reorganize`) | `test_failed_reorganize_keeps_the_temp_copy` |
| P2 | `bucket_of` escolhia o ramo pelo tipo do valor: `search(5.0)` em coluna INT ia a outro bucket | bucket errado | autorrevisão da #48 | `cbd/files/hash_file.py` (`bucket_of`) | `test_bucket_follows_the_column_type` |
| P2 | `TempHeap` guardava um int por bloco, fora das M páginas | memória fora de WORK | issue #105, revisão do P6 | `cbd/files/heap.py:415` (`TempHeap._bnos`) | `test_temp_keeps_no_list_that_grows_with_the_blocks` |
| P2 | O estresse refazia o oráculo a partir do próprio arquivo depois do `reorganize` | teste tautológico | 3 revisores da #55, com mutante | `tests/stress/test_p2_stress.py` (#55) | `test_p2_stress_100k_ops_match_dict` |
| P3 | Abertura rejeitada fechava o descriptor de outra árvore válida | ciclo de vida | 2 revisores, reproduzido | "28/11 — Implementação D09–D12: abertura rejeitada fecha objeto válido" | `test_rejected_open_preserves_existing_valid_tree`, `test_raw_v2_vs_current_rejected_open_stress` |
| P3 | Nós internos cheios nunca consultados nos testes; bytes independentes só para chave de 4 B | cobertura | revisão da 1ª implementação, com mutação | "28/11 — Primeira implementação parcial: revisão dos testes" | `test_full_internal_page_and_overflow_does_not_modify` |
| P3 | Busca NOT UNIQUE: o teste esperava 5 leituras e eram 6 (a folha predecessora) | expectativa do teste | medição fria | "28/11 — Teste de custo D14: fronteiras do grupo primário" | `test_primary_deep_cold_costs` |
| P4 | O adaptador reavaliava um `JoinSide` mutável depois de validar | corretude | testes que mutavam o lado antes de consumir | "O cursor reavaliava um caminho já validado" (18/11) | `test_cursor_keeps_the_validated_access_path` |
| P4 | BNL com teto arredondado e custo sem o limite em registros (fragmento da §1) | I/O e memória | revisão do #60 e estresse | "Passadas subestimadas…" e "Arredondamento binário…" (18/11, #60) | `test_p4_historical_bnl_extra_pass`, `test_block_cost_accounts_for_rounded_record_limit` |
| P4 | Sort deixava o cursor de entrada aberto numa falha de validação | liberação de recurso | testes de consumo parcial | "Cursor aberto após falha de validação" (18/11, #58) | `test_external_sort_validation_closes_started_input` |
| P4 | `sort_ptrs` desligado sobre a B+ por supor ponteiro lógico: 833 leituras com e sem ordenar | contrato entre camadas | medição com a B+ real | "`sort_ptrs` ignorado sobre B+" (29/11) | `test_btree_rids_are_sorted_like_heap` |
| P4 | Estimativa do INL sem reuso no buffer (2 007 estimados × 12 medidos) e, depois, um teto abaixo do medido com chave concentrada (129 × 253) | modelo de custo | matriz da base pequena; revisor independente | "Custo do INL sem reuso…" (29/11); "Teto do INL abaixo da leitura real…" (30/11) | `test_inl_cost_is_an_upper_bound`, `test_inl_cost_bounds_a_skewed_key` |
| P5 | Referência do laço retinha um registro do lote anterior: [2, 3, 3] objetos vivos com limite 2 | memória | teste N1 com contagem de objetos | R-P5-01 | `test_block_join_releases_previous_chunk_records` |
| P5 | `bfr` fracionário (0 < bfr < 1) dava limite de 0 registros | corretude | revisão e M = 3 | R-P5-04, R-P5-07 | `test_sparse_fractional_bfr` |
| P5 | Join vazio: custo positivo sem leitura, e bloco alocado vazio rejeitado | corretude e modelo | revisor comparou resultado e estimador | R-P5-03, R-P5-05 | `test_cost_and_operator_empty_input` |
| P5 | Sort-merge cobrava uma descida `h − 1` que a B+ real não faz (60 × 62; 15 × 1 008) | contagem de I/O | teste do P3 e matriz da base pequena | R-P5-17 | `test_smj_real_btree_cost_matches_leaves` |
| P5 | "Materializar sempre custa mais" era falso | raciocínio de custo | refazer a conta do exemplo do SKS §15.5.4.2 | R-P5-14 | contas com `external_sort_cost` no cartão D-P5-15 |
| P6 | Exceção num operador derrubava a rodada inteira | corretude | autorrevisão e estresse | "Exceção de operador derrubava a rodada inteira" (08/11, #11) | `test_operator_bug_is_recorded_not_fatal_unless_pins_leak`, `test_naive_round_aborts_and_misses_wrong_results` |
| P6 | A regra dos 5% aceitava contagens de I/O diferentes entre repetições | contagem | revisão do P2 no PR #35 | "Regra dos 5% aceitava contagem de I/O diferente…" (#35) | `test_io_divergence_is_flagged_nondeterministic` |
| P6 | `summary.csv` e `--resume` misturavam bases diferentes | corretude | revisão do P2 no PR #35 | "`summary.csv` e `--resume` misturavam bases diferentes" (#35) | `test_rows_carry_dataset_and_resume_refuses_other_dataset` |
| P6 | `measure` passava `sort_ptrs` à função de custo | contrato | P4, rodando o estimador real | "`measure` passava `sort_ptrs` ao `cost_fn`" (27/11) | `test_sort_ptrs_goes_to_the_operator_but_not_to_the_cost_function` |
| P6 | O teste de integração conferia M e política só no metadado da linha | qualidade de teste | revisores e mutação | "\"M = 8 de fato\" conferia só o metadado" (#15) | `test_whole_matrix_is_valid_with_the_real_stack` |

### 2.3 O que foi refatorado e por quê

| Parte | Refatoração | Motivo (desempenho, correção ou estresse) |
| :--- | :--- | :--- |
| P1 | O prefetch passou por quatro versões, até o cursor dono do pin (`bp.seq_scan`, D-P1-12) | **Correção:** cada uma das três primeiras versões (proteção do lote, marca `prefetched`, segunda chance) consertava um efeito colateral da anterior. A quarta segue o SKS §13.5.1.2 e tira as regras especiais das políticas. |
| P1 | Lote de prefetch em duas fases: primeiro as vítimas, depois as leituras | **Contagem:** um lote passa a custar 1 seek, como a arquitetura promete, e não `k`. |
| P2 | Meta regravada a cada `insert` e `delete`; contagens guardadas na meta do hash | **Correção e desempenho:** abrir o arquivo sem `close` via contadores errados, e o ingênuo lia 127 blocos para recontar. |
| P2 | `_rebuild` único para o `reorganize` do heap e do hash | **Correção:** o temporário só é apagado depois da recarga. |
| P2 | `_first_dead` com um `unpack_from` do diretório inteiro | **Desempenho de CPU:** 500 mil inserts de `inscricao` levavam 7,4 s. |
| P3 | Posse do descriptor nas aberturas rejeitadas | **Correção:** a abertura rejeitada não fecha mais o arquivo de outra árvore. |
| P3 | Auditoria estrutural independente do codec (folhas por `next`, profundidade pelos filhos) | **Estresse:** um teste que escreve e lê pelo mesmo codec esconde erro simétrico. |
| P4 | Lote do BNL limitado por bytes codificados e por um teto de registros em inteiros; custo pelo máximo entre passadas por blocos e por registros | **Memória e contagem:** respeitar M e fazer a fórmula seguir o operador. |
| P4 | Acesso fixado no momento da validação; cursores fechados em erro e em consumo parcial | **Correção** e `pinned() == 0`. |
| P5 | GRACE contando bytes codificados e slots, com teto por registros e reinício do par alinhado que excede WORK | **Memória:** o GRACE inicial confiava no `bfr` médio do dublê. |
| P6 | Orquestrador com 3 a 10 repetições e contadores idênticos em todas, validação contra o SQLite, status `error` e `N/A`, `--resume` com conferência de base e configuração | **Correção:** sem isso, uma rodada de 35 min parava no primeiro bug e não detectava resultado errado. |
| P6 | `compare_cost` com motivo por regra, cada regra conferida nos contadores do buffer antes de existir | **Correção da análise:** explicar as diferenças, sem escondê-las. |

---

## 3. Evidência de testes: ingênuo × refatorado

O detalhamento está em [`ai/STRESS.md`](ai/STRESS.md). Resumo:

- **Suíte de estresse** (`pytest -m stress`, no `main` `1f5a661`): 67 testes passaram, sem falhas, em 9 min
  54 s. Ela cobre:
  - buffer com 1 milhão de operações em 3 frames contra um `dict`;
  - heap e hash com 100 mil inserts e deletes, em 36 combinações;
  - B+ com 12 000 registros em 3 perfis;
  - sort e BNL com `M = 3` e skew total;
  - joins com skew total e ≥ 50 × M blocos;
  - orquestrador com 300 experimentos e falhas injetadas.
- **Estresse de sistema** (D-P1-13): a rodada final da bancada em escala 1, refeita depois do #134 e do
  #136. Foram 237 experimentos e 879 medições: 877 `ok` iguais ao SQLite e 2 `N/A` esperados, sem nenhuma
  exceção e sem `PinLeak`.

| Parte | Cenário | Versão bruta ou ingênua | Refatorada |
| :--- | :--- | :--- | :--- |
| P1 | Scan de 20 blocos, `k = 4`, LRU, `DATA = 3` | 85 leituras | **20 leituras** |
| P1 | `mark_dirty()` + `unpin()` + expulsão, 1 milhão de operações | perde **100%** dessas escritas | 100% dos blocos iguais ao oráculo |
| P2 | Abrir um hash de 3 000 registros com cache frio | 127 leituras | **1 leitura** |
| P3 | Abertura incompatível seguida de reabertura, 100 ciclos | 0 de 100 ciclos | **100 de 100** |
| P4 | BNL `curso ⋈ disciplina`, `M = 3`, 150 + 150 blocos | retém 450 registros (estoura WORK), 300 leituras | lote de 3 a 4 registros, 22 650 leituras = 150 + 150 × 150 |
| P4 | BNL com 501 registros em 62 blocos, `M = 64` | 2 passadas (64 leituras) | **1 passada (63 leituras)** |
| P5 | Hash join, skew total, `M = 3` | retém 400 registros, 700 leituras | GRACE com lotes de 1 registro: 14 515 leituras e 1 714 gravações |
| P6 | 300 experimentos com falhas sorteadas, seeds 1–3 | aborta no 3º a 9º; mede 2 a 8 de 300; detecta 0 inválidos | **mede 300 de 300; detecta 100%** |

**Por que o refatorado às vezes lê mais.** Nas linhas de P4 e P5, a versão ingênua faz **menos** I/O porque
guarda a relação em memória Python, fora das M páginas que o enunciado reserva. O refatorado supera o
ingênuo em **corretude do modelo**: o I/O medido é o que a fórmula de livro prevê para M páginas. A
ingênua só "ganha" violando o orçamento de memória.

---

## 4. Estimado × medido: onde a contagem não bateu e por quê

Na rodada final, `results/compare_cost.csv` compara 235 linhas válidas. **170 ficaram dentro da
tolerância** (10% ou 1 bloco). As **65 restantes têm motivo**, e nenhuma ficou sem explicação. Cada motivo é
uma regra do `bench/compare_cost.py`, conferida nos contadores do buffer antes de virar regra. Uma linha
pode ter mais de um motivo.

| Motivo | Linhas | Exemplo | Por quê |
| :--- | ---: | :--- | :--- |
| Reaproveitamento do buffer | 27 | INL `small_large.b_r_btree`: 101 665 estimadas, 1 667 medidas | A fórmula do livro `b + n·c` supõe que cada busca vai ao disco. A raiz e os níveis internos ficam no buffer entre as buscas. |
| Posição do registro no scan | 19 | igualdade em `dre` por scan: 832 estimadas (b/2), de 45 a 1 655 medidas | O scan para no registro achado, e a fórmula dá a média. A média das 20 consultas fica dentro da tolerância. |
| Distribuição não uniforme | 14 | faixa em `cr` por índice | A estimativa supõe `cr` uniforme entre min e max, e a base usa uma normal truncada com valores discretos. |
| Teto do INL com interno em hash (D-P4-08) | 9 | `curso ⋈ aluno` com `aluno` em hash: teto 2 + 50 × 206 = 10 302, medido 1 694 | O estimador cobra cada busca pela cadeia mais longa (um teto), e o medido segue a cadeia média (2 + 50 × 34 = 1 702). |
| Temporárias que não vão ao disco | 6 + 5 | joins sobre arquivo hash | As páginas temporárias que cabem em WORK não são gravadas nem relidas. |
| Ponteiros ordenados por bloco | 6 | faixa de 50% pela B+ secundária: 22 661 sem ordenar, 1 726 ordenados | A estimativa assume fetch convencional, 1 bloco por ponteiro. |
| Skew de chaves | 1 | — | O operador marcou o fallback por skew: uma partição não coube em WORK e foi tratada de novo. |

Três casos, contados nas partes, mostram contagens que não bateram por **defeito**, e não por modelo:

- **P1:** o prefetch com 3 frames fazia lotes de 2, e não de 5. As leituras totais batiam (20), mas os
  misses não (10, contra 4 estimados). A causa é o teto do cursor, e foi documentada como `# LIMITAÇÃO:`.
- **P4 e P5:** os estimadores do INL e do sort-merge cobravam I/O que a B+ real não fazia (descida no fetch,
  fetch sem reuso). Foram corrigidos pelas decisões D-P4-04 a D-P4-08 e D-P5-17.
- **P2:** o `external_sort_cost` supõe b blocos por passada. O registro variável reempacotado ocupa um bloco a
  mais ou a menos (144 gravações contra 136). Não é defeito de nenhum dos dois lados, e foi documentado.

---

## 5. Lições: que erros a IA mais cometeu e como foram achados

1. **A IA erra mais na contagem e no modelo de custo do que no resultado.** O bruto do prefetch (P1), o BNL
   (P4), o INL (P4 e P6) e o sort-merge (P5) devolviam as tuplas certas e contavam os blocos errado. Testes de
   conteúdo passavam. **O que achou esses erros** foram testes com o número esperado calculado à mão no
   comentário e a comparação estimado × medido na base real.

2. **A IA conserta o sintoma em vez de voltar à teoria.** O prefetch do P1 passou por três heurísticas
   antes de seguir o pin do livro. O teto do INL (P4) foi corrigido duas vezes antes de usar contagens
   físicas. A solução certa veio de uma pergunta conceitual, como "quem é o dono do pin?", e não de mais uma
   rodada de testes.

3. **A memória fora do orçamento é invisível para quem só confere a saída.** Hash join ingênuo, BNL sem
   teto, `TempHeap` com lista e referência retida no laço passaram em testes de resultado. Só a
   instrumentação (registros vivos por lote, objetos retidos) mostrou o problema.

4. **Os testes que a IA escreve junto com o código tendem a confirmar o código.** Na P2, sobreviveram 13 de
   38 mutantes no hash e 11 de 41 no índice. Na P6, 13 de 25 mutações sobreviviam. Houve um oráculo que
   comparava o arquivo com ele mesmo (P2) e teste que conferia só o metadado (P6). **Teste de mutação** foi o
   que mediu a qualidade dos testes.

5. **Revisores independentes, de contexto limpo, acharam o que a autorrevisão deixou passar.** Na P2, 73 dos
   127 achados vieram deles, inclusive no código que a IA tinha "revisado até não achar mais nada". Mas
   revisor também erra: na P1, um deles esperava 2 misses no MRU, e a conta certa era 10. Todo achado foi
   reproduzido com teste antes de ser aceito.

6. **Os erros nos limites entre camadas só aparecem com a camada real.** Exemplos: o `sort_ptrs` passado à
   função de custo (P6 × P4), o ponteiro da B+ suposto lógico quando era físico (P4 × P3) e o descriptor
   compartilhado pelo `FileManager` (P3 × P1). Dublês escondem divergência de contrato.

7. **A IA escreve números e citações plausíveis com facilidade.** Exemplos:
   - três frases do relatório não batiam com as tabelas: "uma ordem de grandeza" eram 6× (P6);
   - um cartão citava "volumes do enunciado", que a proposta não fixa (P6);
   - uma página do E&N estava citada pelo número do PDF, e não pela página impressa (P2);
   - exemplos de custo vinham de um estimador antigo (R-P5-12).

   Toda afirmação numérica foi conferida contra a tabela gerada ou contra o livro aberto.

8. **Processo também falha.** Um script da IA apagou 20 testes não commitados com um regex guloso (P1). Uma
   rodada no Windows sem UTF-8 deu 8 falhas falsas (P3). Revisores alteravam o repositório enquanto outro
   teste rodava (P2). Commitar antes de reescrever por script e isolar as execuções evitou que isso virasse
   resultado falso.

### O que mudaríamos hoje

- **Medir a contagem na base real cedo.** O estimado × medido em escala 1 revelou erros de modelo (INL,
  sort-merge, teto do hash) que as bases pequenas escondiam. Rodar a bancada assim que a pilha ficou
  completa teria antecipado as correções do #136 e do #137.
- **Partir da teoria do livro antes de pedir código.** Isso vale principalmente para o prefetch (P1) e para o
  INL (P4): as versões intermediárias custaram várias rodadas de revisão.
- **Desenhar as interfaces entre partes antes do código.** O `seq_scan` veio depois da camada 3, e P2 e P3
  tiveram de migrar. O RID da B+ mudou de lógico para físico durante a integração.
- **Escrever o estresse e os testes de mutação no começo**, e não no fechamento de cada parte.
