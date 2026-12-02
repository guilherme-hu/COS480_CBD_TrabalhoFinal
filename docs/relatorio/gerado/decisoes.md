## Índice dos cartões de decisão

Gerado de `docs/decisoes/`: 88 cartões, 0 provisórios. A última coluna diz em que item da seção anterior o cartão é justificado.

| Cartão | Decisão | Status | Item |
| :--- | :--- | :--- | :--- |
| D-P1-01 | Tamanho do bloco de disco e fator de blocagem | decidida | Arquivos de blocos fixos; Registros, páginas e heap |
| D-P1-02 | Técnica de alocação de blocos nos arquivos | decidida | Arquivos de blocos fixos |
| D-P1-03 | Estrutura do cabeçalho do arquivo (Descritor no Bloco 0) | decidida (revista) | Arquivos de blocos fixos |
| D-P1-04 | Gerência de blocos livres e coerência no `free_block` / `fm.free` | decidida (revista) | Arquivos de blocos fixos |
| D-P1-05 | Contadores físicos de leitura/gravação e cabeça de disco global (`_head`) | decidida (revista) | Arquivos de blocos fixos |
| D-P1-06 | Tamanho do Buffer Pool e número de blocos por página | decidida | Arquivos de blocos fixos; Buffer pool |
| D-P1-07 | Repartição do Buffer Pool e Áreas Fixas vs. Autoajustáveis vs. Compartilhadas | decidida | Buffer pool |
| D-P1-08 | Políticas de substituição de página (`LRU` vs. `MRU`) e escolha para os testes | decidida | Buffer pool |
| D-P1-09 | Emprego de *Toss-Immediate* | decidida | Buffer pool |
| D-P1-10 | Fixação de páginas (`pin_count`), preservação de `dirty` e reserva `reserve_work` | decidida | Buffer pool |
| D-P1-11 | Gravação forçada de páginas (*Forced Output*) | decidida | Buffer pool |
| D-P1-12 | Leitura antecipada (*Prefetching*) sem vazamento de `pin`, proteção entre cursores/MRU e arquivos monotipados | decidida (revista) | Buffer pool |
| D-P1-13 | Estresse de sistema: rodada final da bancada em vez de um teste `pytest -m stress` | decidida | Preparação e verificação da bancada |
| D-P2-01 | Marcação dos campos variáveis no registro | decidida | Registros, páginas e heap |
| D-P2-02 | Campos comuns, opcionais e null bitmap | decidida | Registros, páginas e heap |
| D-P2-03 | Campos multivalorados (LIST) | decidida | Registros, páginas e heap |
| D-P2-04 | Campos estruturados e derivados | decidida | Registros, páginas e heap |
| D-P2-05 | Chaves de tamanho fixo que preservam a ordem | revista | Registros, páginas e heap |
| D-P2-06 | Onde se checa o registro maior que o bloco | decidida | Registros, páginas e heap |
| D-P2-07 | Organização dos registros dentro do bloco | decidida (revista) | Registros, páginas e heap |
| D-P2-08 | Registro apagado e compactação dentro do bloco | decidida | Registros, páginas e heap |
| D-P2-09 | Heap: como achar um bloco com espaço (gerência do espaço livre) | decidida | Registros, páginas e heap |
| D-P2-10 | Tamanho do RID (ponteiro para registro do heap e do hash) | decidida | Registros, páginas e heap |
| D-P2-11 | Heap: quando reorganizar o arquivo inteiro | decidida | Registros, páginas e heap |
| D-P2-12 | Catálogo: formato e onde guardar | decidida | Catálogo e hash estático |
| D-P2-13 | Catálogo: quando gravar e forçar | decidida | Catálogo e hash estático |
| D-P2-14 | Hash: a função que escolhe o bucket | decidida | Catálogo e hash estático |
| D-P2-15 | Hash: estrutura e tamanho do bucket | decidida | Catálogo e hash estático |
| D-P2-16 | Hash: número de buckets N e fator de carga | decidida | Catálogo e hash estático |
| D-P2-17 | Hash: overflow, skew e controle do fator de carga | decidida | Catálogo e hash estático |
| D-P2-18 | Índice hash secundário: o que cada entrada guarda e como é feito | decidida | Catálogo e hash estático |
| D-P2-19 | Prefetch: onde o heap e o hash leem blocos antecipadamente | decidida | Buffer pool |
| D-P3-01 | Bulk loading (§3.4.4) e uso somente para leitura | decidida | Árvore B+ |
| D-P3-02 | Chave de ordenação por um único campo da tabela | decidida | Árvore B+ |
| D-P3-03 | Desempate interno na organização primária NOT UNIQUE | decidida | Árvore B+ |
| D-P3-04 | Referência física de registro na primária UNIQUE e NOT UNIQUE | decidida | Árvore B+ |
| D-P3-05 | Geração e codificação do identificador de desempate | decidida | Árvore B+ |
| D-P3-06 | Formato compacto dos nós internos e regra dos separadores | decidida | Árvore B+ |
| D-P3-07 | Reutilizar página e codec de P2 nas folhas primárias | decidida | Árvore B+ |
| D-P3-08 | Folhas secundárias e páginas auxiliares de referências | decidida | Árvore B+ |
| D-P3-09 | Quantidade total do grupo secundário: u32 little-endian | decidida | Árvore B+ |
| D-P3-10 | Conteúdo dos metadados da B+ no bloco 1 | decidida | Árvore B+ |
| D-P3-11 | Carga densa e correção apenas do último par de páginas | decidida | Árvore B+ |
| D-P3-12 | Construção por níveis, releitura de mínimos e recursos | decidida | Árvore B+ |
| D-P3-13 | Resposta pública de estatísticas estruturais | decidida | Árvore B+ |
| D-P3-14 | Convenções das consultas públicas | decidida | Árvore B+ |
| D-P4-01 | Escolha do externo no nested-loop | decidida | Seleção, nested-loop e ordenação |
| D-P4-02 | Tamanho do lote externo do BNL | decidida | Seleção, nested-loop e ordenação |
| D-P4-03 | Lotes por bytes e fusão final da ordenação externa | decidida | Seleção, nested-loop e ordenação |
| D-P4-04 | Custo do fetch por RID em todas as organizações | decidida | Seleção, nested-loop e ordenação |
| D-P4-05 | Igualdade na B+ secundária conta a página auxiliar de RIDs | decidida | Seleção, nested-loop e ordenação |
| D-P4-06 | `sort_ptrs` também sobre B+ | decidida | Seleção, nested-loop e ordenação |
| D-P4-07 | Reuso do buffer no fetch do índice secundário | decidida | Seleção, nested-loop e ordenação |
| D-P4-08 | Reuso do buffer entre as buscas do INL | revista | Seleção, nested-loop e ordenação |
| D-P5-01 | Execução direta quando o construtor cabe na memória | decidida | Hash join |
| D-P5-02 | Fan-out limitado e término após três níveis | decidida | Hash join |
| D-P5-03 | Limite lógico com bfr nos testes isolados | revista | Hash join |
| D-P5-04 | Custo por rodadas uniformes e arredondamento explícito | decidida | Hash join |
| D-P5-05 | Plano vazio por quantidade de registros | decidida | Hash join |
| D-P5-06 | Mínimo de um registro por página para bfr esparso em N1 | decidida | Hash join |
| D-P5-07 | HASH primários incompatíveis não usam reaproveitamento | decidida | Hash join |
| D-P5-08 | Alinhar o lado externo pelo bucket físico | decidida | Hash join |
| D-P5-09 | Excesso em par alinhado sem novas gravações | decidida | Hash join |
| D-P5-10 | Teto físico de WORK e estatísticas correntes | decidida | Hash join |
| D-P5-11 | Reutilizar ordem e dividir WORK entre os sorts | decidida (revista) | Seleção, nested-loop e ordenação |
| D-P5-12 | Fusão PK→FK sem acumular grupos | decidida | Seleção, nested-loop e ordenação |
| D-P5-13 | Custos por entrada do sort-merge | decidida (revista) | Seleção, nested-loop e ordenação |
| D-P5-14 | Validação com multiconjunto, cache frio e estresse separado | decidida | Hash join |
| D-P5-15 | Sort-merge: dividir WORK ou materializar um lado ordenado | decidida | Seleção, nested-loop e ordenação |
| D-P5-16 | Política de substituição para os joins da P5 | decidida | Hash join |
| D-P5-17 | Custo da leitura completa de uma B+ no sort-merge | decidida | Seleção, nested-loop e ordenação |
| D-P6-01 | Número de buckets comum nos pares hash do bucket-join | decidida | Hash join |
| D-P6-02 | Memória do buffer constante em bytes no experimento de tamanho de bloco | revista | Arquivos de blocos fixos |
| D-P6-03 | Seeds por tabela e distribuições dos dados | decidida | Preparação e verificação da bancada |
| D-P6-04 | Ordem física embaralhada por permutação Feistel | decidida | Preparação e verificação da bancada |
| D-P6-05 | Validação por (contagem, soma de `hash_value` da chave lógica) | decidida | Preparação e verificação da bancada |
| D-P6-06 | Tipo `INT` (não `INTEGER`) nas chaves do SQLite | decidida | Preparação e verificação da bancada |
| D-P6-07 | CPF sintético sequencial | decidida | Preparação e verificação da bancada |
| D-P6-08 | LIST como JSON e DATE como texto ISO na referência SQLite | decidida | Preparação e verificação da bancada |
| D-P6-09 | Interpretação de "índice secundário clustering" (enunciado §4.2) | decidida | Árvore B+ |
| D-P6-10 | Quais linhas o fator prefetch repete | decidida | Buffer pool |
| D-P6-11 | Campos de ordenação: uma variante por organização e coluna de acesso | decidida | Preparação e verificação da bancada |
| D-P6-12 | Manutenção (§6.1.1) com a B+ somente leitura | decidida | Preparação e verificação da bancada |
| D-P6-13 | Altura da B+ no estimado × medido | decidida | Árvore B+ |
| D-P6-14 | Escala e memória do teste de integração ponta a ponta | decidida | Preparação e verificação da bancada |
| D-P6-15 | Política de substituição por operação | decidida | Buffer pool |
| D-P6-16 | Janela da regra de parada das repetições | decidida | Preparação e verificação da bancada |
| D-P6-17 | Escala final da rodada | decidida | Preparação e verificação da bancada |
