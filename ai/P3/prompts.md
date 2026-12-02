# Pedidos e uso de IA — P3

## 29/11/2026 — Codex: distinguir exclusão deliberada de pendência no relatório

Gabriel esclareceu que o relatório único do grupo será consolidado depois e
pediu que os documentos atuais registrem §§3.4.3/7.1 como itens considerados
na escolha estática, sem apresentá-los como esquecimento ou backlog de P3.
Reforçada essa classificação em D01/guia/capítulo2. A pasta docs/relatorio já
contém fontes do relatório coletivo, não um PDF final nem relatório separado P3.
Mantida a distinção entre justificativa técnica e dispensa expressa no PDF.

## 29/11/2026 — Codex: justificar split/redistribuição/fusão fora da manutenção oferecida

Gabriel pediu identificar a decisão que exclui manutenção e tornar explícita a
justificativa nos artefatos entregues, após objeção de P6 sobre §§3.4.3/7.1.
Conferidos PDF e D01/D11/D12; reforçada a distinção entre escolha de construção
e limitação posterior de leitura. Seção de aplicabilidade criada no relatório,
com referências no cartão/guia/post-mortem. Não escrever instruções para ignorar
o enunciado nem afirmar uma dispensa não expressa nele. Sem alteração de código,
requisitos originais, decisões novas ou aceite atribuído ao professor.

## 29/11/2026 — Codex: ampliar o post-mortem com o histórico real

Gabriel pediu um documento mais detalhado para a entrega final, usando P1/Vivian
como referência, mantendo clareza e sem criar falhas para igualar uma contagem.
A versão curta está preservada em46ee64d. Conferidos review/stress/prompts,
testes e trechos históricos do relatório; ampliada a tabela com categorias
explícitas para código, planejamento, testes, documentação e execução.
Decisões legítimas e limites de escopo não foram classificados como bugs.
Revisor independente somente leitura conferiu a seleção de episódios e foi
chamado a revisar a redação ampliada. Sem nova suíte, alteração de código ou raw,
commit, push ou publicação de PR.

## 29/11/2026 — Codex: post-mortem conciso de P3

Gabriel autorizou escrever um post-mortem curto, compreensível e explicado na
conversa, para avançar no fechamento63. Documento baseado em prompts/raw/review/
stress/testes existentes; não inventar defeitos, opiniões pessoais ou ganhos de
desempenho. Criado rascunho em p3/63-fechamento sobre9d0223b; revisão independente
somente leitura confirmou evidências e pediu pequenas correções de clareza.
Sem código novo, commit, push ou publicação. Registro restrito ao trabalho técnico
do post-mortem; organização privada no Notion não é registrada no repositório.

## 29/11/2026 — Codex: conclusão51/56/57

Gabriel atualizou as três issues para o escopo bulk-only e autorizou criar branch
do main atualizado e executar os critérios: auditoria dos três perfis, custos
frios, estresse e comparação reproduzível raw×corrigido. Registrar somente ganhos
comprovados. Inclui retirar expected_height sem consumidores e seu teste de
lacuna, conforme51; não criar uma previsão genérica artificial.

Branch p3/51-validacao-bulk-custos-estresse sobre03ef9ef. Não reutilizar a branch
experimental integrada nem publicar suas mesclagens. Sem autorização nova de push,
PR, fechamento de issues ou alteração de código P1/P2/P4/P5/P6. Nenhuma atualização
privada de Notion nesta sessão. Snapshots/raw intocados.

Testes de estrutura0/1/1600, custos com preparação fora da janela, estresse12000
por perfil e100 ciclos rawv2×atual. Nenhum layout alterado. Guia §14 e registros
técnicos atualizados; revisores independentes somente leitura.

## 28/11/2026 — Codex

