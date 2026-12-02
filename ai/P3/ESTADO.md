# Estado da parte P3 — atualizado em 30/11/2026

## 01/12/2026 — Publicação final dos slides autorizada

- Gabriel aprovou a versão local e autorizou commit/push, atualização do PR117, saída de rascunho e merge.
- Versão final: 38 slides; melhorias de gráficos/textos e ajustes5/8/14/17/18/21; frase final de memória conferida. PDFs idênticos e pacote PPTX/XML validado, com notas preservadas.
- Sem mudanças em cbd/, resultados experimentais ou decisões técnicas. Revisões independentes e inspeção visual concluídas nas etapas anteriores.
- A #73 inclui ensaio completo cronometrado, ainda não demonstrado nesta conversa. O PR será vinculado com Refs #73, sem fechamento automático.


## 01/12/2026 — Slides P2/P3 revisados, aguardando Gabriel

- Branch atual `p2/apresentacao-v0`, conferida com o remoto antes da edição. Sem commit/push nesta etapa.
- Slides 24/25/26: DRE, CR e ocupação/manutenção, nesta ordem; joins seguem depois. Valores medidos nos gráficos; componentes coloridos na ocupação e valores escuros na manutenção. Estimativas sem novos rótulos numéricos.
- Texto CR aprovado explica registros nas folhas primárias por CR, releituras do secundário a 50% e recuperação por bloco. Sem quarto ponto novo.
- `apresentacao.pdf`, `docs/apresentacao/main.pdf` e PPTX sincronizados, 38 slides e notas preservadas. Demais 35 páginas preservadas. Revisão independente de números/layout sem defeitos concretos; testes do relatório 19 passaram/1 ignorado.
- Lista de alterações e prévias locais fora do repositório em `../revisao_slides_20261201/`. Falta Gabriel avaliar o resultado visual. Nenhuma mudança na B+ nem nos resultados da bancada.


## 30/11/2026 — Ajustes da revisão do PR #135

- Revisão P1 do head 898777a conferida; falha do índice gerado reproduzida antes da correção.
- Executado `python -X utf8 -m bench.report`: somente a linha D-P3-01 do índice mudou, incluindo as quatro seções que efetivamente a citam. Capítulo, decisões e código preservados.
- Testes do relatório: 19 passaram e 1 ignorado (PDF opcional). Revisão independente confirmou o índice e as citações; verificações de camadas/hash e `git diff --check` limpas.
- Suíte ampla na branch, sem estresse: 1019 passaram, 1 ignorado e 67 desmarcados em 374,96 s (Python 3.11.9). Rodada global com estresse interrompida sem resultado final; não alegar validação completa do estresse nem do main após merge.
- Corpo do PR atualizado para `Closes #63`. A revisão de Vivian continua registrada; novo commit não equivale a aprovação nem a merge.

## Esclarecimento do escopo estático — estado vigente

- Gabriel pediu reforçar a justificativa de não oferecer manutenção dinâmica,
  após preocupação de P6 com §§3.4.3/7.1. Não é nova escolha: D-P3-01 já reúne
  bulk loading e leitura após carga; D11/D12 definem ocupação/construção.
- PDF atual conferido: §3 recomenda Insert/Delete; §3.4.4 permite método de
  construção; §§3.4.3/7.1/6.1.1 mantêm menções à manutenção. Não há dispensa
  expressa de todos esses itens por escolher bulk.
- Acrescentada seção de aplicabilidade no capítulo2 do relatório, com
  justificativa, cobertura, limitação e evidências por item. D01, guia e
  post-mortem remetem a essa explicação. Status histórico de D01 atualizado.
- Explicitado que D11 pode redistribuir o último par na carga; isso não é
  redistribuição/fusão por alterações posteriores. Sem alegar ganho de I/O pela
  ausência de algoritmos que uma árvore equivalente poderia não executar.
- Corrigida abreviação “Folga90%” para ocupação-alvo de90% em D11/relatório.
  Índice gerado sincronizado. test_report:16 passaram/1 ignorado. Sem código novo,
  commit ou push nesta etapa. Não registrar concordância do professor inexistente.

## Post-mortem ampliado — estado vigente

- Versão curta preservada no commit46ee64d. Gabriel autorizou ampliar o documento
  no padrão P1, registrando mais falhas verificáveis sem inventar bugs.
- Post-mortem atual contém12 episódios categorizados: bug funcional de abertura,
  planejamento, expectativas/cobertura de testes, documentação e incidente de
  execução UTF-8. Não são12 bugs funcionais nem achados novos no código.
