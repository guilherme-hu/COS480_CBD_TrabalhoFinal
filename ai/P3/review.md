# Revisões — P3

## 29/11/2026 — Aplicabilidade de manutenção no enunciado

- Conferidos diretamente no PDF os §§3/3.4.3–4/6.1.1/7.1: Insert/Delete são
  recomendados; bulk é escolha de construção; não há dispensa expressa de toda
  manutenção por escolher bulk. Revisor independente confirmou essa distinção.
- D01 já continha a restrição de leitura posterior, mas seu status histórico
  ainda dizia não implementada. Atualizar status e reunir no relatório a
  justificativa, a cobertura de invariantes e a limitação de mecanismos dinâmicos.
- Precisão: D11 redistribui o último par durante a construção. Excluir
  redistribuição por atualizações não significa não haver esse ajuste inicial.
- Encontrado antes da correção: resumo D11 e tabela do relatório usam “Folga90%”
  para a alternativa de ocupação90%. Corrigir para ocupação-alvo de90%, conforme
  o significado já conferido no histórico. Nenhuma mudança de parâmetros/código.

## 29/11/2026 — Ampliação do post-mortem após revisão de Gabriel

- Revisão da redação ampliada encontrou duas imprecisões antes da correção:
  PM09 dizia “folga de90%”, mas a fonte descreve90% de ocupação (aproximadamente
  10% de folga). PM08 indicava teste sintético do parser como se, sozinho,
  comprovasse inclusão dos cartões reais de P3. Corrigir a expressão e distinguir
  teste das regras do parser da conferência efetiva dos cartões no índice.
  Para aderência literal ao relatório antigo, citar fórmula com parcela de8 B,
  em vez de atribuir somente àquele trecho a identificação exata desse campo.

- A versão curta selecionava apenas dois exemplos e não apresentava o histórico
  completo das falhas documentadas. Gabriel pediu ampliar no padrão de P1.
- Auditoria independente do histórico confirmou episódios adicionais em testes,
  expectativas e documentação. Mantido um bug funcional reproduzido de abertura;
  não declarar todas as linhas como defeitos de execução nem inflar descobertas.
- Agrupados bytes/nó cheio e cobertura multinível para evitar duplicar episódios;
  resumos documentais desatualizados aparecem como uma ocorrência recorrente.
- Referências conferidas nos testes existentes e no relatório histórico eaa2411.
  Snapshot bruto preservado; custos e testes são evidências anteriores, não nova
  execução. Alinhamentos de consumidores/documentos compartilhados identificados
  separadamente das falhas do código P3.

## 29/11/2026 — Revisão do post-mortem

Revisor independente somente leitura conferiu o rascunho contra prompts/review/
stress e testes: sem imprecisão factual material. Ajustes aplicados: identificar
os perfis na sequência de alturas4/4/3, separar números das palavras e descrever
corev4 como leituras após stats (corev3). Sem correção de produto ou nova execução
de testes. Documento continua sujeito à revisão de Gabriel e integração final.

## 29/11/2026 — Validação51/56/57

- Sem novo defeito funcional encontrado no produto. Revisores independentes de
  testes, I/O e contratos conferiram o diff e executaram39,4 e33 testes
  sobrepostos. Conferiram oráculos estruturais, custos sem metadados na janela,
  importações isoladas dos snapshots e remoção sem consumidores.
- A primeira suíte usou Python sem UTF-8 no Windows:8 falhas/930 acertos,
  relacionadas à leitura de documentação com cp1252. Reexecutar com `-X utf8`
  antes de atribuir essas falhas ao produto; não modificar testes dos colegas.
  Repetição UTF-8 incluindo11 casos novos:949 passaram/1 ignorado/63 desmarcados.
- Teste novo reproduz o defeito rawv2 já registrado: abertura incompatível fecha
  o fid compartilhado.3000 registros/100 ciclos: bruta completa0, atual100,
  pins0. Não é defeito novo nem prova de ganho de desempenho.
- Observação do revisor de contratos: arquitetura geral §6 ainda lista assinatura
  histórica expected_height. Nenhum consumidor a chama; guia vigente e critérios
  aprovados51 retiram o stub. Ajuste documental da arquitetura deve ser separado
  segundo AGENTS; não alterar contratos/arquitetura silenciosamente neste diff.
- Limites: sem estresse global de outros módulos, crash recovery, concorrência
  arbitrária ou injeção de falha em cada ponto da construção. Auditoria reutiliza
  codecs cujos bytes têm testes próprios; não é um parser independente completo.

## 28/11/2026 — Revisão documental de D-P3-03