- **Pedido de Gabriel:** conferir suas issues, criar uma branch para o trabalho de P3 e registrar em `docs/decisoes/P3.md` a escolha de construir B+ exclusivamente por bulk loading. Usar resumo inicial e cartões no padrão do grupo; separar premissas de P1/P2 e detalhes ainda pendentes. Não abrir PR somente para a documentação; branch também destinada à implementação posterior.
- **Contexto da escolha:** debate nesta conversa sobre carga estática de SELECT/JOIN, alternativas de manutenção, trechos do PDF e SKS/E&N. O pedido atual confirma o registro da escolha; não delega ao agente as demais decisões do layout.
- **Atuação:** criação de `p3/44-btree-bulk-loading`, registro D-P3-01 e premissas herdadas; aviso no guia P3; nenhuma implementação de árvore nem alteração dos contratos/código dos colegas.
- **Limite do registro:** este é o primeiro pedido registrado nesta pasta; não é um log integral retroativo de toda a conversa anterior. Nenhum código bruto foi gerado nesta sessão.

## 28/11/2026 — Codex — chave simples (§3.4.1)

- **Pedido de Gabriel:** após debater chave simples/composta, registrar como decisão o uso de um campo da tabela por B+ primária. Justificar pelo recorte de operações do enunciado e das consultas adotadas, não apenas por P6 já usar uma coluna. Indicar o vínculo com §3.4 e o avanço da issue #44.
- **Verificação:** PDF vigente §§3.4.1, 5.1, 5.2 e exemplos de 6.4; SKS §§14.2.5 e 14.6.2; consultas, preparação e configuração atuais. Acesso por prefixo e outras utilidades de chaves compostas foram considerados; não se afirmou que exigem sempre dois filtros simultâneos.
- **Atuação:** D-P3-02 no resumo e cartão; separação entre campo único e identificação de duplicatas; atualização do guia, estudo e estado. Sem alteração de implementação ou escrita no GitHub; issue #44 permanece aberta.
- **Separação solicitada:** Gabriel pediu commit somente de D-P3-01 antes de continuar D-P3-02. Commit local `a05df15`; alterações de D-P3-02 mantidas fora dele, ainda sem commit.

## 28/11/2026 — Codex — referência explícita de D-P3-01

- **Pedido de Gabriel:** destacar que a decisão de bulk loading corresponde ao §3.4.4, assim como D-P3-02 identifica §3.4.1.
- **Atuação:** referência explícita no título, resumo, abertura do cartão, acompanhamento, guia e estudo. Mantida a distinção entre escolha do método de carga e limitação adicional de manutenção. Alteração documental sem novo commit nem alteração do commit anterior.

## 28/11/2026 — Codex — desempate da primária e roteiro atual

- **Pedido de Gabriel:** registrar a escolha de desempate interno para a primária NOT UNIQUE, esclarecer os três casos de B+ e iniciar um roteiro atual se útil. Antecipar a próxima decisão no chat enquanto os arquivos são atualizados.
- **Atuação:** D-P3-03, roteiro parcial `P3_PLANO_ATUAL.md`, estudo e estado. Identificador interno não determina a referência pública; a próxima discussão compara referência física/lógica. Não aprovar silenciosamente seq de 8 B, geração de IDs, referência, layout ou preenchimento.
- **Limite:** sem código de implementação, commit, push ou alteração de issues. Guia antigo não usado como fundamento técnico. Roteiro novo registra obrigações e pendências, não funcionamento já entregue.

## 28/11/2026 — Codex — referência física e mapa no Notion

- **Pedido:** Gabriel aprovou bloco + slot para referência da primária UNIQUE/NOT UNIQUE e pediu database dos mesmos itens da lista agrupada, ao fim de CBD — P2/P3: decisões e comparações; preservar descrições, origem, estado e espaço para notas.
- **Atuação:** D-P3-04 e atualização do roteiro/estado/estudo. Database no Notion com 23 registros, mesmos cinco grupos, colunas de origem/escopo/decisão/pendências/notas e estados coloridos; implementação separada. Conteúdo anterior preservado.
- **Referências:** E&N §17.6.1; P2 D-P2-10 e formato existente; consumidores P4 tratam Ptr como opaco. Sem mudança de código compartilhado, commit, push ou escrita no GitHub. Próxima decisão: representação do identificador interno NOT UNIQUE.

## 28/11/2026 — Codex — representação do identificador