- Conferidas fontes em review/stress/prompts, testes e relatório no commit
  eaa2411. Exemplos de mudanças de decisão não são contados como erros de código.
- Ampliação também detalha os cenários de estresse, custos físicos, intervenções
  de Gabriel e pendências de integração. Resultados finais de P6 não incluídos.
- Apenas documentação alterada; sem commit/push nesta etapa. Revisão de Gabriel
  e conferência final no main permanecem pendentes.

## Fechamento63 — estado vigente

- Branch `p3/63-fechamento`, baseada em9d0223b (PR119 aberto), separada da branch
  já enviada de validação. PR113/118 mesclados;51/56/57 aguardam PR119.
- `ai/P3/post_mortem.md` criado como rascunho conciso para Gabriel: três pedidos
  com links raw, defeito de descritor, lacunas de cobertura, comparação0/100
  ciclos e custos físicos controlados. Sem resultados experimentais finais.
- Revisão independente documental confirmou fatos/números; ajustes de clareza e
  cronologia dos snapshots aplicados. Não houve mudança de código nem nova suíte.
- Resumo das decisões, tabela de requisitos, material de estudo e evidências
  já existem. Não reabrir implementação das issues concluídas.
- Falta: leitura/revisão de Gabriel, commit/integração deste fechamento, integrar
  PR119 e conferir camadas/testes no main final. Arquitetura ainda contém referência
  histórica a expected_height; proposta de ajuste documental separado preparada.
- P1 consolidará o post-mortem no documento do grupo. Estimadores dos colegas e
  bancada final continuam acompanhamentos separados. Nenhum commit/push nesta etapa.

## Estado executável atual — validação51/56/57 em29/11/2026

- Branch `p3/51-validacao-bulk-custos-estresse`, criada de origin/main03ef9ef.
  PR113 e proteção P2/PR118 já integrados. Nenhuma escrita no main.
- Gabriel atualizou51/56/57 e autorizou executar os critérios. expected_height
  e helper/teste de stub retirados após busca de consumidores. Chave JSON
  homônima de compare_cost é independente e permanece.
- Auditoria em tests/test_btree_validation.py descobre folhas por next e altura
  por filhos, sem usar meta.height como oráculo; confere mínimos/ordem,
  separadores, alcance e profundidade uniforme.0/1/1600 nos três perfis,
  reabertura e secundário com entrada desordenada/limpeza/retry:11 testes passaram.
- Custos56: zero escritas nas consultas profundas; secundário com1000 RIDs:
  1 folha+3 auxiliares=4 leituras; fetch do heap à parte=1. Guia §14 explicita
  janela fria e custos esperados por cenário, sem mudar estimadores dos colegas.
- Estresse57:12000 registros por perfil, B4096/2frames por área, seed29005157.
  Alturas4/4/3, folhas1785/1805/111, internos91/97/7. Registros completos, RIDs,
  buscas/faixas/estrutura antes/depois de reabrir; grupo de5000 RIDs.
- Comparação rawv2×atual: mesmos3000 registros e100 ciclos de abertura rejeitada.
  Bruta falha no primeiro; atual completa100; pins0. Snapshots intocados/hash
  conferido e importações isoladas. Melhoria de corretude, não ganho de tempo.
- validation+reads+partial:39 passaram. Revisores independentes de testes, I/O
  e contratos sem achado concreto; executaram39,4 e33 testes sobrepostos.
- Baseline sem UTF-8 teve8 falhas/930 acertos por leitura de docs em cp1252.
  Repetição com `python -X utf8` (incluindo11 casos novos, antes da retirada
  do stub):949 passaram/1 ignorado/63 desmarcados em148,01s. Sem alterar testes
  dos colegas; não esconder a execução inicial.
- Rodada final UTF-8:948 passaram/1 ignorado/63 desmarcados em199,40s. Conjunto
  P3+monitor+proteçãoP2 com stress próprio:136 passaram em35,38s. Há sobreposição;
  não somar. Sem estresse global dos demais módulos.
- Arquitetura geral §6 ainda contém assinatura histórica expected_height,
  sem consumidor real; retirar referência exige alinhamento documental em PR
  separado segundo AGENTS. Guia §14 explicita a retirada aprovada na issue51.
- Restam bancada final/estimadores dos consumidores e fechamento63/post-mortem.
  Alterações locais sem commit/push/PR; nenhuma issue fechada por esta execução.

## Estado anterior à validação51/56/57 — histórico preservado