- **Achado confirmado antes da correção:** `docs/estudo/P3.md`, pergunta de fixação sobre `seq` na seção de D-P3-02, ainda dizia que o uso do desempate seria decidido. D-P3-03 já aprova seu uso na primária NOT UNIQUE.
- **Categoria:** documentação desatualizada; gravidade baixa. Encontrado por revisor independente somente leitura e confirmado pela comparação dos cartões.
- **Correção prevista:** atualizar a resposta para distinguir uso aprovado de geração, tamanho e codificação pendentes. Nenhum código/teste de execução afetado; validação por leitura e `git diff --check`.

## 28/11/2026 — Revisão documental de D-P3-04

- **Achado confirmado antes da correção:** cbd/exec/access.py:112–114 ainda estima fetch de BTREE pela altura, valor consumido por selection.py:225,250. D-P3-04 prevê referência física e acesso direto à página, mas o cartão não explicitava esse ajuste de estimador.
- **Categoria:** omissão documental de integração com P4. Achado por revisor independente e confirmado por leitura do código.
- **Correção:** registrar pendência no cartão, roteiro, estado e item correspondente do Notion; não modificar implementação de P4 sem alinhamento. Nenhum teste de execução alterado; validação por leitura e diff.

## 28/11/2026 — Revisão documental de D-P3-05

- **Achado confirmado antes da correção:** resumo D-P3-03 e respostas antigas em docs/estudo/P3.md ainda tratavam geração/tamanho/codificação como pendentes depois da aprovação de D-P3-05.
- **Categoria:** pendências documentais desatualizadas, gravidade baixa; revisor independente conferiu cartão e codec de P2.
- **Correção:** remeter esses resumos ao fechamento em D-P3-05, preservando pendências de offsets/layout e implementação. Verificação por leitura e git diff --check; nenhum teste de execução necessário para esta mudança documental.

## 28/11/2026 — Revisão documental de D-P3-06

- **Achado confirmado antes da correção:** acompanhamento do desempate ainda dizia que a disposição nos separadores estava pendente, embora D-P3-06 já fixe seus bytes e offsets nos internos.
- **Categoria:** pendência documental desatualizada, gravidade baixa; revisor independente também conferiu fórmula, offsets e escopo.
- **Correção:** restringir a pendência atual às entradas das folhas. Conferidos limites aritméticos para k4/8/12 em B4096: 512/341/256 filhos, sem implementação B+ alegada.

## 28/11/2026 — Primeira implementação parcial: revisão dos testes

- **Achado antes da correção:** testes preenchiam internos k4/k8/k12, mas não chamavam child_for nesses nós cheios; roteamento só usava até dois separadores. Uma regressão exclusiva para count>2 passaria. Categoria: lacuna de cobertura, gravidade média; revisão independente.
- **Achado adicional:** bytes literais independentes apenas para k4; leitura/escrita simétricas poderiam esconder erro específico de k8/k12. Categoria: cobertura baixa.
- **Correção planejada:** consultas com oráculo bisect_right em nós cheios e exemplos de bytes montados independentemente para k8/k12. Não é relato de bug encontrado no algoritmo; é fortalecimento das provas. Resultado registrado após execução.
- **Resultado:** 46 testes P3 passaram. Em processo isolado, substituí child_for por uma mutação que retorna filho0 para count>2: os novos testes detectaram a falha nos três perfis. Código em disco não foi alterado pela simulação. Bytes independentes k8/k12 também passam.
- **Demais revisões:** corretude, contratos e recursos não apontaram bugs concretos nos componentes atuais. Validação pública de corrupção/NULL e orçamento da construção seguem L05/L04, não foram fechados nesta entrega.
- **Integração incompleta conhecida:** criar btree_file.py faz importorskip deixar de ignorar o teste real de P4; create levanta NotImplementedError(L02). Essa falha não foi escondida nem corrigida com metadados inventados. Não é evidência de integração funcional.
- **Falha anterior à implementação, detectada na suíte:** `bench.report.decision_cards` exige títulos `### D-Px-NN` e status reconhecido; cartões P3 existentes usam títulos `##` e D08 inicia status por “organização decidida”. A leitura do mesmo arquivo no HEAD anterior confirma a incompatibilidade. Dois testes de relatório falham por essa causa; não foi alterado relatório ou conteúdo das decisões nesta entrega. É pendência documental de integração, não defeito da navegação B+.

## 28/11/2026 — Revisão documental de D-P3-09

- **Achado confirmado antes da correção:** linha de acompanhamento do fan-out mantinha todas as capacidades de folhas como pendentes depois de D09 calcular o máximo físico secundário. Categoria: resumo desatualizado, gravidade baixa, revisor independente.
- **Correção:** distinguir capacidade física secundária fechada, folhas primárias variáveis e preenchimento ainda aberto. Revisão conferiu offsets/capacidades e separação de livros versus convenção P2. Nenhum código alterado.