- **Pedido:** Gabriel aprovou registrar no repositório e no mapa Notion a proposta de geração/armazenamento do identificador de desempate; perguntou sobre formato comum dos nós internos e capacidade com registros variáveis.
- **Atuação:** D-P3-05: contador por árvore na carga desde 1, u32 de 4 B big-endian; somente primária NOT UNIQUE. Atualização de roteiro/estado/estudo e registro existente de duplicatas no Notion, preservando Notas e grupos.
- **Limite:** nó interno compartilhado ainda é proposta; nenhum layout novo aprovado automaticamente. Sem implementação, commit, push ou alteração de código de colegas. Próximo debate: nós internos/separadores.

## 28/11/2026 — Codex — formato dos internos

- **Pedido:** Gabriel aprovou registrar o formato proposto dos internos e pediu exemplos de tamanhos reais para DRE/CR; esclarecimento de que k é variável em bytes, não kilobytes. Autorizou atualizar o item de layout no Notion, mantendo Parcial e ajustando Falta definir. Sem commit.
- **Atuação:** D-P3-06, resumo/roteiro/estado/estudo, fórmula e exemplos 4/8/12 B com fan-out 512/341/256 para B4096. Não aprovar layouts de folhas, metadados completos, ocupação ou construção dos últimos grupos.
- **Fontes:** enunciado §3.4.2; SKS §§14.3.1 e inserção p642; E&N §17.3.2; codecP2. Os livros não determinam o contador u16 nem offsets: são escolhas aprovadas do projeto.

## 28/11/2026 — Codex — terminologia de D-P3-06

- **Pedido:** Gabriel pediu consistência entre separador/ponteiro para filho e as explicações simplificadas que usavam limite/destino.
- **Atuação:** padronizados os nomes dos componentes nas explicações de estudo e no cartão. Preservado limite para faixa, capacidade e domínio, onde tem outro significado. Sem mudança técnica, staging ou commit.

## 28/11/2026 — Codex — folhas primárias com formato de P2

- **Pedido:** após fazer o commit anterior, Gabriel aprovou registrar a reutilização de SlottedPage/RecordCodec nas folhas primárias UNIQUE e NOT UNIQUE, com justificativa concisa nos livros e responsabilidade já exercida por P2.
- **Atuação:** D-P3-07 no resumo/cartão; NOT UNIQUE prefixa ID4, UNIQUE só registro; sem chave duplicada. Atualizados roteiro/estado/estudo e acompanhamento Notion, preservando estado Parcial do layout amplo.
- **Limite:** sem código compartilhado modificado, implementação B+, commit ou push. Preenchimento, metadados completos e secundário continuam abertos.

## 28/11/2026 — Codex — secundário com auxiliares, commit autorizado

- **Pedido:** Gabriel autorizou registrar e commitar a escolha de auxiliares do secundário e atualizar Notion; pediu explicar a quantidade total e separar prova nos livros de adaptações nossas.
- **Atuação:** D-P3-08: folha chave/quantidade/início; RIDs em auxiliares SlottedPage compartilhadas e encadeadas; parada pela quantidade. Livro E&N §17.1.3 opção3/fig17.5 descreve blocos de referências e cadeia; compartilhamento/quantidade são escolhas do projeto.
- **Limite:** largura/codificação da quantidade total ainda não aprovadas; estado amplo permanece Parcial. Sem implementação ou mudança em código de colegas. Commit local só desta documentação autorizado; sem push.

## 28/11/2026 — Codex — especificação para implementação incremental

- **Pedido:** Gabriel quer implementar em etapas quando pedir, permitindo lacunas explícitas; solicitou que o documento atual sirva como especificação prática para o agente implementar, não apenas resumo didático. Considerar todas as decisões aprovadas e deixar pendências visíveis.
- **Atuação:** reorganizado P3_PLANO_ATUAL.md em escopo/interfaces, bytes, procedimentos/invariantes, dependências, lacunas L01–L05 e entregas/testes por comportamento; estado atualizado.
- **Limite:** não aprovado contador secundário4 B por inferência; continua proposta. Sem nova decisão técnica, código de execução, alteração no guia antigo, commit ou push.

## 28/11/2026 — Codex — primeira implementação incremental autorizada