- D01–D14 aprovadas. Construção/persistência dos três perfis, stats, scan, search/range/fetch públicos implementados na branch. D13 documental89b778d e implementaçãoed24a8d já enviados; D14/leituras nesta entrega. Sem merge no main.
- Catálogo cria/carrega/analyze/cria índice/fecha/reabre; consultas reais P4/P5 passam contra SQLite, incluindo B+ primária e secundária. expected_height continua lacuna explícita; Table/P2 não foi alterada.
- Sem manutenção dinâmica. Item14 conferido e fechado pelas decisões existentes;7 testes públicos de limites aprovados sem alterar produção. Política21/22 acordada; P2 implementará recusa antecipada na Table/catálogo pela issue#116 após merge de P3.
- P6: issues#114 (bulk-only) e#115 (4096 B), abertas por autorização de Gabriel e atribuídas a bepo7. Não fechar issues antigas automaticamente.
- Relatório P3 e índice gerado corrigidos localmente; cartões D01–D14 justificados. Rodada ampla sem stress:928 passaram,1 ignorado,59 desmarcados em178,15s; três casos de fronteira adicionados após a coleta também passaram no conjunto direcionado final de7 limites. Sem nova execução do estresse global ou matriz experimental.
- Estimadores a alinhar: fetch físico custa1 folha; percurso completo usa first_leaf. Teste SMJ mediu60 leituras contra62 estimadas por P5; diferença explícita, sem alterar seu código.
- Histórico abaixo preserva estados anteriores; as pendências antigas de create/open/stats/leituras não descrevem mais o código atual.

## Pronto

- Branch local `p3/44-btree-bulk-loading` criada sobre `baae948`; comparação pelo conector GitHub confirmou que esse commit coincidia com `main` no início da sessão.
- `docs/decisoes/P3.md`: D-P3-01 (§3.4.4: bulk loading; somente leitura após construção como limitação adicional), resumo, premissas de P1/P2, referências e pendências. É documentação, não prova de implementação.
- D-P3-02 registrada: §3.4.1, um campo da tabela por B+ primária UNIQUE/NOT UNIQUE.
- D-P3-03 registrada: primária NOT UNIQUE com desempate interno. Tamanho/geração/codificação do identificador definidos depois em D-P3-05; referência pública escolhida depois em D-P3-04. Primária UNIQUE e agrupamento do secundário não recebem essa obrigação.
- `docs/implementacao/P3_arvore_bplus.md` (antes `P3_PLANO_ATUAL.md`): especificação operacional parcial para implementação incremental, com formatos aprovados, comportamentos, invariantes, entregas e lacunas L01–L05. Separada do guia histórico desatualizado; não é código pronto.
- Guia P3 com aviso do escopo revisto e resumo atualizado; `docs/estudo/P3.md` com explicação e perguntas de fixação.

- D-P3-04 registrada: referência física bloco + slot, 6 B no formato de P2, para primária UNIQUE e NOT UNIQUE; codificação e fetch isolados implementados, integração pública pendente.
- Notion: mapa editável com 23 itens em cinco grupos, estados coloridos e implementação separada; base collection://4269ab02-1b6d-81f0-a41a-000bb0ca0dda.

- D-P3-05: contador global por árvore desde 1, u32 de 4 B big-endian, somente primária NOT UNIQUE. Persistir IDs nas entradas; sem contador de próximas inserções. Layout e implementação pendentes.

- D-P3-06 registrada: layout compacto dos internos comum aos três usos; k por perfil, fan-out calculado, sem irmãos/pai/slots. Codec de página e roteamento isolados agora implementados; árvore persistente pendente. Layout amplo continua parcial.

- D-P3-07 registrada: folhas primárias com SlottedPage/codecP2; UNIQUE só registro, NOT UNIQUE ID 4 B + registro. Sem cópia extra da chave; limites B−14/B−18. Codec de entradas implementado; builder e consultas públicas pendentes.

- D-P3-08 registrada: folha secundária com chave/quantidade total/início bloco-slot e auxiliares SlottedPage compartilhadas/encadeadas. Quantidade delimita grupos, não páginas. Largura/codificação fechadas por D-P3-09: u32 LE de 4 B; secundário sem implementação.

## Em andamento

- Issue #44: layout e decisões §3.4. Método de carga (§3.4.4) e campo único (§3.4.1) registrados; critérios de layout/implementação ainda não concluídos.

## Falta