## 28/11/2026 — Revisão do complemento binário de D10

- **Achados confirmados antes da correção:** D10 ainda dizia que testes de bytes aguardavam aprovação, apesar do formato agora fechado; plano usava “referências >=2” para endereços de raiz/primeira folha, confundível com quantidade de RIDs (que pode ser1). Categoria: clareza/estado documental, baixa.
- **Correção:** testes binários passam a pendentes de implementação; nomear root/first_leaf no limite>=2. Revisor conferiu32/40 B, offsets, vazio e fronteira com catálogo sem encontrar bloqueador. Nenhum teste de execução alterado.

## 28/11/2026 — Auditoria dos 23 itens do mapa Notion

- **Achado confirmado antes da correção:** D10 já fecha vazio/uma folha e reconhecimento por contexto (com D06/D08), mas os dois itens continuavam Pendentes. Outros registros mantinham layout/separadores/metadados como não decididos, além de ignorarem testes isolados já executados. Categoria: sincronização documental incompleta.
- **Correção planejada:** reconciliar cada item com D01–D10 e o código/testes atuais; atualizar propriedades e corpo, preservar Notas, separar decisões de implementação e manter L03–L05 abertos. A proposta de preenchimento mais recente não foi aprovada.
- **Resultado da auditoria:**23 itens conferidos,15 corrigidos com confirmação de sucesso das atualizações de propriedades/corpo; aprovações relacionadas explicitadas em D10. Itens realmente abertos preservados. Validação por confronto documental e git diff --check; não se aplica teste de execução.

## 28/11/2026 — Revisão de D11 e referências antigas de acompanhamento

- **Revisão independente matemática:** sem defeito encontrado na prova de encaixe/contagem, mínimos, exceções de raiz e preservação de IDs/RIDs finais. Revisão de fontes também sem achados materiais; livros/P2 conferidos e adaptação variável identificada como nossa.
- **Achado confirmado antes da correção:** resumos antigos ainda chamavam layouts/metadados/ocupação de pendentes após D06–D11, e tabela de ponteiros extras não refletia as exclusões já aprovadas. Categoria: sincronização documental baixa. Linha principal de ocupação apontada pelo revisor já havia sido atualizada durante a revisão; resíduos relacionados serão corrigidos por remissão aos cartões atuais.

## 28/11/2026 — Revisão documental D12

- **Achado confirmado antes da correção (médio):** rascunho D12/plano §4.7 atribuía meta da B+ primária à DATA por analogia com heap/hash P2. Arquitetura §3.3 já atribui meta/internos B+ à INDEX. Requisitar bloco residente com outra área causa ValueError em P1. Revisão independente de fontes encontrou a divergência; conferida na tabela real.
- **Correção planejada:** manter convenção compartilhada INDEX para meta B+ primária, DATA apenas folhas; ajustar cartão/plano e registro correspondente. Sem alterar arquitetura/P1 ou inventar outro contrato.
- **Resultado:** cartão/plano alinhados com arquitetura: meta/internos primários INDEX, folhas DATA. Sem alteração de contrato ou código; comparação documental resolve o achado. Revisão de recursos não identificou defeito material no algoritmo proposto.

## 28/11/2026 — Implementação D09–D12: teste de pico de pins

- **Achado antes da correção:** teste novo exigia pico exatamente2 com350 folhas e F11. As caudas9 e10 já satisfazem mínimo6; o caso usa legitimamente um pin. O teste falhou (1 falha/17 acertos), sem evidenciar violação do limite de dois pins.
- **Correção planejada:** usar342 folhas, cauda1, que exige reparar o par interno11/1 em6/6. Manter asserts de pico<=2 em todas as chamadas e pico==2 para provar execução da correção.

## 28/11/2026 — Implementação D09–D12: abertura rejeitada fecha objeto válido

- **Achado confirmado antes da correção (médio):** _TreeStorage.open chama close_file ao falhar, embora FileManager.open possa reutilizar fid de árvore ainda aberta. Criar UNIQUE, carregar, tentar open mesmo nome NOT UNIQUE e consultar árvore original produz KeyError de fid fechado. Os dois revisores independentes reproduziram.
- **Correção planejada:** conferir pelos serviços públicos de P1 se o nome já está aberto e fechar na falha somente um descritor adquirido pela tentativa; validar também is_open ao exigir objeto aberto. Acrescentar regressão que mantém o primeiro objeto vivo.
- **Regressão de abertura:** teste adicional falhou antes da correção por fid fechado; correção por APIs públicas de P1 preserva descritor pré-existente e valida is_open. Revisor confirmou a correção.67 testes P3, incluindo novo estresse, passaram.

