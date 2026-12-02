# Registro de uso de IA — P4

## 18/11/2026 — Leitura inicial e plano de execução

Ferramenta: Codex (GPT-6).

> Analise o estado atual do projeto, todos os .md para iniciar o contexto do projeto

> Eu estou responsavel pela P4, e como fonte a secção 5
> Analise todos os .md referentes a aplicação da minha parte e caso tenha um plano de execução pronto, aprimore ele para iniciarmos, caso não tenha entenda o ocntexto da minha parte da tarefa e crie um

O diagnóstico cruzou o enunciado, os guias, os contratos implementados,
o histórico da P6, as dependências no GitHub e a suíte local. O plano foi
registrado no §9 do guia P4. A sessão foi de planejamento, sem geração de
código para `raw/` e sem cartões de decisão adotados.

## 18/11/2026 — Início da issue #54

Ferramenta: Codex (GPT-6).

> A partir do plano de implementação e sua recomendação do #54, inicie a nossa parte

Foi iniciada a branch `p4/54-adaptador-acesso`. A primeira versão executável
foi preservada em `raw/access_v1.py` antes da revisão. Interface e caminhos
seguem a arquitetura §6.1 e §7.1 e o guia P4 §3.

## 18/11/2026 — Tentativa de integração da #54

Ferramenta: Codex (GPT-6).