- Formato e validação básica do bloco1 aprovados em D-P3-10 complementada; implementar metadados/create/open. D11 fecha ocupação/preenchimento L03; decidir memória/construção/publicação e comportamentos finais L04/L05. L01 fechada em D-P3-09: quantidade total secundária u32 LE de 4 B. Organização das listas auxiliares definida em D-P3-08. Internos/fan-out máximo D-P3-06 têm testes isolados; não há builder multinível.
- Alinhar rejeição de manutenção com P2 e retirada da variante incremental com P6. Nenhum desses ajustes foi realizado.
- Implementar `BTreeFile` e `BTreeIndex` com os acessos necessários, persistência, estatísticas e testes.
- Atualizar critérios das issues afetadas com autorização de Gabriel antes de qualquer escrita no GitHub.

## Requisitos do enunciado cobertos

| Enunciado § | Onde está | Teste/prova |
| :--- | :--- | :--- |
| §3.4.4 e justificativa §7.2.2.a | D01/D12 e build_parents/bulk_load | test_btree_build: carga primária/secundária, níveis, reabertura e recursos |
| §3.4.1 | `docs/decisoes/P3.md`, D-P3-02 | test_btree_reads e test_p3_monitor: árvores funcionais com um campo |
| §3 / parte de §3.4.2: duplicatas da primária | D-P3-03/05/07 e `btree_node.py` | `test_btree_node.py` prova prefixo e comparação; `test_btree_partial.py` preserva duplicatas em folhas de teste |
| Parte de §3.4.2: internos/fan-out | D-P3-06 e `_InternalPage` | test_btree_node/build/reads: bytes, fan-out, construção multinível e roteamento real |
| Referências físicas e parte dos acessos §5 | D-P3-04, `_fetch_primary`, `_descend` | Fetch frio = 1 folha; altura3 = 2 internos + 1 folha nos testes isolados |
| §3.4.3 e representação §4.2 | D08–D12 e builders | test_btree_build: mínimos/caudas/grupos reais; test_btree_reads/test_p3_monitor provam acessos públicos e integrações |
| §6.1.1 manutenção | Limitação do recorte registrada em D-P3-01 | Sem alegação de manutenção dinâmica implementada |

## Desvios ou dúvidas sobre o contrato

- D-P3-04: alinhar P4 fetch_cost (access.py:112–114), ainda calculado pela altura para BTREE apesar de a referência física acessar diretamente a página. Comentário Ptr em contracts.py ainda prevê chave/seq; não foram alterados consumidores nesta sessão.

- Guias/contratos e algumas issues ainda pressupõem insert/delete dinâmicos. D-P3-01 é decisão de P3; ainda falta alinhamento/alteração de consumidores. Não fingir conformidade integral com a API de mutação.
- P2 já oferece SlottedPage com HEADER=10 e sem USER, chaves INT=4 B/FLOAT=8 B e RID heap/hash=6 B. Não recuperar layouts antigos sem nova decisão.

## Decisões provisórias a rever

- Nenhuma nova escolha técnica provisória. D-P3-01 a D-P3-11 têm escolhas aprovadas (D10 complementada fecha o formato/vazio/validação básica de L02); L01 fechada; detalhes pendentes estão enumerados nos cartões e não devem ser preenchidos silenciosamente.

## Testes e validação — histórico documental

- Nenhuma implementação B+ foi entregue nesta sessão. Não usar este documento para afirmar que a B+ já funciona.
- `git diff --check`: sem erros. Links relativos dos documentos novos conferidos.
- Revisor independente, somente leitura, conferiu as premissas atribuídas a P1/P2 contra cartões e código e não apontou divergências.
- `python -X utf8 -m pytest -q` foi iniciado como referência, mas interrompido sem resumo final: a suíte inclui estresse de um milhão de operações de buffer. Não há resultado completo aprovado nesta sessão; a entrega altera apenas documentação.

## Primeira implementação parcial — 28/11/2026

- Autorizada por Gabriel: componentes aprovados e esqueletos para lacunas conhecidas, sem escolher resultados/formatos pendentes. Nenhum código de P1/P2/P4/P6 modificado.
- Arquivos `cbd/files/btree_node.py` e `btree_core.py`: internos, codec de entradas, RID, descida por contexto explícito e fetch físico. Interfaces públicas em `btree_file.py` e `btree_index.py` permanecem esqueletos, exceto codificação do RID.
- Primeiras versões completas preservadas em `ai/P3/raw/*_v1.py` antes de refinamentos. Não editar raw.
- Quatro focos de revisão independente: corretude, contratos, recursos e testes. Sem bugs concretos nos componentes; lacunas de cobertura corrigidas e registradas em review.md.
- NÃO afirmar que colegas já podem usar a B+. `create/open` falham em L02 antes de I/O; `test_access_with_real_btree` agora é ativado pelo módulo e falha nessa dependência. Nenhum teste antigo alterado.
- Validação final desta entrega será registrada abaixo; sem commit/push automático.