## 28/11/2026 — Revisão de stats D13

- Revisor independente não encontrou defeito funcional; confirmou recorrência, campos públicos e zero I/O. Detectou lacuna de cobertura: secundário com no máximo três chaves não gerava internos, e primária multinível não era reaberta.
- Cobertura ampliada para multinível/reabertura nos três perfis, com oráculo por ponteiros e slots. Resultado:82 testes P3 passaram. Não se trata de bug de execução reproduzido; registro distingue cobertura de defeito funcional.

## 28/11/2026 — Teste de custo D14: fronteiras do grupo primário

- Antes da correção do teste: igualdade NOT UNIQUE com uma entrada por folha esperava5 leituras e mediu6, embora resultado correto. Com ID0, se o separador é (valor,IDpositivo), a descida chega à folha predecessora para não perder duplicatas anteriores. Após o grupo lê também a próxima folha para detectar fim. São3 internos+predecessora+resposta+sucessora=6. Não é leitura fora do buffer ou perda de registro.
- Ajustar o cálculo explícito do teste e documentar a fronteira inicial. Não remover asserção de I/O nem alterar o algoritmo aprovado para ocultar o custo.

## 28/11/2026 — Revisão independente D14

- Corretude:23 testes e experimento independente com secundário de3 níveis/1500 chaves/3000 RIDs passaram. Sem bug funcional confirmado. Revisor apontou cobertura permanente insuficiente do secundário multinível; adicionar teste antes/depois da reabertura e medição4 leituras (2 internos+folha+auxiliar).
- Documentação de cabeçalhos com L05 antigo foi sincronizada nesta etapa; formato dos cartões P3 foi normalizado ao parser compartilhado (nível3 e status imediato), sem alterar escolhas. Testes do relatório agora identificam pendência real: capítulo2 ainda não justifica D01–D14 e índice gerado está antigo. Código P6/relatório não será reescrito silenciosamente.

## Fechamento das leituras D14 — 28/11/2026

- Dois revisores independentes sem defeito funcional confirmado. Conferiram descida, limites/duplicatas, RID físico, uso exclusivo do buffer, memória local e fechamento dos cursores. Experimentos com decode inválido e falta de frames não vazaram pins; regressão permanente de decode adicionada.
- Teste secundário multinível permanente acrescentado e aprovado antes/depois de reabrir. Custos frios4 blocos; primária UNIQUE altura4 custa4, fetch1, faixa limitada9, faixa completa442. NOT UNIQUE inclui folhas de fronteira e isso está explicado nos testes.
- Revisão dos testes de integração: resultados são comparados ao SQLite. SMJ real ordenado informa sorted_r=False/sorted_s=False; caso de duas árvores30 folhas mede60 leituras e0 gravações, estimador antigo prevê62. Não confundir assert reads>0 dos demais cenários com prova de custo exato.
- Rodada final sem estresse global:922 passaram,2 falharam,1 ignorado,59 desmarcados em143,82s. Falhas restritas a tests/test_report.py (capítulo2 sem cartões P3 e índice gerado desatualizado). Estresse próprio P3 passou separadamente (1 teste,24 desmarcados). Camadas/diff sem violações em P3.

## 29/11/2026 — Revisão do relatório e item14

- Revisão independente sem defeito material de formatos/fan-out/cartões. Duas imprecisões documentais confirmadas antes da correção: abandono pressupõe fechamento explícito do cursor; nos testes novos, seleções usam referência Python e joins usam SQLite. Ajustar o texto do relatório, sem alterar as provas nem alegar oráculo diferente.
- Revisão de testes de item14:4 casos passaram, sem bug funcional confirmado. Lacuna de cobertura: faltam fronteiras exatas/+1 de chave secundária e separador nos dois perfis. Acrescentar esses casos; não enfraquecer os casos de excesso maior já existentes.
- Resultado da revisão final: sete testes de limites passaram; fronteiras/+1 e preservação dos dados fonte conferidos pelo revisor. Ajustes documentais aplicados. test_report teve16 acertos/1 ignorado; rodada ampla sem stress teve928 acertos/1 ignorado/59 desmarcados. Os três casos finais de fronteira foram adicionados depois da coleta ampla e passaram na rodada direcionada. Sem testes enfraquecidos nem mudança de produção.

## 30/11/2026 — Revisão P1 do PR #135: índice gerado divergente

