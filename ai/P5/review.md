# Revisão do código gerado por IA — P5

## R-P5-19 — Achados do revisor independente de corretude e I/O (29/11/2026)

Revisor em contexto limpo, só leitura, sobre a mesma versão de D-P5-17.

| Item | Gravidade | Defeito | Verificação | Tratamento |
| :--- | :--- | :--- | :--- | :--- |
| a | Alta | O regime "cabe" ignora as páginas DATA do outro lado. Contraexemplos: B+ de 134 folhas × heap de 120 páginas, 272 estimados × 422 medidos; caso e com dois heaps de 100 e 114 páginas, 243 × 1.141; com MRU, 272 × 1.118 | Confirmado pela varredura de R-P5-18 (mesma causa) | O modelo LRU contínuo reduz o salto, mas não modela a disputa. Declarada como LIMITAÇÃO em D-P5-17 e no código, com os números. Na escala quase real o efeito medido pelo revisor foi +8 em 1.671, e na base pequena é zero |
| b | Média | `fetch_cost` (P4) cobra `height` por ponteiro em B+, mas `BTreeFile.fetch` lê só a folha pelo RID físico (D-P3-04): 1.096 estimados × 331 medidos. O cálculo de páginas também contava os internos, que ficam na área INDEX | Confirmado lendo `btree_file.py` | O estimador da P5 deixa de usar `fetch_cost`: um acesso por ponteiro e `leaf_blocks` como páginas de um arquivo B+. O `fetch_cost` do P4 continua igual: é código do P4 e o Enzo vai avisá-lo |
| c | Baixa | `min(N, P)` conta páginas que nenhum ponteiro referencia (buckets vazios, páginas só com NULL) | Aceito | Texto do cartão passa a dizer "no máximo uma vez" |
| d | Baixa | Dublês com `stats()` incompleto levantariam KeyError | Aceito | Sem mudança: os dublês atuais não têm `stats` no arquivo; o caminho sem stats é testado |

## R-P5-18 — Dois regimes de fetch erram perto da fronteira; testes fracos (29/11/2026)

Revisor independente de testes, contexto limpo, sobre a primeira versão de
D-P5-17. Reproduzido com uma varredura (600 mestres em B+, detalhe em heap
com B+ secundária, B=2048, área DATA de 128 quadros):

| Páginas do heap | 80 | 100 | 107 | 114 | 120 | 127 | 134 | 160 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Medido | 158 | 180 | 192 | 218 | 261 | 328 | 420 | 800 |
| Dois regimes | 158 | 180 | 188 | 196 | 202 | 210 | **2.083** | **2.485** |
| IRM com LRU | 158 | 180 | 188 | 196 | 202 | 210 | 315 | 708 |

**Defeitos:** (a) ALTO, `sort_merge.py`, regime "cabe": entre 107 e 127
páginas o estimado fica abaixo do medido (−36% em 127), porque as folhas da B+
do mestre também usam a área DATA; logo depois da fronteira, o teto salta para
+396%. (b) MÉDIO, `test_p5_joins.py`: o teste repetia a condição do código para
escolher o ramo, então não detectava erro nela (mutações `capacity` sem −1 e
`capacity − 40` sobreviviam). (c) MÉDIO: nenhum teste tinha chave NULL, e trocar
`references` por `n_records` sobrevivia. (d) BAIXO: tirar `× fetch_cost`
sobrevivia. (e) BAIXO: docstrings de `sort_merge_join` e
`sort_merge_join_cost` ainda falavam em descida e em "sem reuso".
**Correção:** D-P5-17 passa a usar o modelo de referências independentes com
LRU, contínuo e igual aos dois regimes nas pontas; teste unitário com números
fixos para a fórmula (mata as mutações acima); teste de integração com regime
esperado explícito, chaves NULL e caso perto da fronteira.

## R-P5-17 — Estimador do sort-merge cobra uma descida que a B+ real não faz (29/11/2026)

