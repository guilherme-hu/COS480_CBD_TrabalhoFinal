# Post-mortem — P3 (Gabriel Schmitz Corrêa Rizawinsk)

29/11/2026. Rascunho ampliado para revisão de Gabriel. A versão resumida está
preservada no commit 46ee64d; as evidências de implementação e validação aqui
citadas chegam a 9d0223b. Este documento não contém a rodada final de desempenho.

## O que foi construído

P3 implementa três usos da B+: organização primária UNIQUE, organização primária
NOT UNIQUE e índice secundário NOT UNIQUE. Oferece construção por bulk loading,
persistência, consultas e estatísticas, reutilizando o codec e as páginas de P2
e acessando os blocos pelo buffer de P1.

Gabriel escolheu preparar os dados por carga em massa e manter as árvores somente
para leitura depois dela. Isso reduziu os mecanismos a implementar e revisar para
SELECT/JOIN. A ausência de manutenção dinâmica é uma limitação adicional aprovada:
bulk loading, por si só, não obriga uma árvore a ser somente leitura.

A escolha está explicitada em D-P3-01; D-P3-11 define os mínimos/ajuste da carga e
D-P3-12 constrói os níveis. O [capítulo de opções](../../docs/relatorio/02_opcoes_de_projeto.md)
confronta esse recorte com §§3.4.3 e 7.1: verificamos ocupação, encadeamento e
multinível, mas não implementamos split/redistribuição/fusão de manutenção.
Bulk loading e leitura posterior são escolhas distintas. Essa restrição não é
classificada aqui como bug de uma rotina de inserção nem como dispensa expressa
de tudo que o enunciado menciona sobre manutenção.

Os formatos e alternativas estão em [D-P3-01 a D-P3-14](../../docs/decisoes/P3.md).
O [guia atual, §14](../../docs/implementacao/P3_arvore_bplus.md) reúne os critérios
de validação. O guia antigo foi arquivado porque suas propostas não representavam
automaticamente as escolhas atuais do grupo.

## Prompts-chave e código bruto devolvido

Pedidos resumidos, não transcrições literais; o registro está em [prompts.md](prompts.md):

1. **Implementar gradualmente as decisões aprovadas, deixando lacunas explícitas.**
   A primeira entrega é preservada em [core v1](raw/btree_core_v1.py) e
   [nós v1](raw/btree_node_v1.py). Esses componentes parciais não devem ser
   apresentados como uma árvore completa.
2. **Implementar persistência e construção D09–D12 usando P1/P2 reais.**
   [Core v2](raw/btree_core_v2.py), [primária v2](raw/btree_file_v2.py) e
   [secundário v2](raw/btree_index_v2.py) guardam a geração anterior à correção
   do descritor compartilhado.
3. **Completar estatísticas e depois as leituras, com testes reais.**
   [Core v3](raw/btree_core_v3.py) registra stats; [core v4](raw/btree_core_v4.py),
   [primária v3](raw/btree_file_v3.py) e [secundário v3](raw/btree_index_v3.py)
   registram a etapa de consultas públicas.

Os snapshots permanecem intactos. São evidência do processo, não módulos usados
pelo produto nem versões equivalentes em funcionalidade.

## Defeitos que a IA cometeu

A versão curta reunia apenas dois exemplos. A revisão do histórico permite
descrever outros episódios relevantes sem chamá-los todos de bugs da árvore.

**Como ler as tabelas:** regressão é o teste que protege contra a volta do
problema; oráculo é uma referência independente para conferir o resultado;
pin é uma página mantida fixada no buffer durante seu uso.

O registro abaixo contém um bug funcional reproduzido, um erro de planejamento
corrigido antes da implementação e problemas de testes, documentação e execução.
Incluímos também problemas dos artefatos compartilhados usados na entrega; não
os atribuímos todos ao código ou ao autor de P3. A contagem de linhas não mede
qualidade nem prova ausência de outros bugs. Os detalhes cronológicos estão em [review.md](review.md).

### Código e planejamento técnico

| ID / problema | Categoria e consequência | Como foi achado | Correção | Verificação |
| --- | --- | --- | --- | --- |
| **PM01 — Abertura rejeitada fechava outro objeto válido.** P1 podia devolver o mesmo descritor para um arquivo já aberto; o tratamento de erro de P3 o fechava. | Bug funcional de ciclo de vida: a primeira árvore deixava de funcionar após uma segunda abertura incompatível. | Dois revisores reproduziram UNIQUE aberto → tentativa NOT UNIQUE → arquivo válido fechado. Registro de 28/11, “abertura rejeitada fecha objeto válido”. | Verificar se o arquivo já estava aberto e não fechar o descritor pré-existente na tentativa rejeitada; conferir também se o objeto ainda está aberto ao utilizá-lo. | `test_rejected_open_preserves_existing_valid_tree` e comparação de 100 ciclos abaixo. |
| **PM02 — Rascunho da construção atribuía metadados primários à área DATA.** A convenção comum já determinava INDEX para metadados e internos. | Erro de projeto/documentação: usar outra área para um bloco residente poderia provocar ValueError em P1. Não foi um bug executado no produto. | Revisor confrontou D12/plano com a arquitetura §3.3 antes da implementação. | Metadados e internos em INDEX; folhas primárias em DATA. | Conferência do cartão D12 e da arquitetura. Não alegamos um teste que falhou com esse erro de planejamento. |