- **Achado confirmado antes da correção:** a revisão de Vivian no head 898777a apontou que a linha D-P3-01 de `docs/relatorio/gerado/decisoes.md` omite duas seções que ainda citam o cartão no capítulo 2. Reproduzido com `python -X utf8 -m pytest -q tests/test_report.py::test_generated_parts_are_up_to_date`: 1 falha em decisoes.md. A resolução manual do conflito deixou o artefato diferente da saída do gerador.
- **Correção planejada:** executar `python -X utf8 -m bench.report`, preservar as citações do capítulo e conferir o diff. Não editar o gerado à mão nem enfraquecer o teste. Ajustar também o vínculo do PR de Refs #63 para Closes #63, conforme a revisão. Sem mudança de código da B+.
- **Resultado:** índice regenerado pelo comando oficial; apenas D-P3-01 mudou no artefato. Testes de relatório: 19 passaram/1 ignorado. Revisor independente confirmou as quatro citações e o resultado do gerador, sem defeito material. Testes e conteúdo-fonte preservados.
- **Limite da rodada ampla:** `python -X utf8 -m pytest -q` foi iniciado e interrompido durante o estresse global (inclui cenários P2 de 100 mil operações), sem resultado final. Não declarar a suíte completa aprovada; a validação ampla prossegue com `-m "not stress"`. Nenhum teste ou parâmetro de estresse foi alterado.
- **Validação ampla concluída (Python 3.11.9):** `python -X utf8 -m pytest -q -m "not stress"`: 1019 passaram, 1 ignorado e 67 desmarcados em 374,96 s. Rodada na branch do PR, não no main após merge.

## 01/12/2026 — Revisão visual dos resultados P2/P3

- Fonte aprovada: branch `p2/apresentacao-v0` sincronizada com o remoto em b4d6588, sem alterações locais anteriores. Os dois gráficos referidos como primeiro slide de resultados são de ocupação/manutenção, não de joins.
- Acrescentados valores medidos em DRE/CR e componentes coloridos na ocupação; manutenção com rótulos escuros. Valores conferidos contra `results/summary.csv` e `results/occupancy.csv`, preservando medidas e estimativas.
- Primeira renderização revelou texto lateral de CR excedendo a altura. Redação encurtada sem retirar os três conceitos aprovados; compilação final sem Overfull e revisão visual independente sem cortes ou sobreposições.
- Compilação local com Tectonic/XeTeX exigiu retirar fontenc/inputenc somente na cópia temporária, para manter IBM Plex. A fonte versionada continua no fluxo pdflatex original. As outras 35 páginas do PDF original foram preservadas na entrega, além das três páginas revisadas.
- PDFs sincronizados na raiz e na pasta do deck; PPTX original atualizado nas imagens e na ordem, preservando as notas ligadas a cada slide. Pacote ZIP/XML conferido; 38 slides. Nenhum arquivo raw, resultado experimental ou código de cbd/ alterado.
- `tests/test_report.py`: 19 passaram, 1 ignorado (PDF opcional). Validação específica de ordem DRE/CR/ocupação/joins, cópias PDF idênticas e texto das outras 35 páginas preservado; `git diff --check` limpo. Sem rodada da suíte global para esta edição de slides.

## 01/12/2026 — Revisão dos seis slides de decisões

- Alterações conferidas contra o snapshot local anterior desta rodada: somente slides5/8/14/17/18/21. Nota do17 atualizada para distinguir seq (ID de desempate) do RID físico, evitando a antiga nota sobre fan-out que já não acompanha os tópicos.
- Primeira renderização do17 deixou o último tópico perto do rodapé (Overfull de12,15pt). Compactado o intervalo vertical entre o interno e as folhas do desenho, mantendo o texto completo e o tamanho da fonte. Compilação final sem Overfull; seis páginas inspecionadas.
- Revisão independente textual não encontrou divergência com o pedido ou com D01/03/04/05/06/07/08/11/12. PDFs e PPTX sincronizados, 38 slides, com as outras32páginas e as melhorias anteriores dos resultados preservadas. ZIP/XML e partes intocadas do PPTX conferidos; nota do17 acompanha o texto novo.
- Sem alterações no código da B+, resultados, raw ou critérios experimentais; sem testes globais nesta edição de texto/layout. `git diff --check` limpo.

## 01/12/2026 — Encaixe da frase de memória no slide18

Texto novo conferido integralmente no PDF. A linha adicional gerou Overfull de1,89pt na primeira compilação; reduzido apenas o espaço antes dos tópicos de4pt para1pt. Compilação final sem Overfull, slide inspecionado sem corte, PDFs/PPTX sincronizados; demais37páginas preservadas.