- **Pedido:** Gabriel autorizou começar internos, entradas primárias e testes, além de esqueletos cujas superfícies já são conhecidas. Partes pendentes devem indicar a decisão/lacuna e o plano/Notion; não assumir métodos nem resultados ainda não especificados.
- **Atuação:** quatro módulos P3 nos nomes previstos pela arquitetura; helpers operacionais de formato, chave/RID, descida/fetch isolados; interfaces públicas com NotImplementedError explícito. Testes com bytes literais, limites, duplicatas, páginas reais, cache frio, pins e erros; não inventar asserts para L01–L05.
- **Rastreabilidade:** código inicial preservado em raw; revisões independentes nos quatro focos do AGENTS; cobertura de internos cheios fortalecida após achado registrado em review.md; plano/estado/estudo atualizados.
- **Limite:** B+ persistente, carga, consultas públicas e secundário não implementados. Não fechar decisões, enfraquecer teste de colega, simular integração pronta ou commitar/push sem pedido.

## 28/11/2026 — Codex — contador secundário e justificativa de P2

- **Pedido:** Gabriel aprovou u32 LE e pediu pesquisar o motivo de P2 nos HTMLs externos ao repo. Pediu título/descrição para ele commitar a implementação parcial já staged; novas alterações da decisão não devem ser staged nem commitadas.
- **Atuação:** pesquisa dos HTMLs e D-P2-05/código; D-P3-09 registra convenção LE para quantidade numérica, sem alegar desempenho ou recomendação dos livros; offsets/capacidades e L01 fechados no plano/estado.
- **Limite:** nenhuma mudança de código, raw, index ou decisões além da aprovada. Site contém exemplo INT8 antigo; vale INT4 do cartão/código revisados.

## 28/11/2026 — Codex — sincronizar estados e próxima prioridade

- **Pedido:** Gabriel pediu conferir atualização do Notion, fechar o estado de formatos após D09 e identificar a próxima decisão prioritária, mantendo metadados no grupo4.
- **Atuação:** atualizadas propriedades e textos dos registros de formato, grupos secundários, grupos grandes e metadados; preservadas Notas e demais propriedades. Formato e grupos aprovados; bloco1 ainda pendente. Proposta de próxima discussão: L02, sem aprovação/registro de layout novo.

## 28/11/2026 — Codex — registrar conteúdo lógico do bloco1

- **Pedido:** Gabriel aprovou os campos exibidos nos três layouts e pediu decisão documentada sem commit, justificando livros, P1/P2 e necessidades do projeto.
- **Atuação:** D-P3-10 registra prefixo lógico comum, contagens e extras do secundário; distingue referência bibliográfica de convenção de P2 e escolhas locais. Plano/estado/estudo e item de metadados no Notion alinhados.
- **Limite:** larguras/códigos/offsets, literal de magic_version, vazio e validação concreta não foram aprovados por inferência. L02 Parcial. Nenhum código/raw/teste de execução modificado, nem stage/commit.

## 28/11/2026 — Codex — completar D10 e explicar códigos privados

- **Pedido:** Gabriel aprovou a proposta binária e vazio sem folha; pediu complementar D10 e fechar o item Notion, justificando zeros, e verificar se profile/key_type já pertencem ao catálogo ou exigem mudança nele.
- **Atuação:** conferidos contratos, Catalog.table/create/_attr_row e tipos; códigos privados são tradução de P3 dos objetos de P2. D10/plano/estado/estudo e Notion atualizados, sem mudar catálogo, contratos, código ou raw.
- **Limite:** decisão de formato/validação básica fechada; implementação e L03–L05 pendentes. Referência a commit interpretada como complemento documental; nenhum commit/stage automático.

## 28/11/2026 — Codex — reconciliar todos os itens do mapa Notion

- **Pedido:** Gabriel apontou Árvore vazia ou com uma folha ainda pendente apesar de D10; pediu corrigir esse e outros itens resolvidos e limpar Falta definir.
- **Atuação:** auditados23 itens contra D01–D10 e implementação atual;15 registros atualizados em propriedades/corpo, três estados fechados e pendências antigas removidas. Notas e estrutura preservadas. D10 registra os itens relacionados que também fecha.
- **Limite:** não transformar tarefas de implementação em decisões abertas nem aprovar ocupação/memória/erros/estatísticas públicas ainda não escolhidos. Sem código, stage ou commit.