### Testes e expectativas que estavam errados ou incompletos

| ID / problema | Categoria e consequência | Como foi achado | Correção | Verificação |
| --- | --- | --- | --- | --- |
| **PM03 — Internos cheios não eram realmente consultados; bytes independentes só cobriam chave de 4 B.** | Cobertura: uma falha com muitos separadores ou com larguras de 8/12 B poderia passar. Um teste que escreve e lê pelo mesmo codec também pode esconder erro simétrico. | Revisão independente da primeira implementação parcial, 28/11. | Consultar nós cheios contra bisect_right e montar bytes literais independentes para 8/12 B. | `test_full_internal_page_and_overflow_does_not_modify` e `test_wide_internal_layout_has_independent_literal_boundaries`. Uma mutação que devolvia filho 0 quando havia mais de dois separadores foi detectada; não era o algoritmo de produção. |
| **PM04 — Faltavam provas permanentes de multinível/reabertura nos três perfis.** O secundário de stats tinha no máximo três chaves, sem internos. | Cobertura, não bug funcional demonstrado. Estatísticas e leituras podiam passar sem exercitar uma árvore secundária profunda. | Revisões de D13/D14, 28/11. O experimento independente de leitura passou, mas ainda faltava incorporá-lo à suíte. | Inventário por ponteiros/slots, reabertura primária e secundária, faixas públicas e custo frio multinível. | `test_stats_multilevel_counts_real_nodes`, `test_secondary_stats_multilevel_and_reopen` e `test_secondary_multilevel_public_ranges_reopen`. |
| **PM05 — Teste exigia pico exatamente 2 pins num caso que usava legitimamente apenas 1.** | Expectativa incorreta: o teste não forçava a correção do último par que pretendia observar. | Com 350 folhas/F11, as caudas 9 e 10 já respeitavam o mínimo; a execução falhou só na expectativa do teste. | Usar 342 folhas, produzindo cauda 11/1 e reparo 6/6; manter limite de até dois pins e comprovar que o caminho de reparo foi executado. | `test_deep_tree_minima_tail_repair_and_two_pins`. |
| **PM06 — Busca NOT UNIQUE esperava 5 leituras, mas precisava de 6 naquele cenário.** | Erro no cálculo do teste, não nos registros retornados. Faltava contar a folha predecessora visitada pela descida com ID0. | Medição fria em D14: resposta correta, asserção de custo falhando. | Explicitar 3 internos + predecessora + folha de resposta + sucessora. Manter a asserção de I/O. | `test_primary_deep_cold_costs`. Esse número não é uma fórmula universal para toda busca NOT UNIQUE. |
| **PM07 — Limites de chave/entrada não tinham todos os casos de fronteira exata e + 1.** | Cobertura: recusar uma entrada claramente grande não prova aceitar o máximo nem recusar o primeiro byte excedente. | Revisão de limites, 29/11. | Acrescentar fronteiras do separador primário nos dois perfis e da entrada secundária, verificando também ausência de efeitos indevidos. | `test_primary_separator_exact_boundary_and_one_extra_byte` e `test_secondary_entry_exact_boundary_and_one_extra_byte`. |

### Documentação e processo