> Prossiga com [...] 1. Fechar a #54 · Adaptador. Rodar a integração quando
> catálogo e B+ estiverem disponíveis (#46 e #49).

Foram consultadas as issues, os PRs e as branches publicadas. O teste real
foi executado e ficou pulado por ausência do `BufferPool` na branch P4.
O PR #2 contém a camada 4. Catálogo e B+ continuam sem implementação
publicada nas branches consultadas e sem PR vinculado a #46 ou #49.

## 18/11/2026 — Aceite da #54 e publicação condicional

Ferramenta: Codex (GPT-6).

> Caso tenhamos um branch. lhe dou a permissao de subir as atualizações SOMENTE caso tenhamos fechado uma etapa
> dessa forma finalize tudo que esta pendente do #54

A integração foi tentada em cópia isolada com o `cbd/storage` real do PR #2.
O pytest carregou o buffer pool e pulou em `cbd.files.catalog`. As entregas
de catálogo e B+ seguem indisponíveis nas branches publicadas consultadas.
O aceite permanece pendente e a branch continua local.

## 18/11/2026 — Reexecução do aceite e fluxo das próximas etapas

Ferramenta: Codex (GPT-6).

> Quero que prossiga com as pendencias do 54 ate finalizar, rode, analise, descubra oq falta, e rode novamente ate termos fechado, considere isso para todas as futuras etapas

Fluxo para a P4: executar os testes de aceite, diagnosticar e corrigir as
falhas dentro da parte e reexecutar até verificar os critérios. Publicar a
branch somente quando a etapa estiver aceita, conforme a autorização anterior.
Na #54, a suíte teve 90 aprovações e dois testes pulados. Na cópia com a camada
4 real, os 30 casos isolados passaram e a integração parou no catálogo ausente.

## 18/11/2026 — Pendências que dependem de outras partes

Ferramenta: Codex (GPT-6).

> Oq depender de outras parte deixe em aberto, desde p1 a p3. e p5 em diante, pois nao temos acesso

O guia e o estado da P4 registram a separação entre validação local e aceite
de integração. A #54 tem a parte local concluída e a integração em aberto.

## 18/11/2026 — Registro de pendências e retomada da #58 e da #59

Ferramenta: Codex (GPT-6).

O integrante pediu um Markdown para guardar pendências de outras partes,
fechar as etapas locais de adaptador e ordenação externa e prosseguir com
as seleções, preservando os critérios de memória, custo e verificação física.
O registro foi criado em `PENDENCIAS_EXTERNAS.md`. Na branch consultada,
`cbd/exec/access.py` estava disponível e `external_sort.py` e `selection.py`
ainda não existiam.

## 18/11/2026 — Seleções e nested-loop

Ferramenta: Codex (GPT-6).

> Continue o que ficou pendente da etapa 3 e 4 [...] Implementar a variante em blocos e a indexada. Debater como `outer="auto"` escolhe o lado externo e usar a mesma regra na execução e na estimativa.

A branch da #59 parte do commit local da #54. A #58, que tem sua própria
branch local, é independente para esta tarefa e ainda aguarda implementação.
O integrante escolheu a heurística proposta no guia para `outer="auto"` na #60.
Também confirmou a ocupação por bytes codificados para o lote externo.
Cartões D-P4-01 e D-P4-02 em `docs/decisoes/P4.md`. As duas variantes foram
implementadas e revisadas. Os aceites físicos e de bancada ficaram em aberto.

## 18/11/2026 — Implementação da ordenação externa (#58)

Ferramenta: Codex (GPT-6).

> Finalize o que ficou pendente da etapa 2

O integrante já havia confirmado lotes limitados pelos bytes codificados e
fusão final com até `M` entradas. A decisão consta do cartão D-P4-03. O código
inicial foi preservado em `raw/external_sort_v1.py`. A etapa local foi
implementada e revisada na branch `p4/58-ordenacao-externa`, após incorporar
os commits locais das seleções e do nested-loop. Os aceites com armazenamento
e P5 estão listados em `PENDENCIAS_EXTERNAS.md`.

## 18/11/2026 — Estresse e fechamento local (#64 e #67)

Ferramenta: Codex (GPT-6).

> Prossiga com as ultimas etapas, tome as decisões mais coerentes e recomendadas a partir da literatura que estamos usando coomo fonte

O integrante pediu o estresse com `M = 3`, escala 50 vezes WORK, concentração
de chaves, comparação com SQLite e fechamento da documentação da P4.
Foi usada a configuração do guia P1 §6. Para identificar a origem de cada
evidência, foi preservado o bruto histórico e criado o controle separado
`raw/nested_loop_unbounded_baseline.py`, que materializa todo o externo.

## 19/11/2026 — Conferência de completude e documentação da defesa

Ferramenta: Codex (GPT-6).

O integrante pediu confirmar a completude local e garantir dois registros
separados, um de pendências externas e outro com arquitetura, formatos,
parâmetros e justificativas. O inventário foi acrescentado a
`docs/decisoes/P4.md` e a conferência a `PENDENCIAS_EXTERNAS.md` e `ESTADO.md`.

## 26/11/2026 — Integração com a `main` atual

Ferramenta: Codex (GPT-6).

> analise a versao atual da main [...] e utilize para fechar oq estava pendente da nossa parte (p4) mexa apenas oq for referente a nossa parte, se algo ficar pendente por partes de terceiros faltando atualize o .md de partes pendentes para atualizar futuramente

Integramos a `main` `3d0eb70` na branch da P4, mantendo o `pyproject.toml`
da `main`, e validamos os caminhos físicos disponíveis com P1/P2.
Corrigimos a geometria dos dados de estresse para usar o codec real,
acrescentamos a cobertura de bancada permitida pelo armazenamento e
regeneramos as três entradas da P4 no índice de decisões do relatório.
O código de outros integrantes veio da `main`. As pendências de P3,
P5, P6 e de consolidação foram atualizadas.

## 26/11/2026 — Documentação e publicação da integração

Ferramenta: Codex (GPT-6).

> documente tudo q esta pendente e nossas decisoes e suba as atualizações em nossa branch e de push

O registro de pendências foi conferido nas issues do grupo e ganhou um
roteiro de aceite. O documento de decisões passou a ligar os cartões e as
convenções de seleção aos testes que sustentam cada escolha. A publicação
foi solicitada para a branch `p4/67-fechamento`.

## 29/11/2026 — Pendências da P4 com a B+ real, Claude Code (Claude Opus 5.5)

Sessão conduzida por Enzo (P5), a pedido de Raphael (P4).

> Faça a parte pendente do p4, ele me disse para fazê-la, e escreva as decisões no md dele, não no meu.

- Estado no início: dependências externas todas fechadas (#49, #53, #66, #36, #16, #14), mas `PENDENCIAS_EXTERNAS.md` e `ESTADO.md` parados em 26/11.
- Branch `p4/59-btree-pendencias` a partir de `origin/main` 6830d68.
- Seleções medidas a frio com a B+ real (3.000 alunos, B=2048): achados registrados em `review.md` antes das correções.
- Decisões tomadas por delegação, a confirmar com Raphael: D-P4-04 (fetch de um bloco), D-P4-05 (página auxiliar na igualdade secundária), D-P4-06 (`sort_ptrs` sobre B+), D-P4-07 (modelo LRU no fetch secundário) e D-P4-08 (modelo LRU entre as buscas do INL).
- Matriz completa da bancada na base pequena com carga física e `--default-policy`: resultados conferidos com o SQLite.
- D-P4-08 mudou duas vezes na sessão: o modelo LRU por conjunto quebrava o teto exigido pelo teste do P2; a versão com teto por área passou, e o revisor de I/O mostrou que o custo médio de busca NOT UNIQUE (que já existia) também furava o teto. Dois revisores independentes (corretude e I/O; testes) rodaram; achados em `review.md`, todas as mutações não equivalentes que eles listaram passaram a ser detectadas.

## 30/11/2026 — Fechamento da P4 no PR #136 (Codex, GPT-6)

> Faça tudo que depende de nós, e enfim faça um ultimo comentario em meu nome no pr para aprovarem, destacando oq esta pendente ainda de outras pessoas
> a ideia é fechar agora tudo que depende de nós

O pedido seguiu a recomendação de manter o PR, assumir as decisões
D-P4-04 a D-P4-07 pela P4 e revisar D-P4-08. A revisão reproduziu a
subestimativa com B+ concentrada e com estatísticas de catálogo defasadas.
Os testes de seleção passaram a cobrir as políticas LRU e MRU, as
fronteiras de A3/A5 e o efeito de ordenar RIDs sob pressão de memória.