## 28/11/2026 — Codex — registrar D11 com prova de correção local

- **Pedido:** Gabriel escolheu o preenchimento proposto, perguntou se basta corrigir o último par e pediu explicar/provar a metade conservadora, com fundamento nos livros e registro no repo.
- **Atuação:** D11 separa interno/folhas fixas/primárias variáveis/auxiliares; carga densa do SKS e mínimos clássicos inspiram adaptação por codec.max_size. Demonstra C_g por página encerrada, encaixe de m e doador>=m; máximo mínimo garantido local por2m<=C_g+1. Plano/estado/estudo/Notion devem refletir aprovação sem implementação.
- **Limite:** não garantir50% dos bytes, não limitar quantidade real de registros a C_g e não escolher orçamento/áreas/publicação L04 nem API L05 por inferência. Sem código, stage ou commit.

## 28/11/2026 — Codex — registrar estratégia de construção D12

- **Pedido:** Gabriel aprovou a alternativa que reutiliza páginas prontas e favorece revisão, mesmo com mais trabalho na preparação; pediu registro com fontes e razão da escolha.
- **Atuação:** registrar D12 e operacionalizar L04 no plano: níveis corrigidos, releitura de mínimos, áreas, pins e limpeza; distinguir fundamento bottom-up dos livros da simplificação local.
- **Limite:** não confundir preparação com orçamento dos operadores; ordenação atual de P2 continua em RAM. Sem código, stage ou commit; L05 e integração continuam pendentes.

## 28/11/2026 — Codex — implementar D09–D12 e preparar integração

- **Pedido:** Gabriel autorizou commit documental D12 com ID no título e descrição, implementar decisões9–12, conservar lacunas não decididas e preparar PR. Confirmou recusa direta de manutenção P3, sem implementar insert/delete dinâmicos nem interface geral/Table. Depois autorizou PR em rascunho, issues P6 de bulk-only e bloco4096 B e auditoria dos bloqueios após o PR.
- **Atuação:** commit D12 isolado; metadados/entradas, persistência e bulk bottom-up por níveis, scan e leitor auxiliar; testes reais e estresse; rawv2 antes de refinar, v1 intacto. Recusa NotApplicable de manutenção direta. P2/P4/P5/P6 sem mudanças de código.
- **Limites:** L05 consultas/stats públicos e altura esperada ainda lacunas. Não encerrar issues que pedem split/delete como se implementadas; alinhar backlog. Trabalho de Notion isolado não deve gerar logs de projeto.

## 28/11/2026 — Codex — registrar D-P3-13 e conferir consumidores

- **Pedido:** Gabriel aprovou as estatísticas e pediu registro de D13 no repo e nos mapas; perguntou se os complementos alteram dependências de P4/P5 e se convém renomear a branch com PR aberto.
- **Atuação:** conferir leitores reais das sete chaves existentes e ausência de consumo dos complementos, registrar contrato lógico P3 no cartão/plano e evidências/fontes. Descrever papel de diagnóstico/relatório dos extras, sem afirmar que a bancada já gera gráficos com eles.
- **Limite:** documentação apenas; stats e integração continuam sem implementação. Não renomear branch, editar contratos/arquitetura compartilhada/código de colegas, publicar comentários/issues, fazer stage/commit/push nesta etapa. Campos adicionais não devem virar bloqueio novo para P4/P5.

## 28/11/2026 — Codex — implementar D13 e continuar leituras

- **Pedido:** Gabriel autorizou commit da documentação D13 separado, implementar stats/testes do catálogo, atualizar PR#113 e continuar interfaces de leitura/testes reais P4/P5. Manter checkboxes/fechamento no GitHub para ele; registrar evidência da branch separada de merge. Após esclarecimento, aprovou convenções de borda das leituras, separadas de stats.
- **Atuação D13:** commit documental89b778d; _TreeStorage.stats + wrappers; contagem independente por páginas/slots, tipos/perfis, zero I/O/requests, reabertura e catálogo com secundário/NULL. rawcorev3 preservado antes de refinar.
- **Limite:** buscas/faixas/fetch ainda serão tratados na etapa seguinte; não alterar código de P4/P5 automaticamente para ajustar estimativas.