### Resultado desta entrega parcial

- `python -m pytest -q tests/test_btree_node.py tests/test_btree_partial.py`: **46 passaram**. Testes de bytes/formato, componentes com P1/P2 reais e falha explícita dos esqueletos; não provam uma árvore pública utilizável.
- `python -X utf8 -m pytest -q -m 'not stress'`: **758 passaram, 3 falharam, 1 ignorado, 57 desmarcados**. Falha B+ esperada em `test_access_with_real_btree` por create/L02. Duas falhas em `test_report.py`: parser rejeita os cartões P3, cujos títulos/status já estavam fora de seu formato no HEAD anterior à implementação. Documentação dos cartões e relatório não alterados nesta entrega.
- Primeira execução sem `-X utf8` também revelou falhas por leitura cp1252 de fontes UTF-8; repetir em modo UTF-8 removeu esses erros sem mudar arquivos de colegas. Usar esse modo nas próximas verificações em Windows.
- Suíte completa iniciada, mas interrompida sem resumo final; não declarar que o estresse completo passou. Esta entrega parcial não implementa construção, manutenção ou concorrência de iteradores.
- Revisão independente e simulação de regressão em nós cheios concluídas; `git diff --check` e fronteiras de camada conferidos. Nenhum commit/push.

## D-P3-09 — Contador secundário aprovado, 28/11/2026

- Quantidade total do grupo: u32 little-endian, 4 B, 1…2³²−1, sem wrap. Entrada K+10 B; máximos físicos em B4096: 227 para K4, 185 para K8. Não é preenchimento nem medição. Formato dos nós/folhas decidido; bloco1 segue item separado.
- Site de P2 confirma LE nos controles e explica BE nas chaves. Não foi encontrada justificativa comparativa para LE ou ganho nativo; não atribuir isso a Guilherme. Livro fundamenta os grupos externos, não endianness/contador.
- Documentação e plano atualizados; código, testes e raw da entrega parcial não alterados. Novas alterações ficam somente na árvore de trabalho, sem stage/commit. Commit da implementação anterior fica a cargo de Gabriel.

## Sincronização do mapa Notion — 28/11/2026

- Após D-P3-09, formato dos nós/folhas e grupos secundários passaram de Parcial para Aprovada. O item de formato indica Base disponível (componentes isolados), não árvore completa. Removidas pendências de largura também do item de grupos maiores que uma página.
- Metadados: raiz, altura e primeira folha (Bloco1) continuam Pendentes no grupo4; corpo desse registro foi alinhado à convenção de localização já aceita. Nenhuma decisão nova de metadados tomada. Próxima prioridade proposta: L02.

## D-P3-10 — Conteúdo dos metadados aprovado, 28/11/2026

- Bloco1: formato/perfil/chave, raiz/altura/primeira folha, contagens de páginas e entradas; extras de auxiliares/referências só no secundário. Prefixo lógico comum; não copiar esquema inteiro nem descritor P1.
- Justificativa separa livros (catálogo, raiz, balanceamento e folhas), inspiração P2 (meta por arquivo/identificação/conferência) e necessidade local (resumos/atalhos para ocupação e acesso). Contagens persistidas têm custo de coerência; não são exigência dos livros.
- L02 Parcial: detalhes binários, literal de identificação/versão, representação de vazio e validação concreta ainda abertos. Sem implementação, novo teste de execução, stage ou commit desta decisão.
- Notion: item de metadados passou de Pendente a Parcial, com conteúdo lógico D10 aprovado e pendências físicas explícitas; Notas preservadas.
- Revisão independente documental sem achados materiais: conferiu P1/P2, páginas locais do enunciado/SKS/E&N e limites das inferências. Links relativos e git diff --check passaram; sem execução de testes porque só houve documentação.

## Complemento binário de D-P3-10 — 28/11/2026

- Gabriel aprovou a recomendação32/40 B, BPT1, u8/u16/u32 LE, códigos privados e vazio sem folha. L02 fechada como decisão; implementação continua pendente, sem alegar integração pronta.
- Catálogo confirmado sem os códigos novos: OrgSpec/IndexSpec/bool e Field.ftype, persistido como texto pelo catálogo. Traduzir para profile1/2/3 e key_type1…5 em P3; sem alteração em P2/contracts.
- Vazio não significa zerar tudo nem ler bloco0: manter identificação/configuração e zerar apenas referências estruturais/altura/contagens. A carga criará os nós depois; falhas/publicação seguem L04.
- Plano e Notion devem refletir Aprovada para metadados, Não implementada para seu código. Documentação apenas; sem stage/commit nesta etapa.
- Notion atualizado: metadados Aprovada, implementação Não implementada, pendências L03–L05 separadas. Notas preservadas.
- Conferidos offsets/struct32/40 e bytes de um exemplo vazio em script isolado; revisão independente corrigiu duas ambiguidades documentais, sem bloqueadores. Código não alterado; suíte de execução não repetida para esta documentação.