**Onde:** `cbd/exec/sort_merge.py`, `_input_cost`, linhas 108 e 114:
`max(0, height − 1) + …` nos dois caminhos B+. **Categoria:** contagem de I/O
(estimado × medido). **Como foi achado:** o P3, ao integrar a B+ (#49),
deixou o teste `test_smj_cold_full_primary_cost_and_old_estimator_gap` em
`tests/integration/test_p3_monitor.py`: com 30+30 folhas, o medido é 60 e o
estimador dá 62. Reproduzido na pilha real com 600 mestres e 2.400 detalhes
(B=2048): estimado 229, medido 227 = 67+160 folhas. **Causa:** os cartões
D-P5-11/13 foram escritos contra dublês, antes da B+ existir, supondo que
`range(None, None)` desce da raiz. A B+ do P3 guarda `first_leaf` no
metadado (D-P3-14) e, sem limite inferior, visita só as folhas (docstring de
`BTreeFile.range` e `BTreeIndex.range`). **Achado relacionado:** na B+
secundária o mesmo experimento mede 800 contra 2.487 estimados, porque
`n·fetch` ignora o reaproveitamento das páginas do heap no buffer DATA.
**Correção:** D-P5-17. Primária: folhas. Secundária: folhas + auxiliares +
referências × `fetch_cost`, mantendo `n·fetch` como limite superior. O teste do
P3 passa a exigir estimado = medido (60).

**Segundo achado, na bancada (29/11):** com a primeira versão da correção, a
matriz na base pequena (`bench.run --only joins`, escala 0,002) deu 1.008
estimados contra 15 medidos em `join.large_large.d_r_btree.sort_merge_join` e
103 contra 7 em `small_large`. O heap de inscricao tem 7 blocos e cabe na área
DATA (128 quadros): cada página é lida uma vez, não uma vez por ponteiro.
**Correção:** D-P5-17 passa a ter dois regimes. Se as páginas de dados cabem na
área DATA (menos um quadro para o outro cursor), o fetch custa
`min(refs·fetch, páginas)`; senão, mantém o teto `refs·fetch`.

## R-P5-16 — Achados do revisor independente de teoria do Trabalho 3 (28/11/2026)

Revisor em contexto limpo, só leitura, com os PDFs dos livros. Sem erro
grosseiro de definição; imprecisões e respostas incompletas no material de
estudo da seção 4 de `Enzo_decisoes.md`. Conferidos no PDF antes de aceitar:
SKS p. 863 (TO dá **timestamp novo** ao reiniciar) e p. 877, nota 5 (SI não evita
o fantasma no sentido do SKS). Os demais itens foram aceitos pela citação de
página e por concordarem com a definição padrão.

| Item | Gravidade | Problema | Fonte |
| :--- | :--- | :--- | :--- |
| 2PL básico | Média | Omitia que não garante nem recuperável | SKS §18.1.3; E&N §21.1.2 |
| TO | Média | Não dizia que o reinício usa timestamp novo (starvation) | SKS p. 863; E&N p. 794 |
| Checkpoint fuzzy | Média | Faltava o ponteiro `last-checkpoint` / `end_checkpoint` | SKS §19.5.4 p. 930; E&N §22.1.4 p. 819 |
| Atualização postergada | Média | Faltavam no-force e checkpoint | E&N §22.2 pp. 821–823 |
| MVCC/MVTO/MV2PL | Média | Faltavam garantias e o caso TS(Ti)=W-TS(Qk) | SKS pp. 870–872; E&N p. 797 |
| Repeatable Read do PostgreSQL | Média | "impede fantasmas" só no sentido do padrão SQL | SKS p. 877, nota 5 |
| Produtos com 2PL | Média | SQL Server/Db2 só são 2PL em RR/Serializable; MGL não é "não 2PL" | SKS §18.9, §18.3 p. 856, §18.10.2 |
| Ordem da recuperação | Média | O procedimento descrito é o do E&N; o SKS refaz tudo antes do undo | SKS §19.4.2; E&N §22.3 |
| Substituição de blocos | Média | Faltavam domain separation, hot set, DBMIN | E&N §20.2.4 p. 756 |
| Citação do latch | Média | §13.5.1.3 não usa a palavra latch | SKS §18.10.2 p. 886 |
| Diversos | Baixa | dirty write e DTL, consistência "isolada", wait no lock manager, no-waiting/cautious waiting, árvore "pode" dar mais concorrência, três locks e não dois, condição da regra de Thomas, terceira condição do E&N na validação, first updater wins, seis tipos de falha do E&N, `read_item`, idempotência de undo, shadow paging com concorrência, pin×lock, fórmula do sort com b_b=1 | ver relatório do revisor |

**Correção:** seção 4 e seção 1 de `Enzo_decisoes.md` reescritas nos pontos
acima. Sem mudança de código.

## R-P5-15 — Achados do revisor independente de números (28/11/2026)

Revisor em contexto limpo, só leitura, foco em contagem de I/O, sobre os textos
desta sessão. Todos os itens foram reproduzidos com `external_sort_cost`,
`hash_join_cost` e `grep` antes de corrigir.

| Item | Gravidade | Defeito | Reprodução |
| :--- | :--- | :--- | :--- |
| a | Média | D-P5-15 e R-P5-14 diziam D = 2.340 no cenário M=20, mas o texto define o lado materializado com M−1 páginas. Com 19 páginas, 360 blocos dão 20 runs e duas fusões: D = 1.800+720+540 = 3.060. O 2.340 usava M=20 | `external_sort_cost(NS(M=20), 360, mem=19)` → 1.800 |
| b | Média | D-P5-16 descrevia a opção toss como "o operador passa `toss=True`" e "muda o contrato". As dicas já existem em `heap.py:358,470` e `hash_file.py:205,215`, e `contracts.py:204` as prevê. O experimento só ligou `BufferConfig.toss_immediate` | `grep toss`; `buffer_pool.py:538` |
| c | Baixa | D-P5-07 citava 12.077 como a economia preterida, mas com os dois lados em HASH dá para usar inscricao como referência: 3.449+3·1.664+2·33 = 8.507 | conta da docstring de `prepartitioned` |
| d | Baixa | "27% acima do possível" só vale para B=4096 e M=64. WORK=16: C −16,2%; WORK=256: A é o melhor (C +21,7%); B=8192, M=32: empate | mesma função, níveis da matriz |
| e | Baixa | Em D-P5-16 de `Enzo_decisoes.md`, a frase "nossos algoritmos não relêem blocos" contradiz o laço em blocos, que relê a sondagem (14.515 leituras para 700 blocos no estresse) | `stress.md`, estresse de skew |
| f | Baixa | `stress.md` atribuía o ganho do MRU no sort-merge só a hits; são 25 leituras e 19 gravações a menos (páginas sujas de runs descartadas antes de serem expulsas) | saída do experimento |

**Correção:** textos ajustados em `docs/decisoes/P5.md`, `Enzo_decisoes.md`,
`docs/relatorio/02_opcoes_de_projeto.md` e `stress.md`. Nenhum código mudou.

## R-P5-12 — Números de exemplo herdados do estimador antigo (28/11/2026)

**Onde:** `docs/decisoes/P5.md` (D-P5-01, 02, 04, 07, 08), `docs/estudo/P5.md`
linhas 38–40, `Enzo_decisoes.md` e a tabela da P5 em
`docs/relatorio/02_opcoes_de_projeto.md`. **Categoria:** documentação e
contagem. **Como foi achado:** ao preparar o estudo da arguição, os exemplos
foram conferidos contra `results/base_stats.csv`. Os textos usavam `aluno` com
1.962 blocos e `inscricao` com 4.588. Desde o PR #104 (estimador do P6 com codec
e slotted page reais), em B=4096 são 1.664 e 3.449. **Consequência:** todas as
contas derivadas estavam erradas (38 partições, 19.802, 15.802, 1.964, 5.892).
O código não usa esses números; o risco era a defesa oral citar valores falsos.
**Correção:** recalcular pela própria `hash_join_cost`/`_partition_count`, com
M=64: 33 partições, média 50,4 blocos, direto 1.666, GRACE 3·5.113+4·33=15.471,
reaproveitando o HASH de aluno 1.664+3·3.449+2·33=12.077.