## 28/11/2026 — Continuação: leituras públicas

Gabriel autorizou retomar após limite de uso. Completar stats/revisão/PR113 e depois interfaces de leitura reais com P4/P5. Convenções de NULL/limites/erros explicadas e aprovadas separadamente de stats; registradas como D14. Não alterar issues/comentar em nome do integrante.

## 28/11/2026 — Entrega/PR e alinhamento P6

Gabriel pediu concluir documentação, commit, Notion e PR113, conferir critérios de fechamento após merge e criar duas issues P6 (bulk-only e4096 B, referenciando P1). Issues#114/#115 foram criadas/atribuídas; nenhuma issue antiga foi encerrada. Organização privada do Notion não gera entrada própria nos logs; este registro cobre a entrega técnica e mudanças públicas solicitadas.

## 29/11/2026 — Pedido de correção do relatório e item14

Gabriel autorizou corrigir a integração documental de P3 com o relatório, conferir/fechar o item14 por implementação/testes existentes e deixar alterações sem commit para revisão dele. Não alterar Table/catálogo de P2; política operacional será implementada na issue#116 após integração de P3. Nenhum cartão D15 ou recurso dinâmico inventado nesta entrega.

## 29/11/2026 — Guia ativo e histórico

Gabriel pediu separar o guia antigo desatualizado e padronizar o nome do guia vigente com os módulos P1/P2. Guia antigo movido sem alterar conteúdo para docs/historico/P3_arvore_bplus.md; plano vigente assume docs/implementacao/P3_arvore_bplus.md. Ajustados título, navegação e referências ativas; logs históricos/raw preservados.29 testes direcionados passaram,1 ignorado; links locais conferidos. Sem commit.

## 30/11/2026 — Codex — ajustes da revisão do PR #135

Gabriel autorizou corrigir as pendências apontadas por Vivian/P6 na branch de fechamento: regenerar o relatório, validar os testes e atualizar o PR para encerrar a #63. Conferir a revisão original, preservar as decisões aprovadas e informar o resultado. Não fazer merge do PR nem alterar código de colegas.

## 01/12/2026 — Codex — revisão visual dos resultados P2/P3

Gabriel aprovou aplicar na branch atual a ordem DRE, CR e depois o slide de ocupação (os dois gráficos inicialmente chamados de joins na conversa), seguido pelos joins. Mostrar valores medidos em DRE/CR, componentes coloridos na ocupação e valores escuros na manutenção, sem acrescentar números de estimativas. Trocar a leitura lateral de CR pelos três pontos aprovados: registros completos ordenados nas folhas primárias, releituras na secundária de 50%, recuperação agrupada por bloco ao ordenar RIDs. Preservar dados, template e código do SGBD; gerar PDF para revisão. Sem commit/push solicitado.

## 01/12/2026 — Codex — ajustes textuais e visuais dos slides 5/8/14/17/18/21

Gabriel pediu listar e aplicar na branch atual as sugestões de P2: afastar a tabela do diagrama no slide5, colocar os identificadores de caminho do slide8 e de camada do slide21 entre parênteses e reduzir o título do slide14 a Registro. Forneceu os títulos, subtítulos e quatro tópicos completos dos slides17/18, para substituir o texto anterior. Preservar as mudanças de resultados feitas anteriormente. Sem commit/push solicitado.

## 01/12/2026 — Última redação do slide18

Gabriel pediu substituir o tópico Pais por: Memória na construção: reler nós prontos para formar os pais, com até duas páginas fixadas por vez. Confirmou que enviará o PDF diretamente e que não é para fazer merge. Redação aplicada integralmente, espaçamento local ajustado para caber, PDF/PPTX sincronizados e outras37páginas preservadas. Sem commit/push/merge.

## 01/12/2026 — Publicação final dos slides autorizada

Gabriel aprovou as alterações e autorizou fazer commit, push, atualizar a descrição do PR da apresentação, retirar o rascunho e fazer merge. Esta autorização substitui a instrução anterior de deixar somente arquivos locais. Não encerrar a #73 sem evidência do ensaio cronometrado do grupo.