## Auditoria completa do mapa Notion — 28/11/2026

- Consultados os23 itens; corrigidos15 registros, propriedades e corpo, preservando Notas, nomes, ordem e grupos.
- Passaram a Aprovada: Árvore vazia ou com uma folha (D10), Reconhecer cada tipo de página (D06/D08/D10) e Fan-out e capacidade quanto aos critérios/máximos (D06/D07/D09). Capacidade variável depende dos bytes reais; não confundir regra definida com fator de blocagem medido.
- Removidas falsas pendências de layout, desempate, metadados e separadores já definidos; implementação parcial refletida como Base disponível onde há helpers testados.
- Permanecem abertas ocupação/preenchimento, memória/áreas/construção e comportamento/integração L03–L05. Estatísticas públicas/acessos e casos de incompatibilidade não foram fechados por inferência. Nenhuma aprovação da proposta recente de ocupação.
- Referência cruzada adicionada a D10 para evitar atualizar só o item principal de metadados na próxima sincronização. Nenhum código/raw/teste alterado, sem stage/commit.

## D-P3-11 — Carga densa e último par, 28/11/2026

- Gabriel aprovou enchimento local, correção só do último par e mínimo conservador; pediu prova e base nos livros. D11 registra fontes e separa a adaptação variável da garantia clássica fixa.
- Internos minceil(F/2), folhas secundárias minceil(C_s/2); corrigir último par por contagem quase igual. Raiz exceção. Primárias C_g pela entrada máxima+slot, mínimoceil(C_g/2), mover só m−r registros; C_g não limita máximo real nem é bfr medido. Auxiliares sem mínimo de nó.
- L03 fechada como decisão, implementação pendente. L04/L05 continuam abertos. Construir pais depois das correções, preservar IDs e não publicar RIDs antes da posição final.
- Plano atualizado; nenhuma implementação/teste de produção ou contrato de colega alterado. Sem stage/commit automático.
- Duas revisões independentes conferiram prova/fontes sem defeito material. Resumos antigos de pendência e invariantes de compactação alinhados ao ajuste de cauda antes da publicação.
- Validação matemática isolada de233.456 sequências de pesos e caudas fixas C1…512: encaixe, ordem e mínimos preservados. Não é teste de um builder de produção; nenhum código/teste de execução foi criado.
- Notion: ocupação/preenchimento passou a Aprovada, implementação Não implementada; sete itens relacionados sincronizados em propriedades/corpo, sem alterar Notas. L04/L05 continuam abertos.

## D-P3-12 — Construção por níveis e recursos, 28/11/2026

- Gabriel aprovou releitura das páginas concluídas para obter mínimos: menos formatos/estruturas a revisar, com custo adicional de preparação. Base bottom-up SKS14.4.4/E&N17.6.2; política de releitura/recursos é escolha local.
- L04 fechada como decisão: fluxo sem coleção global em P3, níveis internos contíguos conferidos, folhas por next, mínimo interno via child0 até folha; correção D11 antes do próximo nível; áreas e dois pins próprios; sem prefetch automático.
- Falha ordinária em carga iniciada vazia: liberar e recriar apenas arquivo próprio vazio; se limpeza falhar, invalidar objeto/informar falhas. Sem atomicidade de catálogo/múltiplos índices/crash. L05 permanece aberta.
- Código continua parcial: nenhum builder/create/open público novo, contrato/teste/raw alterado; sem stage/commit. A ordenação upstream de P2 continua materializando entrada em RAM.
- Verificação documental: revisão independente de recursos sem achados materiais; revisão de fontes detectou meta primária DATA divergindo da arquitetura. Corrigida para INDEX, preservando contrato comum; fontes bottom-up e escolhas locais conferidas. Links locais e diff verificados; sem novos testes de execução porque esta entrega altera só documentação.

## Segunda implementação parcial D09–D12 — 28/11/2026