| ID / problema | Categoria e consequência | Como foi achado | Correção | Verificação |
| --- | --- | --- | --- | --- |
| **PM08 — Cartões de P3 não seguiam o formato reconhecido pelo gerador do relatório.** Usavam título de nível 2 e um status não reconhecido. | Integração documental: a presença do arquivo não garantia sua aceitação pelo parser. | Dois testes de relatório falharam; o formato incompatível também foi confirmado no commit anterior. | Normalizar títulos para `### D-P3-NN` e status reconhecido, preservando as escolhas. | Teste sintético do parser, geração do índice e conferência de inclusão dos cartões reais de P3. `test_decision_cards_read_status_and_reject_malformed`, sozinho, não prova essa inclusão. |
| **PM09 — Relatório continuava descrevendo o plano antigo e cartões como pendentes.** Incluía ocupação de 90%, fórmula de fan-out com parcela de 8 B e manutenção dinâmica. | Documentação do produto divergente do código/decisões atuais. Não prova que essas propostas chegaram a ser implementadas em P3. | Revisão D14/fechamento; capítulo antigo também pode ser conferido no commit eaa2411. | Alinhar o capítulo 2 a D01–D14 e regenerar o índice dos cartões. | `test_every_decision_card_is_justified_in_the_design_chapter` e `test_generated_parts_are_up_to_date`. |
| **PM10 — Texto era impreciso sobre fechamento de cursores e referência dos testes.** | Documentação: abandonar uma iteração não substitui fechar explicitamente o cursor; seleções novas usavam referência Python, enquanto joins usavam SQLite. | Revisão independente do relatório, 29/11. | Explicitar fechamento e identificar o oráculo efetivamente usado. Não alterar os testes para fazer a descrição parecer correta. | Leitura cruzada do relatório com `test_p3_monitor.py` e testes de abandono/erro em `test_btree_reads.py`. |
| **PM11 — Resumos e material de estudo mantinham decisões aprovadas como pendentes.** | Sincronização documental: explicações de desempate, bytes, capacidades e metadados ficaram contraditórias ao longo das etapas. | Revisões D03/D05/D06/D09/D10/D11. Agrupadas aqui para não contar cada atualização como defeito diferente. | Atualizar os resumos e distinguir escolha aprovada, implementação e integração; preservar o histórico das etapas. | Comparação com [cartões atuais](../../docs/decisoes/P3.md), guia e estudo. Não é caso de teste funcional. |
| **PM12 — Primeira rodada de validação no Windows foi executada sem UTF-8 explícito.** | Processo/ambiente: leituras de documentos em cp1252 produziram oito falhas que não eram bugs da B+. | Rodada com 8 falhas/930 acertos; erros de codificação e conteúdo documental. | Reexecutar com `python -X utf8`, sem modificar os testes dos colegas. | Rodada seguinte: 949 passaram/1 ignorado, incluindo 11 casos novos e antes da retirada do teste de stub; rodada final descrita abaixo. |

PM02 e PM08–PM11 mostram por que revisão de IA não se limita a código Python.
Um projeto pode executar corretamente e ainda justificar escolhas ou descrever
suas provas de forma errada. PM03/PM04/PM07 registram lacunas de cobertura;
não inventam defeitos que os testes ampliados não encontraram.

## Refatorações e por quê

1. **Posse do descritor.** Corrigir PM01 preservou o objeto válido quando outra
   abertura era rejeitada. A solução usa serviços públicos de P1.
2. **Provas mais independentes.** A auditoria estrutural passou a descobrir
   folhas por next e profundidade pelos filhos, antes de comparar com a altura
   gravada. Testes também passaram a usar bytes e resultados externos ao codec.
3. **Retirada de uma falsa pendência.** `expected_height` só lançava
   NotImplementedError e não tinha consumidores. Foi removido conforme o escopo
   atualizado da #51; a altura real continua disponível. Nenhuma previsão por
   número de registros/fill foi inventada para ocupar seu lugar.
4. **Integração documental.** Cartões e capítulo do relatório passaram a
   descrever a mesma implementação, preservando o guia antigo como histórico.

Reutilizar SlottedPage/RecordCodec e escolher bulk-only foram decisões de projeto,
não correções de bugs. Da mesma forma, preferir ID de 4 B a uma proposta de8 B não
torna todo contador de 8 B incorreto: a largura precisa ser justificada pelo caso.

## Evidência: ingênuo × refatorado

### Mesmo cenário, código bruto e corrigido

Arquivo com 3.000 registros, B = 4096 e dois frames por área. Até 100 ciclos de abertura
incompatível, scan do objeto válido e fechamento/reabertura correta:

| Versão | Ciclos completos | Resultado | Pins finais |
| --- | ---: | --- | ---: |
| Bruta v2 | 0 | Primeira abertura incompatível fecha o arquivo válido | 0 |
| Corrigida | 100 | Os 3.000 registros permanecem íntegros a cada ciclo | 0 |

`test_raw_v2_vs_current_rejected_open_stress` carrega os snapshots isoladamente,
restaura os módulos e confere seus hashes. Os arquivos brutos não são alterados.
A melhora é de corretude/robustez, sem ganho de tempo ou ocupação alegado.

### Estresse da implementação atual

Seed 29005157; 12.000 registros por perfil, CHAR(200)/INT/VARCHAR(700), B = 4096 e dois
frames por área. Nos casos NOT UNIQUE há 5.000 registros com a mesma chave.

| Perfil | Registros/RIDs | Folhas | Internos | Altura |
| --- | ---: | ---: | ---: | ---: |
| Primária UNIQUE | 12.000 registros | 1.785 | 91 | 4 |
| Primária NOT UNIQUE | 12.000 registros | 1.805 | 97 | 4 |
| Secundária NOT UNIQUE | 12.000 RIDs | 111 | 7 | 3 |

