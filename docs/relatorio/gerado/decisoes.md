## Índice dos cartões de decisão

Gerado de `docs/decisoes/`: 88 cartões, 0 provisórios. A última coluna diz em que item da seção anterior o cartão é justificado.

| Cartão | Decisão | Status | Item |
| :--- | :--- | :--- | :--- |
| D-P1-01 | Tamanho do bloco de disco e fator de blocagem | decidida | Tamanhos de bloco; Blocagem |
| D-P1-02 | Técnica de alocação de blocos nos arquivos | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P1-03 | Estrutura do cabeçalho do arquivo (Descritor no Bloco 0) | decidida (revista) | Estruturas dos arquivos e dos cabeçalhos |
| D-P1-04 | Gerência de blocos livres e coerência no `free_block` / `fm.free` | decidida (revista) | Estruturas dos arquivos e dos cabeçalhos |
| D-P1-05 | Contadores físicos de leitura/gravação e cabeça de disco global (`_head`) | decidida (revista) | Configurações da gerência do buffer pool |
| D-P1-06 | Tamanho do Buffer Pool e número de blocos por página | decidida | Tamanhos de bloco; Configurações da gerência do buffer pool |
| D-P1-07 | Repartição do Buffer Pool e Áreas Fixas vs. Autoajustáveis vs. Compartilhadas | decidida | Configurações da gerência do buffer pool; Demais escolhas |
| D-P1-08 | Políticas de substituição de página (`LRU` vs. `MRU`) e escolha para os testes | decidida | Configurações da gerência do buffer pool |
| D-P1-09 | Emprego de *Toss-Immediate* | decidida | Configurações da gerência do buffer pool |
| D-P1-10 | Fixação de páginas (`pin_count`), preservação de `dirty` e reserva `reserve_work` | decidida | Configurações da gerência do buffer pool |
| D-P1-11 | Gravação forçada de páginas (*Forced Output*) | decidida | Estruturas dos arquivos e dos cabeçalhos; Configurações da gerência do buffer pool |
| D-P1-12 | Leitura antecipada (*Prefetching*) sem vazamento de `pin`, proteção entre cursores/MRU e arquivos monotipados | decidida (revista) | Configurações da gerência do buffer pool |
| D-P1-13 | Estresse de sistema: rodada final da bancada em vez de um teste `pytest -m stress` | decidida | Demais escolhas |
| D-P2-01 | Marcação dos campos variáveis no registro | decidida | Descrição da base, dos campos e das chaves |
| D-P2-02 | Campos comuns, opcionais e null bitmap | decidida | Descrição da base, dos campos e das chaves |
| D-P2-03 | Campos multivalorados (LIST) | decidida | Descrição da base, dos campos e das chaves |
| D-P2-04 | Campos estruturados e derivados | decidida | Descrição da base, dos campos e das chaves |
| D-P2-05 | Chaves de tamanho fixo que preservam a ordem | revista | Descrição da base, dos campos e das chaves |
| D-P2-06 | Onde se checa o registro maior que o bloco | decidida | Descrição da base, dos campos e das chaves |
| D-P2-07 | Organização dos registros dentro do bloco | decidida (revista) | Blocagem |
| D-P2-08 | Registro apagado e compactação dentro do bloco | decidida | Blocagem; Estruturas dos arquivos e dos cabeçalhos |
| D-P2-09 | Heap: como achar um bloco com espaço (gerência do espaço livre) | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-10 | Tamanho do RID (ponteiro para registro do heap e do hash) | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-11 | Heap: quando reorganizar o arquivo inteiro | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-12 | Catálogo: formato e onde guardar | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-13 | Catálogo: quando gravar e forçar | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-14 | Hash: a função que escolhe o bucket | decidida | Funções de hash |
| D-P2-15 | Hash: estrutura e tamanho do bucket | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-16 | Hash: número de buckets N e fator de carga | decidida | Funções de hash |
| D-P2-17 | Hash: overflow, skew e controle do fator de carga | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-18 | Índice hash secundário: o que cada entrada guarda e como é feito | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P2-19 | Prefetch: onde o heap e o hash leem blocos antecipadamente | decidida | Configurações da gerência do buffer pool |
| D-P3-01 | Bulk loading (§3.4.4) e uso somente para leitura | decidida | Escopo da B+ e aplicabilidade da manutenção; Campos de ordenação; Ordem das árvores e construção de P3; Demais escolhas |
| D-P3-02 | Chave de ordenação por um único campo da tabela | decidida | Campos de ordenação |
| D-P3-03 | Desempate interno na organização primária NOT UNIQUE | decidida | Campos de ordenação |
| D-P3-04 | Referência física de registro na primária UNIQUE e NOT UNIQUE | decidida | Ordem das árvores e construção de P3 |
| D-P3-05 | Geração e codificação do identificador de desempate | decidida | Campos de ordenação |
| D-P3-06 | Formato compacto dos nós internos e regra dos separadores | decidida | Estruturas dos arquivos e dos cabeçalhos; Ordem das árvores e construção de P3 |
| D-P3-07 | Reutilizar página e codec de P2 nas folhas primárias | decidida | Estruturas dos arquivos e dos cabeçalhos |
| D-P3-08 | Folhas secundárias e páginas auxiliares de referências | decidida | Ordem das árvores e construção de P3 |
| D-P3-09 | Quantidade total do grupo secundário: u32 little-endian | decidida | Ordem das árvores e construção de P3 |
| D-P3-10 | Conteúdo dos metadados da B+ no bloco 1 | decidida | Ordem das árvores e construção de P3 |
| D-P3-11 | Carga densa e correção apenas do último par de páginas | decidida | Escopo da B+ e aplicabilidade da manutenção; Ordem das árvores e construção de P3 |
| D-P3-12 | Construção por níveis, releitura de mínimos e recursos | decidida | Escopo da B+ e aplicabilidade da manutenção; Ordem das árvores e construção de P3 |
| D-P3-13 | Resposta pública de estatísticas estruturais | decidida | Ordem das árvores e construção de P3 |
| D-P3-14 | Convenções das consultas públicas | decidida | Ordem das árvores e construção de P3 |
| D-P4-01 | Escolha do externo no nested-loop | decidida | Demais escolhas |
| D-P4-02 | Tamanho do lote externo do BNL | decidida | Demais escolhas |
| D-P4-03 | Lotes por bytes e fusão final da ordenação externa | decidida | Demais escolhas |
| D-P4-04 | Custo do fetch por RID em todas as organizações | decidida | Demais escolhas |
| D-P4-05 | Igualdade na B+ secundária conta a página auxiliar de RIDs | decidida | Demais escolhas |
| D-P4-06 | `sort_ptrs` também sobre B+ | decidida | Demais escolhas |
| D-P4-07 | Reuso do buffer no fetch do índice secundário | decidida | Demais escolhas |
| D-P4-08 | Reuso do buffer entre as buscas do INL | revista | Demais escolhas |
| D-P5-01 | Execução direta quando o construtor cabe na memória | decidida | Funções de hash; Demais escolhas |
| D-P5-02 | Fan-out limitado e término após três níveis | decidida | Funções de hash; Demais escolhas |
| D-P5-03 | Limite lógico com bfr nos testes isolados | revista | Demais escolhas |
| D-P5-04 | Custo por rodadas uniformes e arredondamento explícito | decidida | Demais escolhas |
| D-P5-05 | Plano vazio por quantidade de registros | decidida | Demais escolhas |
| D-P5-06 | Mínimo de um registro por página para bfr esparso em N1 | decidida | Demais escolhas |
| D-P5-07 | HASH primários incompatíveis não usam reaproveitamento | decidida | Demais escolhas |
| D-P5-08 | Alinhar o lado externo pelo bucket físico | decidida | Funções de hash; Demais escolhas |
| D-P5-09 | Excesso em par alinhado sem novas gravações | decidida | Demais escolhas |
| D-P5-10 | Teto físico de WORK e estatísticas correntes | decidida | Demais escolhas |
| D-P5-11 | Reutilizar ordem e dividir WORK entre os sorts | decidida (revista) | Demais escolhas |
| D-P5-12 | Fusão PK→FK sem acumular grupos | decidida | Demais escolhas |
| D-P5-13 | Custos por entrada do sort-merge | decidida (revista) | Demais escolhas |
| D-P5-14 | Validação com multiconjunto, cache frio e estresse separado | decidida | Demais escolhas |
| D-P5-15 | Sort-merge: dividir WORK ou materializar um lado ordenado | decidida | Demais escolhas |
| D-P5-16 | Política de substituição para os joins da P5 | decidida | Demais escolhas |
| D-P5-17 | Custo da leitura completa de uma B+ no sort-merge | decidida | Demais escolhas |
| D-P6-01 | Número de buckets comum nos pares hash do bucket-join | decidida | Funções de hash |
| D-P6-02 | Memória do buffer constante em bytes no experimento de tamanho de bloco | revista | Tamanhos de bloco; Descrição da base, dos campos e das chaves |
| D-P6-03 | Seeds por tabela e distribuições dos dados | decidida | Descrição da base, dos campos e das chaves |
| D-P6-04 | Ordem física embaralhada por permutação Feistel | decidida | Descrição da base, dos campos e das chaves |
| D-P6-05 | Validação por (contagem, soma de `hash_value` da chave lógica) | decidida | Demais escolhas |
| D-P6-06 | Tipo `INT` (não `INTEGER`) nas chaves do SQLite | decidida | Descrição da base, dos campos e das chaves |
| D-P6-07 | CPF sintético sequencial | decidida | Descrição da base, dos campos e das chaves |
| D-P6-08 | LIST como JSON e DATE como texto ISO na referência SQLite | decidida | Descrição da base, dos campos e das chaves |
| D-P6-09 | Interpretação de "índice secundário clustering" (enunciado §4.2) | decidida | Demais escolhas |
| D-P6-10 | Quais linhas o fator prefetch repete | decidida | Configurações da gerência do buffer pool |
| D-P6-11 | Campos de ordenação: uma variante por organização e coluna de acesso | decidida | Campos de ordenação |
| D-P6-12 | Manutenção (§6.1.1) com a B+ somente leitura | decidida | Campos de ordenação |
| D-P6-13 | Altura da B+ no estimado × medido | decidida | Ordem das árvores e construção de P3; Demais escolhas |
| D-P6-14 | Escala e memória do teste de integração ponta a ponta | decidida | Demais escolhas |
| D-P6-15 | Política de substituição por operação | decidida | Demais escolhas |
| D-P6-16 | Janela da regra de parada das repetições | decidida | Demais escolhas |
| D-P6-17 | Escala final da rodada | decidida | Demais escolhas |