- Formatos/ciclo de vida/bulk/scan e grupos implementados conforme plano §9. Consulta pública/stats/altura estimada ainda L05; PR deve permanecer rascunho.
- Testes P3:67 passaram, incluindo estresse seed120926; revisão independente por dois revisores. Defeito de abertura compartilhada reproduzido com teste que falhava e corrigido; agora tentativa incompatível preserva objeto original.
- Verificações de camadas e git diff --check sem violações nos componentes P3; rawv1 intocado, rawv2 preserva primeira geração antes da correção.
- Suíte ampla executada durante esta etapa:772 passaram,3 falharam,1 ignorado,57 desmarcados (sem stress). Falhas: integração real B+ agora para em stats L05, e dois testes de relatório já limitados pelo formato histórico dos cartões P3. Rodada completa incluindo estresse foi interrompida sem resultado conclusivo; não declarar suíte verde.
- Main remoto avançou para d1e450c, com P5; incorporar à branch antes do PR e validar novamente os consumidores. Não considerar raw/listas de testes como prova de que seleção/junção B+ já funcionam.
- Após integrar main/P5:86 testes P3 + integração P5 passaram (inclui estresses selecionados). Os testes P5 desse conjunto não provam acesso B+ pelo monitor. rawv2 executado isoladamente reproduz fid fechado; versão atual preserva objeto/2 registros/pins0. Evidência em stress.md.

## Validação na base atual e bloqueios técnicos — 28/11/2026

- PR#113 em rascunho; nenhuma issue encerrada. Código completo desta etapa em4371fc4, evidências2fbaff0, D12 isolada emc2684c4; main/P5 incorporado por2c01c0c.
- Rodada atual sem estresse global:880 passaram,3 falharam,1 ignorado,59 desmarcados em184,17s. Falhas: acesso real B+ ainda depende stats; parser dos títulos antigos P3 impede dois testes do relatório. Não são testes enfraquecidos ou ocultados.
- Bloqueios de execução confirmados: stats impede Catalog.analyze/carga física; read_ordered usa range(None,None), não scan; igualdade/faixas/fetch públicos ainda L05. Auxiliares e metadados não precisam outro layout para essas APIs.
- Alinhamentos separados: fetch_cost P4 ainda presume altura em BTREE apesar do RID físico; custos SMJ devem acompanhar percurso final. Bancada ainda pede incremental/fill0.9/outros B; relatório ainda usa escolhas do guia antigo. Não implementar manutenção dinâmica para satisfazer critérios obsoletos.
- Próxima prioridade: estatísticas e APIs de leitura existentes, sem interface geral nova. O PR atual não libera a matriz B+.

## D-P3-13 — Estatísticas estruturais aprovadas, 28/11/2026

- Sete chaves existentes mapeadas às contagens D10/P1; records primário=registros, secundário=chaves distintas; overflow_blocks secundário=n_aux_pages. Complementos internal_blocks/references/level_i_blocks para conferência/relatório, não consumidos pelos algoritmos atuais P4/P5. Sem novo layout persistente.
- Níveis derivados de folhas reais e F pela construção D11/D12; conferir contra percurso independente nos testes, sem contar auditoria na janela experimental. stats deve ter zero I/O/requests após objeto aberto, inclusive buffer limpo.
- L05 parcialmente fechada: a escolha de stats acabou; falta implementar/testar e provar analyze/catálogo, depois APIs de leitura. Não encerrar issue por decisão documental.
- Branch p3/44-btree-bulk-loading e PR#113 aberto preservados. Nenhuma alteração de contratos, código P1/P2/P4/P5/P6 ou implementação de stats; documentação local sem stage/commit/push.
- Validação documental: referências relativas e diff sem erros; exemplos de níveis0/1/1000 folhas com F341 e342 folhas com F11 conferidos em cálculo isolado. Não é teste de implementação de stats, que permanece stub. Revisão independente de compatibilidade confirmou chaves/casos consumidos e ausência de dependência dos complementos.
- Segunda revisão independente confirmou a recorrência contra percursos reais antes/depois de reabrir, nos três perfis, incluindo auxiliares intercaladas;6 testes existentes selecionados passaram. Nenhum defeito material nas duas revisões. Não comprova stats público implementado.

## D13 implementada na branch — 28/11/2026

- Commit documental89b778d separado. _TreeStorage.stats implementa campos D13 e coerência, sem leitura/pin/requests; wrappers de primária/secundária utilizam-no.
-80 testes P3 passaram (inclui os67 anteriores e13 casos novos de stats). Testes independentes contam nós por ponteiros e RIDs por slots auxiliares, comparando também após reabrir. Catálogo cria/carrega/analyze/cria secundário/fecha/reabre em ambos os primários, com NULL excluído do índice.
- Primeiro bloqueio de Catalog.analyze removido. Ainda falta leitura pública e merge; não anunciar matriz/joins B+ prontos por este marco.