Antes/depois de reabrir: comparar registros completos, multiplicidades, ordem,
RIDs/fetch, buscas, faixas, mínimos e separadores. O secundário aponta para heap
real e seu grupo de 5.000 RIDs atravessa auxiliares. Os oráculos podem materializar
dados nos testes; isso não é medição do consumo de memória do operador.

Comandos e resultados em [stress.md](stress.md). Validação de 9d0223b:
**948 passaram/1 ignorado/63 desmarcados** na suíte sem estresse global;
**136 passaram** em P3/integração com estresse próprio. Há sobreposição; não somar.
Este levantamento documental não executou nova suíte nem descobriu novo bug de código.

## Estimado × medido

Objetos abertos e cache frio. Carga, abertura/leitura dos metadados, flush da
preparação e auditoria ficam fora da janela. Os cenários abaixo verificam zero
escritas e liberação das páginas.

| Cenário controlado | Cálculo esperado | Leituras medidas |
| --- | --- | ---: |
| Busca UNIQUE, altura 4 | 3 internos + 1 folha | 4 |
| Busca NOT UNIQUE de PM06 | 3 internos + 3 folhas visitadas | 6 |
| Fetch primário por RID | Acesso físico a 1 folha | 1 |
| Faixa de seis respostas em folhas distintas, UNIQUE | 3 internos + 6 folhas | 9 |
| Mesmo caso NOT UNIQUE | 3 internos + 8 folhas, incluindo fronteiras | 11 |
| Scan de 442 folhas | first_leaf dispensa descida | 442 |
| Secundário multinível, grupo pequeno | 2 internos + 1 folha + 1 auxiliar | 4 |
| Secundário com 1.000 RIDs de uma chave | 1 folha + 3 auxiliares | 4 |

São custos dos cenários de teste, não conclusões da rodada final. Na auxiliar,
cabeçalho de 10 B e RID de 6 B + slot de 4 B permitem 408 referências por bloco de 4096 B; 1.000 referências
ocupam três páginas. Buscar RIDs no índice e buscar os registros na primária são
operações distintas: no teste do heap, um fetch frio adicional mede 1 leitura.

## Decisões que mudaríamos hoje

As propostas abaixo são reflexões para Gabriel revisar, sem aprovar novo formato:

- Conferiríamos o PDF atual e as interfaces antes de gerar um guia detalhado.
  O plano anterior mantinha manutenção, bytes e ocupação que não eram decisões
  revisadas de P3. Os questionamentos de Gabriel impediram que virassem requisitos
  automaticamente.
- Exercitaríamos mais cedo uma tabela real pelo catálogo/monitor, além dos
  componentes isolados, para expor pendências de integração e do relatório.
- Definiríamos os casos de teste antes de tomar testes verdes como evidência
  suficiente: nó cheio, fronteira exata/+1, secundário multinível e reabertura.

Isso não exige voltar atrás em bulk-only, ID/RID ou layouts aprovados.

## Lições sobre usar IA nesta parte

- **A IA pode errar na expectativa do teste.** PM05/PM06 exigiram corrigir o
  raciocínio do teste, com explicação, sem esconder uma falha da implementação.
- **Uma suíte verde depende do que foi exercitado.** A mutação de PM03 mostrou
  uma falha que a cobertura inicial poderia deixar passar.
- **Documentação também precisa de revisão.** Cartões, guia, código e relatório
  precisam concordar; um texto convincente não comprova implementação.
- **Categorias importam.** Decisões, bugs funcionais, lacunas e incidentes de
  execução têm consequências diferentes e não devem inflar uma mesma contagem.
- **Revisão independente ajuda, mas não garante ausência de bugs.** Cada achado
  foi confrontado com evidência; ausência de falha reproduzida não é garantia geral.

## Pendências e limites

- Integrar a validação do PR #119 e o fechamento de P3; verificar o main final.
- Alinhar documentação da arquitetura que ainda menciona `expected_height`.
- Conferir com P4/P5 estimadores de fetch/scan: PM06 é erro de expectativa de
  um teste nosso; cobrar altura no fetch físico é uma pendência do consumidor.
  Não atribuímos o código dos colegas como bug da implementação P3.
- A omissão dessa necessidade no cartão D04 foi corrigida documentalmente,
  mas isso não significa que o estimador externo já mudou.
- Incorporar e interpretar a rodada oficial de P6. Os ensaios reduzidos não
  substituem dados representativos nem a análise final.
- Sem promessa de crash recovery, concorrência arbitrária ou injeção de falhas
  em cada fase da construção. Não foi concluído o estresse global de todos os módulos.

A organização segue [AGENTS §9.2](../../AGENTS.md) e a finalidade do enunciado
§7.2.3. A [P1](../P1/post_mortem.md) serviu de referência para registrar problema,
detecção, correção e prova. A quantidade de linhas do documento da P1 não é uma meta.