## R-P5-13 — Citação errada da folga de 20% (28/11/2026)

**Onde:** `Enzo_decisoes.md`, D-P5-02. **Categoria:** referência. **Como foi
achado:** leitura do SKS 7ª ed. O *fudge factor* de cerca de 20% está em
§15.5.5.3 (*Handling of Overflows*, p. 715), não em §15.5.5.1. **Correção:**
citação ajustada. O cartão D-P5-01 também dizia que o E&N não tinha sido
conferido; agora aponta J4 em §18.4.1, p. 669.

## R-P5-14 — Justificativa falsa em D-P5-11: materializar nem sempre custa mais (28/11/2026)

**Onde:** D-P5-11 em `docs/decisoes/P5.md` ("A opção de materializar
aumentaria as transferências") e o mesmo argumento em `Enzo_decisoes.md`.
**Categoria:** raciocínio de custo. **Como foi achado:** ao conferir o exemplo
de SKS §15.5.4.2 (p. 711), que ordena cada relação com toda a memória, grava a
saída e depois funde. Recalculado com `external_sort_cost` do P4:

| Caso | Dividir WORK (atual) | Materializar o lado menor | Materializar o maior |
| :--- | ---: | ---: | ---: |
| aluno⋈inscricao, B=4096, M=64 | 25.565 | 18.667 | 22.237 |
| cenário de `test_costs`, 180+360 blocos, M=20 | 2.700 | 2.700 | 3.060 (antes registrado como 2.340; ver R-P5-15a) |

Dividir M ao meio pode custar uma passada de fusão a mais nos **dois** lados.
Materializar um lado custa 2·b daquele lado, mas libera M−1 páginas para o
outro. A afirmação só vale quando a divisão não acrescenta passadas.
**Correção:** o código continua correto (só a justificativa estava errada).
D-P5-11 foi marcada como revista, com o argumento corrigido, e a alternativa
foi avaliada em D-P5-15.

## R-P5-09 — Contabilização dentro de assert (27/11/2026)

Em `raw/hash_join_primary_v1.py`, no laço `_block_join`, a inclusão no
orçamento após troca de lote estava dentro de `assert budget.add(record)`.
Em Python -O a chamada desaparece e o próximo lote pode exceder a página.
Encontrado na autorrevisão antes da correção. Mover a chamada para fora do
assert e manter a contabilização também no modo otimizado.

## R-P5-10 — Prefixo errado na asserção de temporários

Na primeira versão de `tests/integration/test_p5_joins.py`, a fixture
buscava `__tmp*`, mas `Catalog.temp` usa `__temp`. O teste de abandono
comparava todo o diretório e passou. A conferência do catálogo revelou que
a asserção adicional da fixture não detectaria um arquivo temporário órfão.
Corrigido para o prefixo utilizado pela camada de armazenamento.

## Revisão independente da entrega (27/11/2026)

| Foco | Evidência e decisão |
| :--- | :--- |
| Corretude | 94 testes sem estresse e 1 de estresse. Revisor também relatou 360 consultas na pilha real comparadas ao laço duplo, com quatro variantes, payload variável, duplicatas, NULL e zero pins/temporários. Sem novo defeito confirmado. |
| Recursos | 95 testes no estado examinado. Conferiu WORK, bytes, fan-out, encerramento e estimativas. Sem novo defeito confirmado. B+ real ausente. |
| Contratos | 83 testes. Guia antigo prescrevia ValueError para M insuficiente no sort-merge, enquanto operador e estimador sinalizam NotApplicable. D-P5-11 preserva a exceção da bancada e corrige o guia, com teste de M=3 e dois heaps. |
| Testes | 96 testes antes da ampliação. Reproduziu duas lacunas com mutações em memória. Os testes anteriores aceitavam rejeitar sort-one e ignorar HASH se só s estivesse organizado. Acrescentados ambos os lados em sort-one e HASH exclusivamente em s. |

### R-P5-11 — Cobertura de orientação física

As mutações de cobertura do revisor afetavam `_plan` nos dois operadores. O
caso misto agora roda com M=3 e um sort real do P4 em ambas as orientações.
O caso HASH em s valida multiconjunto, variante e temporários só em r com
ambas as orientações do construtor. São regressões da cobertura, sem alteração
da classificação de produção.

O revisor repetiu os quatro casos após a ampliação. Todos passaram.
O mutante que rejeita sort-one falhou nas duas orientações, e o mutante
que ignora HASH em s falhou com build r e s. As mudanças foram só em memória.
Em execução com Python -O, os cenários reais de overflow e estresse passaram
(2 testes), verificando que a contabilização da R-P5-09 é executada.

## R-P5-08 — Precedência do atalho direto sem hashes incompatíveis (24/11/2026)

- **Categoria:** qualidade dos testes; gravidade média.
- **Origem:** revisor independente `hash65_test_setup`, somente leitura e contexto limpo.
- **Arquivo antes da correção:** `tests/test_hash_join.py:606–615`, `test_in_memory_precedes_primary_hash_reuse`.
- **Lacuna:** o teste de precedência só usa N/seed iguais. Os casos incompatíveis usam M=4 e não cabem no atalho; uma classificação que verifique incompatibilidade antes de capacidade não seria detectada.
- **Cenário detector:** mesmo registro/caminho PRIMARY HASH nos dois lados, M=64, mas s com N=13 ou seed=19. D-P5-01/07 requerem in-memory e nenhum temporário/bucket scan.
- **Correção de cobertura planejada antes de alterar:** preservar o caso original e acrescentar N e seed incompatíveis ao teste de precedência; conferir também custo sem escrita. Não é um defeito confirmado no núcleo atual, que ainda não implementa as variantes da #65.
- **Verificação:** implementação correta com **80 passed in 0.23s**. A mutação que antecipa incompatibilidade foi detectada nos dois novos casos (**2 failed, 1 passed, 77 deselected in 0.15s**), sem editar produção. O revisor conferiu a correção e executou os sete casos novos com **7 passed, 73 deselected**. Suíte completa: **216 passed, 3 skipped in 36.58s**. Nenhum novo achado nessa alteração; variantes físicas ainda pendentes.

## R-P5-01 — Referência do laço retém registro do lote anterior (23/11/2026)

- **Categoria:** memória/corretude da contabilização lógica.
- **Arquivo e linha da versão bruta:** `ai/P5/raw/hash_join_grace_v1.py:177` (laço) e `:181` (troca de lote), que permanece imutável.
- **Arquivo de produção:** `cbd/exec/hash_join.py`, mesma função na primeira versão.
- **Como foi achado:** autorrevisão identificou que a variável `match` sobrevive ao `for`; reprodução com `test_block_join_releases_previous_chunk_records`, usando tuplas com acompanhamento de vida útil e entrada gerada sob demanda.
- **Entrada → defeito:** M=4, bfr=1, seis registros no construtor, lotes de dois. Na abertura das três varreduras do probe havia **[2, 3, 3]** registros vivos do construtor; o limite era dois. `chunk.clear()` sozinho não libera a referência retida em `match`.
- **Teste antes da correção:** **1 failed, 27 passed in 0.23s** em `tests/test_hash_join.py`; o teste compara com [2,2,2] e falhou.
- **Correção planejada (registro antes de alterar):** liberar explicitamente a referência de `match` ao terminar cada sondagem, antes de limpar/substituir o lote. Preservar a versão bruta.
- **Verificação após correção:** `test_block_join_releases_previous_chunk_records` passou com [2,2,2]; arquivo inteiro com **33 passed in 0.18s** (inclui os novos testes de custo).

## R-P5-02 — Cartões novos sem incorporação ao relatório (23/11/2026)

- **Categoria:** aderência documental/integração.
- **Arquivos:** `docs/decisoes/P5.md` (novos D-P5-01 a D-P5-04), `docs/relatorio/02_opcoes_de_projeto.md` e índice gerado `docs/relatorio/gerado/decisoes.md`.
- **Como foi achado:** suíte completa após acrescentar os cartões: **2 failed, 167 passed, 3 skipped in 40.89s**. Falharam `test_generated_parts_are_up_to_date` e `test_every_decision_card_is_justified_in_the_design_chapter`.
- **Defeito:** os cartões estavam registrados, mas ainda sem justificativa citada no capítulo 2; o índice versionado ainda tinha 23 cartões, enquanto o gerador encontrou 27. O enunciado §7.2.2.a exige justificativa de todas as opções no relatório.
- **Correção planejada (antes de alterar):** acrescentar ao capítulo 2 a seção das escolhas P5 já confirmadas e regenerar o índice com o comando existente. Preservar texto e decisões dos outros integrantes e não alterar os testes.
- **Verificação após correção:** acrescentada a seção P5 confirmada ao capítulo 2 e regenerado o índice pelo comando existente. `tests/test_report.py`: **16 passed, 1 skipped in 0.19s** (quatro cartões nesta rodada; regenerar novamente se houver decisões posteriores).

## R-P5-03 — Vazio com bloco alocado rejeitado (23/11/2026)

- **Categoria:** corretude/contrato; gravidade média.
- **Origem:** revisor independente `review_contracts`, contexto limpo e somente leitura.
- **Arquivo e linhas antes da correção:** `cbd/exec/hash_join.py:106`, `_capacity` em `:93–94`, guarda de `_join_pair` em `:191–192`.
- **Reprodução confirmada:** tabela com zero registros, um bloco alocado e bfr=0; `test_empty_with_allocated_block` levanta ValueError em vez de devolver []. Estatística é válida após deletes sem liberar o bloco.
- **Correção proposta antes de alterar:** reconhecer vazio por n_records no mesmo plano usado por operador e custo, evitando scans; escolha apresentada ao integrante.
- **Verificação anterior:** falha reproduzida na rodada **14 failed, 42 passed in 0.53s** (inclui demais cenários novos de revisão).
- **Verificação após correção:** escolha D-P5-05 confirmada; cardinalidade propagada em `_Source`, plano `empty` comum ao operador e custo. Regressão passou; suíte N1 final **73 passed in 0.21s**, suíte completa **209 passed, 3 skipped in 35.91s**. Revisão final de contratos sem novo achado N1.

## R-P5-04 — Média fracionária não admite nem um registro (23/11/2026)

- **Categoria:** memória/corretude; gravidade média.
- **Origem:** revisor independente `review_correctness`, contexto limpo e somente leitura.
- **Arquivo e linhas antes da correção:** `cbd/exec/hash_join.py:95–97`.
- **Reprodução confirmada:** M=3, bfr=0,5, uma linha de cada lado e dois blocos por lado. `test_sparse_fractional_bfr` deveria emitir [(1,100,1,200)], mas o fallback levanta ValueError porque floor(1×0,5)=0.
- **Causa:** bfr é ocupação média do arquivo, não o inverso do tamanho físico de um registro. Uma tabela esparsa pode ter menos de um registro por bloco e ainda aceitar um registro não estendido em uma página.
- **Correção proposta antes de alterar:** rever D-P5-03 com mínimo de um registro por página para bfr positivo menor que um. A decisão foi apresentada ao integrante; aguardar escolha, sem tratar como já aprovada.
- **Verificação anterior:** falha reproduzida na rodada **14 failed, 42 passed in 0.53s**.
- **Verificação após correção:** Enzo confirmou D-P5-06; capacidade usa floor((M−2)×max(1,bfr)), mantendo rejeição de bfr não positivo/não finito para construtor não vazio. Casos de bfr=0,125/0,5/0,99/1/1,5 passaram; suíte N1 final **73 passed in 0.21s**. Capacidade em bytes permanece pendente de N2.

## R-P5-05 — Custo positivo para join vazio sem leitura (23/11/2026)

- **Categoria:** contagem/modelo de custo; gravidade média.
- **Origem:** revisor independente `review_resources`, contexto limpo e somente leitura.
- **Arquivo e linha antes da correção:** `cbd/exec/hash_join.py:258–260`.
- **Reprodução confirmada:** r vazio, s=30 registros/15 blocos, M=4. Operador faz zero scans e temporários; custo retorna 15 transferências em auto/r e 123 com build=s. Diferença independe do cache.
- **Correção proposta antes de alterar:** mesmo plano reconhecer entrada vazia e devolver Cost(0), também com orientação forçada; escolha apresentada ao integrante.
- **Verificação anterior:** 12 casos parametrizados em `test_cost_and_operator_empty_input` falharam na rodada **14 failed, 42 passed in 0.53s**, por custo incorreto ou ausência de atalho quando há bloco alocado.
- **Verificação após correção:** D-P5-05 confirmada; custo retorna reads=0, writes=0 e seeks=0 para o mesmo plano empty que não abre scans/temporários. Todos os 12 casos passaram nas duas orientações e com zero/um bloco retido; suíte completa final verde.

## R-P5-06 — Lacunas dos testes de fronteira e metadados (23/11/2026)

- **Categoria:** qualidade dos testes; alta para limite do construtor, média para posições de coluna e auto escolher s.
- **Origem:** revisor independente `review_tests`, contexto limpo e somente leitura; relatou três mutações em memória que sobreviveram aos 33 testes iniciais.
- **Arquivos:** `tests/test_hash_join.py`, fixture `case`, `test_orientation` e `test_underestimated_build_restarts_before_output` na primeira versão.
- **Cenários descobertos:** duplicar a capacidade do build ainda causava excesso no caso antigo de 25 registros, não expondo a regressão; todas as colunas de join estavam na posição zero; nenhum caso não vazio obrigava auto a escolher s.
- **Correções de cobertura:** testes novos de limite exato (quinto registro versus capacidade quatro), colunas em posições/nomes diferentes nos dois lados, auto escolhendo s e caso em que isso evita temporários. Nenhum teste antigo foi enfraquecido ou removido.
- **Verificação:** repetidas as três mutações só em memória, sem alterar produção: dobrar capacidade foi detectado pelo teste de fronteira (1 failed, 57 deselected); forçar coluna zero foi detectado nos quatro casos (4 failed, 54 deselected); forçar auto=r foi detectado (1 failed, 57 deselected). As falhas são deliberadas para confirmar que os testes rejeitam os mutantes. As falhas pendentes na produção continuam sendo R-P5-03/04/05.

**Atualização posterior:** R-P5-03/04/05 corrigidos após confirmação; a rodada final passou. A frase anterior registra o estado durante a execução dos mutantes.

## R-P5-07 — Fronteira fracionária não distingue floor de ceil (23/11/2026)

- **Categoria:** qualidade dos testes/memória; gravidade média.
- **Origem:** revisor independente `final_tests`, contexto limpo e somente leitura.
- **Arquivo antes da correção:** `tests/test_hash_join.py`, `test_underestimated_build_boundary`, com apenas bfr=2 e capacidade quatro.
- **Como foi achado:** mutação somente em memória que troca floor por ceil em `_capacity` passou nos 66 testes. Com produto inteiro, os dois arredondamentos coincidem; os casos bfr<1 exercitavam só uma linha.
- **Cenário detector:** M=4 e bfr=1,6: limite floor(2×1,6)=3. O quarto registro deve causar migração de in-memory para GRACE; ceil permitiria quatro.
- **Correção de cobertura planejada antes de alterar:** parametrizar a fronteira com capacidades esperadas calculadas à mão, preservando o caso antigo bfr=2. Nenhuma mudança na implementação ou na escolha D-P5-03/06.
- **Verificação:** a implementação correta passou com **69 passed in 0.20s** após os primeiros três casos novos; o mutante floor→ceil foi detectado em três fronteiras (**3 failed, 1 passed, 65 deselected in 0.15s**). A parametrização foi ampliada para confirmar o teto exato e passou com **73 passed in 0.21s**. O revisor final de testes conferiu a alteração, confirmou que preserva o caso antigo e relatou novamente que os três excessos fracionários rejeitam o mutante.

## Revisão final da etapa N1 — 23/11/2026

Quatro revisores independentes, contexto limpo e somente leitura, após as
correções de produção:

| Revisor | Foco | Resultado |
| :--- | :--- | :--- |
| `final_correctness` | Corretude | Sem novo defeito N1; 66 testes passaram na versão de cobertura então disponível. Relatou 400 casos aleatórios adicionais comparados com laço duplo, sem gravar arquivos. |
| `final_resources` | I/O e memória | Sem novo defeito N1; conferiu reservas, referências, cursores, temporários e custo/plano; 66 testes passaram. |
| `final_contracts` | Contratos e escopo | Sem violação confirmada no marco N1; 66 testes passaram. |
| `final_tests` | Qualidade dos testes | Encontrou R-P5-07; após ampliar a fronteira confirmou o tratamento sem enfraquecer a cobertura e executou 73 testes passando. |

Os ensaios aleatórios do revisor são informação de revisão, não bateria N5
persistida. Nenhum desses resultados comprova memória física ou I/O real. A
suíte final executada pelo agente principal teve **209 passed, 3 skipped in
35.91s**. Todos os achados confirmados deste marco foram tratados; as limitações
de integração continuam declaradas, sem marcar a issue #61 como concluída.