## Validação ampliada de D13 — 28/11/2026

-82 testes P3 passaram em3,64s. Multinível antes/depois de reabrir nos três perfis; secundário com450 chaves/900 RIDs/24 folhas/3 auxiliares. Revisão independente sem defeito funcional, lacuna de cobertura resolvida.
- Consultas públicas ainda pendentes nesta etapa; não anunciar integração de seleção/junção concluída.

## Entrega de leituras D14 — 28/11/2026

- search/range/fetch públicos implementados e testados, inclusive10000 registros/100 chaves, codecs com acentos, limites, tipos/NaN, RIDs inválidos, cursores interrompidos, erros e reabertura. P3 usa P1/P2 reais; test_p3_monitor integra seleções e os três joins contra SQLite.
- Revisores independentes de corretude e I/O/recursos sem defeito funcional confirmado; lacuna de cobertura secundária multinível resolvida. Versões brutas corev4/filev3/indexv3 preservadas sem edição.
- Verificação final:922 passaram,2 falharam,1 ignorado,59 desmarcados em143,82s sem estresse global; estresse próprio P3 passou separadamente. Não foram executados matriz experimental final, estresse global completo ou merge.
- Issues#114/#115 criadas por pedido expresso de Gabriel e atribuídas a P6; reportam bulk-only e4096 B. Não foram editadas/fechadas issues antigas. #49/#53 e outras só podem fechar após adequar critérios dinâmicos; #51 ainda depende expected_height e#63 de fechamento/post-mortem/relatório.


## Correção documental e conferência do item14 — 29/11/2026

- Relatório capítulo2 substitui hipóteses históricas de ID8/fill90%/split-fusão por D01–D14; índice gerado agora lista73 cartões.16 testes do relatório passaram e1 foi ignorado (PDF opcional). Texto distingue seleção contra referência Python de joins contra SQLite e exige fechamento explícito dos cursores.
- test_btree_input_limits.py:7 casos passaram, incluindo limites exatos/+1 de registro/separador/entrada secundária, recusa sem arquivo/I/O e preservação dos dados fonte. Sem alteração no código de produção. Item14 não precisa nova decisão; fontes D06/D07/D09/D10/D14 e P2 já definem as políticas.
- Dois revisores independentes conferiram relatório e novos testes. Ajustadas duas precisões documentais e ampliadas fronteiras, sem defeito funcional encontrado. Segunda revisão confirmou7 testes de limites.
- Rodada ampla coletada com os4 primeiros casos de limites:928 passaram,1 ignorado,59 desmarcados. Após ampliar para7 casos, o conjunto limites+relatório teve23 acertos/1 ignorado. Não somar as rodadas, pois há sobreposição. Sem rodada experimental final ou estresse global completo nesta etapa.
- Alterações desta etapa NÃO commitadas, conforme pedido de Gabriel; PR113 remoto ainda corresponde a eaa2411. Depois do commit/push, atualizar descrição do PR com eliminação das duas falhas de relatório. Nenhuma mudança em contratos/Table/catálogo/bench/report.py ou estimadores dos colegas.
- D15 não criada como cartão novo nesta etapa: a política de proteção foi acordada e encaminhada a P2 em#116, preservando a separação entre decisão no mapa e implementação pendente. Rever registro técnico quando a integração real de P2 estiver disponível, sem alegar correção já feita.


## Organização dos guias — 29/11/2026

- Guia ativo padronizado em docs/implementacao/P3_arvore_bplus.md, anteriormente P3_PLANO_ATUAL.md. Conteúdo vigente preservado, com título/navegação ajustados.
- Guia antigo movido integralmente para docs/historico/P3_arvore_bplus.md; conteúdo byte a byte preservado na movimentação, inclusive aviso de superação. Links relativos para decisões continuam válidos pela mesma profundidade.
- Referências ativas em decisões/código atualizadas. Menções históricas nos prompts e snapshots raw permanecem com os nomes originais. Não modificar raw para acompanhar renomeações.

## 01/12/2026 — Complemento visual/textual dos slides

- Slides5/8/14/17/18/21 ajustados conforme a lista aprovada por Gabriel/P2; demais32páginas preservadas, incluindo resultados revistos anteriormente.
- Slide17 usa o texto fornecido e desenho mais compacto; slide18 mantém os quatro tópicos fornecidos, incluindo releitura de filhos e limite de duas páginas fixadas por P3. Nenhuma nova decisão técnica.
- PDFs e PPTX locais sincronizados para revisão de Gabriel. Sem commit/push.
