# P3 — Árvore B+: guia de implementação

Atualizada em 29/11/2026. Destinatário: agente que implementará P3 com Gabriel. **Especificação baseada em D-P3-01 a D-P3-14. PR113 e proteção P2/PR118 já integrados ao main. Esta branch conclui validações das issues51/56/57; §14 registra o estado vigente e prevalece sobre descrições históricas de entregas parciais abaixo. Estimadores dos consumidores, bancada final e fechamento63 continuam separados.** O [guia histórico](../historico/P3_arvore_bplus.md) não é fonte técnica atual.

## 1. Como usar esta especificação

1. Ler os [cartões P3](../decisoes/P3.md) para justificativas e limites; este documento operacionaliza essas escolhas, não cria outras.
2. Antes de usar uma função de P1/P2, conferir no código seu nome, os parâmetros que recebe e o que devolve: [contracts.py](../../cbd/contracts.py), [catálogo P2](../../cbd/files/catalog.py), [codec](../../cbd/records/codec.py), [SlottedPage](../../cbd/records/slotted_page.py) e [buffer P1](../../cbd/storage/buffer_pool.py). As descrições deste plano não substituem essa conferência.
3. Implementar uma unidade pequena de comportamento e seus testes, preservando os formatos aprovados. Não implementar tudo num único passo.
4. **Não preencher uma lacuna com um default silencioso.** Consultar a seção 8; uma proposta não aprovada não pode virar formato persistente. Uma lacuna dependente de nova decisão não impede código independente dela.
5. Quando autorizado a começar código, registrar a primeira versão dos componentes importantes em `ai/P3/raw/` antes de refinar; nunca reescrever raw. Registrar revisão/defeitos conforme AGENTS.md.
6. Ao terminar cada unidade, atualizar este documento e [ESTADO](../../ai/P3/ESTADO.md) com comportamento entregue, provas e lacunas remanescentes. Novas decisões precisam primeiro de aprovação e cartão.

**Código incompleto permitido:** quando Gabriel pedir implementação incremental, partes não decididas podem ter lacunas explícitas. Um método bloqueado pode levantar `NotImplementedError` indicando a lacuna; isso é provisório de desenvolvimento, não a API final de rejeição de manutenção. Não devolver resultados fictícios, não retornar iterador vazio por falta de implementação e não anunciar integração pronta. Evitar alocar/gravar estado persistente antes de descobrir uma lacuna que impede completar a operação. Não conectar uma classe incompleta à bancada como se funcionasse.

## 2. Escopo e responsabilidades

| Caso | Folha | Ordem e leitura |
| :--- | :--- | :--- |
| Primária UNIQUE | Registro completo codificado por P2 | Campo escolhido; duplicata recusada; devolve `(RID, registro)` |
| Primária NOT UNIQUE | ID u32 de 4 B big-endian + registro P2 | `(campo, ID)`; devolve `(RID, registro)` |
| Secundária NOT UNIQUE | Chave codificada + quantidade total + início do grupo | Uma entrada por valor; search devolve RIDs; range devolve `(chave, RID)` |
| Auxiliar do secundário | Um RID do arquivo de dados por slot | Grupos consecutivos por chave; percurso por slots/next limitado pela quantidade total |

- D-P3-01: bulk loading bottom-up, seguido somente por leitura; sem insert/delete dinâmicos, splits/redistribuições/fusões por manutenção. Não implementar reconstrução automática.
- Referência de escopo para implementação e integração: [D-P3-01](../decisoes/P3.md) e seção “Escopo da B+ e aplicabilidade da manutenção” no [relatório](../relatorio/02_opcoes_de_projeto.md). Não inferir do §3.4.4 uma dispensa expressa de §§3.4.3/7.1. D11 mantém mínimos e redistribuição inicial do último par; D12 constrói níveis sem chamar inserção incremental. O recorte limita alterações posteriores, não as invariantes da árvore construída.
- Situação de manutenção dinâmica: excluída deliberadamente por D-P3-01, não uma lacuna de implementação a preencher no fechamento. Na consolidação do relatório, apresentar a escolha, seus motivos e suas limitações; as menções de §§3.4.3/7.1 estão tratadas nas referências acima.
- D-P3-02: um campo da tabela por organização primária. ID auxiliar não é segundo campo escolhido da tabela.
- D-P3-03/05: desempate apenas na primária NOT UNIQUE; contador por árvore na ordem da carga, desde 1 até 2³²−1, sem reiniciar por chave. Gerador em memória; IDs persistidos nas entradas/separadores. Sem próximo contador para futuras inserções.
- D-P3-04: primária UNIQUE e NOT UNIQUE usam RID físico bloco u32 + slot u16, 6 B no formato little-endian de P2. Não gravar cópia do próprio endereço no registro. Após carga, não mover slots/registros de forma que invalide RIDs. Reconstrução pode invalidá-los; índices dependentes precisam ser refeitos.
- D-P3-06: internos compactos compartilhados; D-P3-07: folhas primárias reutilizam P2; D-P3-08: grupos externos compartilhados no secundário.

### Arquivos e interfaces públicas

Mapa previsto na arquitetura existente, agora com componentes parciais e esqueletos: `cbd/files/btree_node.py` (bytes/operações de nós), `btree_core.py` (navegação/construção comum), `btree_file.py` (DataFile) e `btree_index.py` (Index). Separar essas responsabilidades sem criar hierarquias genéricas ou APIs públicas novas para possibilidades hipotéticas. Helpers privados podem ser escolhidos durante a implementação.

| Classe | Chamadas reais do catálogo e contrato |
| :--- | :--- |
| `BTreeFile` | `create(bp, name, schema, spec)` / `open(...)`; atributos `schema`, `spec`, `ptr_size`; `bulk_load(recs)`, `scan`, `search(key)`, `range(lo, hi, lo_inc=True, hi_inc=True)`, `fetch(ptr)`, `encode_ptr`, `decode_ptr`, `stats`, `close` |
| `BTreeIndex` | `create(bp, name, spec, key_field, data)` / `open(...)`; atributo `spec`; `bulk_load(pairs)`, `search(key)`, `range(lo, hi, lo_inc=True, hi_inc=True)`, `stats`, `close` |

As assinaturas completas e retornos são os de contracts.py. `lo/hi=None` indicam extremos abertos. As interfaces existentes também incluem insert/delete/reorganize: sua rejeição/capacidade final está em L05, não removê-las unilateralmente. O código de P4 fecha cursores antecipadamente; implementar iteradores com liberação garantida de recursos.

## 3. Base de P1/P2 a reutilizar

- Configuração adotada: B=4096, uma página por bloco, registros unspanned. Código de P1 permite outros tamanhos; não transformar isso em nova comparação experimental. Calcular limites a partir de B.
- `RecordCodec.encode/decode`: respeitar esquema e campos variáveis/NULL; não alterar o codec. Os bytes do registro são diferentes da representação ordenável das chaves.
- `key_size/encode_key/decode_key`: INT/DATE=4 B, FLOAT=8 B, texto conforme size; encode_key preserva a ordem com os ajustes por tipo. Não comparar diretamente campos numéricos little-endian do registro.
- `SlottedPage`: cabeçalho 10 B, slots de 4 B, `next`, `get`, `insert_at`, `free_space`, `max_record`. Não implementar outra página de registros.
- Catálogo: ordena registros B+ por campo antes da carga e pares `(chave, referência)` para secundários; fornece esquema/spec e arquivo de dados ao abrir. Não assumir que isso resolve validação do conteúdo recebido por uma chamada direta.
- Acesso às páginas sempre pelo buffer; somente storage faz leitura/gravação física. P3 não conta manualmente I/O em substituição a P1.

## 4. Formatos em bytes aprovados

### 4.1 Internos — D-P3-06

Definir `s = quantidade usada de separadores`, `k = tamanho de um separador naquela árvore`.

| Offset | Bytes | Informação |
| :--- | :--- | :--- |
| 0 | 2 | Quantidade de separadores, u16 little-endian |
| 2 | 4 | Bloco do primeiro filho, u32 little-endian |
| 6 + i·(k+4) | k | Separador i, i=0…s−1 |
| 6 + i·(k+4) + k | 4 | Bloco do filho à direita desse separador, u32 little-endian |

Campos consecutivos; sem slots, pai, irmão interno ou cópia local do tamanho da chave. Filho é um bloco inteiro do mesmo arquivo, folha ou interno, nunca bloco+slot. A árvore aberta deve fornecer tamanho/perfil e nível conhecidos; origem persistente/validação desse contexto é L02.

- Primária UNIQUE e secundária NOT UNIQUE: `k = key_size(campo)`.
- Primária NOT UNIQUE: `k = key_size(campo) + 4`; separador = chave ordenável seguida de ID u32 big-endian.
- Separador é o mínimo da subárvore imediatamente à direita; comparação igual segue à direita. O mínimo de um filho interno é o mínimo de sua subárvore, não seu primeiro separador armazenado.
- Uso: `6 + s·(k+4) ≤ B`; `s_max=(B−6)//(k+4)`; fan-out máximo=`s_max+1`.
- Em B4096, k4/8/12: máximos de filhos 512/341/256. Não são ocupação mínima ou preenchimento.
- Exemplo k4, s2: contador nos bytes 0–1; filho0 em 2–5; separador0 em 6–9; filho1 em 10–13; separador1 em 14–17; filho2 em 18–21.

### 4.2 SlottedPage compartilhada — sem alterações em P2

| Offset | Bytes | Informação |
| :--- | :--- | :--- |
| 0 | 2 | n_slots |
| 2 | 2 | free_end |
| 4 | 2 | holes |
| 6 | 4 | next, bloco da próxima página na mesma sequência; zero=fim |
| 10 + 4·i | 4 | slot i: offset u16 + comprimento u16 |

Controle little-endian; diretório cresce do início, entradas ocupam espaço a partir do fim. Ordem lógica é a dos slots; não a ordem física dos bytes. Durante a construção normal sem remoções, holes=0. next das folhas liga folhas; next das auxiliares liga auxiliares, sem cruzar as duas sequências.

### 4.3 Folhas primárias — D-P3-07

- UNIQUE: entrada = bytes de `codec.encode(registro)`.
- NOT UNIQUE: entrada = ID u32 big-endian de 4 B + mesmos bytes do registro. Na leitura, retirar prefixo antes de `codec.decode`.
- Sem segunda cópia da chave, do RID ou do comprimento dentro da entrada. Acessar campo com o codec existente e obter sua chave ordenável; comparar ID depois na NOT UNIQUE.
- Preencher slots em ordem de campo/ID. `insert_at(n_slots, entrada)` permite append lógico; ele não sabe ordenar os dados por conta própria.
- Encaixe pela entrada inteira: máximo de registro `B−14` UNIQUE e `B−18` NOT UNIQUE; em B4096, 4082/4078 B. Erro RecordTooLarge para registro que ultrapasse o limite correspondente. Política aprovada em D11/§4.6: encher até próximo não caber, corrigir só último par se necessário.
- RID público vem do bloco/slot da entrada, inclusive quando a entrada possui prefixo; fetch devolve somente o registro decodificado.

### 4.4 Folhas secundárias e auxiliares — D-P3-08

Folha: SlottedPage, uma entrada por chave, com esta ordem lógica de bytes:

`encode_key(campo, valor) | quantidade TOTAL do grupo | início do grupo (bloco u32 + slot u16)`

**L01 fechada por D-P3-09:** quantidade total u32 little-endian, 4 B, domínio 1…2³²−1; recusar excesso sem wrap. Entrada de `K+10` B: chave em0…K−1, quantidade emK…K+3, bloco u32 LE emK+4…K+7, slot u16 LE emK+8…K+9. Em B4096, máximos físicos de 227 entradas K4 e 185 K8; preenchimento definido em D11/§4.6, ainda sem builder. Isso autoriza o formato, não comprova sua implementação.

Auxiliar: SlottedPage, um `data.encode_ptr(ptr)` por slot, com tamanho `data.ptr_size`. Para os arquivos atuais são 6 B; não reimplementar a codificação do arquivo de dados. Posição inicial bloco/slot aponta para o arquivo do índice; os RIDs armazenados apontam para o arquivo de dados. São contextos diferentes.

Grupos consecutivos por chave, preservando a ordem de entrada dentro do grupo. Catálogo atual ordena também por RID; a consulta não exige pesquisa binária por RID. Não exigir ordem global de RIDs entre chaves distintas.

Procedimento de leitura de um grupo (quantidade decodificada conforme D-P3-09):

1. Receber localização inicial e quantidade total já decodificadas.
2. Ir diretamente ao bloco/slot indicado; não começar no slot 0 se o grupo começa no meio da página.
3. Decodificar e produzir um RID por slot, diminuindo o número restante.
4. Ao acabar a página, seguir next e começar no slot 0 somente se ainda faltarem RIDs.
5. Parar ao produzir a quantidade total, mesmo se houver mais slots/next. Cadeia que acaba antes é inconsistente; não devolver sucesso parcial silencioso. Política exata de exceções/validação é L05.

Auxiliares podem conter fim de um grupo e começo de outro. Não precisam armazenar a chave em cada RID. Em B4096, RID6+slot4 e header10 permitem no máximo 408 RIDs por página; isso não decide preenchimento nem tamanho total do grupo.

### 4.5 Bloco 1 — formato aprovado, implementação pendente (D-P3-10)

Prefixo comum aos três perfis:

`magic_version | profile | key_idx | key_type | key_size | root | height | first_leaf | n_leaf_pages | n_internal_pages | n_leaf_entries`

Somente no secundário, acrescentar `n_aux_pages | n_references`. profile distingue PRIMARY_UNIQUE=1, PRIMARY_NOT_UNIQUE=2 e SECONDARY_NOT_UNIQUE=3; gravar códigos u8 privados de P3, não strings. Os primários compartilham o mesmo formato de metadados, distinguido pelo perfil.

- key_idx: posição desde zero no esquema da tabela; no secundário, esquema de data. key_type/key_size conferidos com o contexto recebido do catálogo; não copiar esquema inteiro. key_size exclui o ID; largura de separador derivada: +4 apenas na primária NOT UNIQUE.
- root/first_leaf são blocos do próprio arquivo, sem slot. height inclui folhas; não acrescentar is_leaf nos nós para substituir a altura.
- n_leaf_entries conta entradas das folhas: registros nos primários, chaves distintas no secundário. n_references conta todos os RIDs auxiliares; não presumir igualdade ao total da tabela se NULL foi excluído.
- Contagens por classe são resumos para estatísticas, não listas de endereços. Não duplicar high_water/livres/B de P1 nem contador de próxima inserção/ID. data.ptr_size e seus codecs continuam vindo do arquivo de dados.
- Ler meta via buffer ao abrir e manter contexto no objeto; não introduzir leitura automática do bloco1 a cada consulta. Conferência de chave/perfil não garante detectar alterações arbitrárias do resto do esquema ou associação errada do arquivo de dados.
- **D10 complementada e L02 fechada como decisão:** magic_version=`BPT1`. Header primário de32 B, formato `<4sBHBHIHIIII`; secundário de40 B, formato `<4sBHBHIHIIIIII`. Números sem sinal LE, sem alinhamento/padding implícito. Pode implementar este formato; não confundir com create/open já funcionando. Os esqueletos ainda citam L02 por implementação pendente.

| Offset | Campo | Bytes |
| :--- | :--- | :--- |
| 0 | magic_version | 4 |
| 4 | profile | 1 |
| 5 | key_idx | 2 |
| 7 | key_type | 1 |
| 8 | key_size | 2 |
| 10 | root | 4 |
| 14 | height | 2 |
| 16 | first_leaf | 4 |
| 20 | n_leaf_pages | 4 |
| 24 | n_internal_pages | 4 |
| 28 | n_leaf_entries | 4 |
| 32 | n_aux_pages — só secundário | 4 |
| 36 | n_references — só secundário | 4 |

key_type: INT1, FLOAT2, DATE3, CHAR4, VARCHAR5; zero/desconhecidos inválidos. Definir tabelas privadas explícitas a partir de FType, sem derivar códigos da ordem do Enum. O catálogo usa OrgSpec/IndexSpec e Field/FType; **não enviar códigos privados por contratos nem alterar catálogo**. Tradução/conferência fica em P3. `Catalog._attr_row` persiste FType.value textual, não esta numeração.

Estado vazio: identificação/perfil/chave preenchidos, root=height=first_leaf=0 e todas as contagens0; só bloco1 de usuário, sem folha reservada. Não chamar descida/pin(0); scan/search/range retornam sem produzir entradas. O zero indica ausência, não descritor P1. Secundário pode estar vazio se todos os valores foram excluídos por NULL.

Abrir: conferir BPT1/códigos/contexto da chave/perfil, domínio e coerência local vazio/não vazio; ValueError em meta incompatível/corrompida, sem vazamento de pin/descritor. Não vazio: root/first_leaf >=2, altura/folhas/entradas positivas; altura1 exige root=first_leaf, uma folha e nenhum interno; altura maior exige internos e raiz distinta da primeira folha. Secundário não vazio exige auxiliares/RIDs e total de RIDs >= chaves. Não percorrer árvore inteira na abertura nem usar n_blocks como maior endereço: P1 confere blocos quando acessados. Não detectar toda corrupção ou mudança de esquema por este resumo.

Valores fora do domínio não podem truncar/wrap. Resto da página fora do cabeçalho não contém campos novos a interpretar. Publicação/falhas da carga seguem D12/§4.7 e estatísticas finais L05; não inferir garantia transacional de BPT1.

Critérios para testes futuros: ida/volta dos três perfis; resumo persistido versus páginas reais; raiz folha/interna; key_idx2 no esquema `(dre,nome,cr)`; chave/perfil incompatíveis; duas chaves e cinco referências; NULL fora do secundário; leitura meta fria contada e pins liberados. Bytes/offsets acima já aprovados podem ser oráculo dos testes; validar resultado independentemente do escritor.

### 4.6 Preenchimento denso e correção do fim — D-P3-11

Política fixa na carga, não fator experimental. Sem reserva90% para inserções futuras: acrescentar até próximo não caber. Só corrigir o último par do nível/sequência se o último grupo estiver abaixo do mínimo. Não distribuir todas as páginas igualmente, nem confundir árvore balanceada (mesma profundidade das folhas) com igual ocupação.

| Componente | Máximo/garantia | Mínimo não raiz e correção |
| :--- | :--- | :--- |
| Interno | F de D06, número de filhos | m=ceil(F/2). Se último r<m, repartir últimos F+r filhos em floor/ceil da metade; demais grupos ficam cheios |
| Folha secundária | C_s=floor((B−10)/(K+10+4)), exigir>=1 | m=ceil(C_s/2). Mesma correção do último par por contagem de entradas fixas |
| Folha primária, ambos os perfis | I0 UNIQUE/I4 NOT UNIQUE; E=min(codec.max_size+I,B−14); C_g=floor((B−10)/(E+4))>=1 | m=ceil(C_g/2). Encher pelos bytes reais, SEM limitar entradas a C_g. Se último r<m, transferir exatamente m−r entradas do fim da penúltima para início da última, mantendo ordem/IDs |
| Auxiliar | Encaixe por bytes e data.ptr_size;408 RID6/slot4 em B4096 | Sem mínimo de nó; última pode ter qualquer quantidade positiva. Sem auxiliares se zero RIDs |

C_g é cota garantida de pior caso por esquema/perfil, não máximo efetivo de registros por página. Prova em D11: uma página encerrada tem>=C_g entradas; a última corrigida fica com m, que sempre cabe; a anterior conserva>=C_g−m+1>=m. Não tentar igualar contagens variáveis, não prometer50% dos bytes nem usar C_g como bfr medido. Para aluno codec.max_size838: ambos os perfis têm C_g4/m2; primária fixa usa a mesma fórmula, sem outro layout. m não precisa ser persistido no bloco1: derivar de schema/codec/B e perfil.

Exceções de raiz: uma folha não vazia pode ter menos que m; raiz interna2…F filhos. Se um nível tem apenas um filho, usar esse filho como raiz em vez de criar interno de um filho. Vazio segue D10. Ex.: internos [341,341,1]→[341,171,171]; folhas secundárias K8 [185,185,75]→[185,130,130]; primária C_g4, último par4/1→3/2, podendo o doador ter mais entradas reais.

Finalizar correção das folhas ANTES de construir seus pais; fazer o mesmo em cada nível interno antes do superior. Separadores/minimos vêm dos grupos finais. Preservar os IDs já atribuídos e finalizar folhas compactas, sem slots apagados/holes; não usar tombstones para mover entradas. Só depois fixar RIDs externos e criar secundários. Não mover registros depois de publicar árvore pronta. Corrigir não altera n_leaf_entries nem cria página extra para resolver o último grupo; não altera domínio/formato dos RIDs. Estratégia de releitura, áreas/pins e falhas definida posteriormente em D12/§4.7; implementação pendente. Erros públicos/stats finais são L05.

Oráculos futuros: limites de cada formato, teste do mínimo de TODA página não raiz, caudas r<m/r=m/r>m, C_g1, registros variáveis grandes/pequenos, nenhuma folha vazia, raiz exceção, ordem/IDs e ponteiros preservados, níveis/separadores após correção. Não escrever assert de50% de bytes para folha primária. Esta seção especifica construção; não é código já entregue.

### 4.7 Construção por níveis e recursos — D-P3-12 / L04 fechada

Especificação operacional para os três perfis; ainda sem builder. Justificativas e alternativas no cartão D12.

1. Pré-condição: arquivo P3 vazio válido, apenas meta de usuário, sem livres/resíduos. Recusar recarga antes de alterar qualquer página. Consumir entrada ordenada sem `list(recs)` extra ou coleção integral de grupo. Ordenação/materialização upstream de Catalog.load_table/_fill continua existindo; não alegar memória limitada de ponta a ponta.
2. Construir folhas/auxiliares com os formatos aprovados, preservar ordem e IDs. Guardar estado local dos escritores (bloco/slot/quantidade) e dos últimos dois nós. Encerrar/corrigir folhas pela regra §4.6 antes de criar pais. Não publicar RIDs antes da posição final.
3. Enumerar folhas finais pela cadeia next, não por intervalo físico no secundário. Ler primeiro slot lógico para recuperar mínimo completo conforme perfil. Pais recebem bloco do filho e mínimo; separador é mínimo do filho à direita.
4. Para cada próximo nível, enumerar internos do nível anterior pelo intervalo consecutivo de blocos alocados para ele. Alocar cada nível sem intercalar outras alocações; conferir consecutividade dos bnos devolvidos por P1, em arquivo fresco sem livres. Manter apenas início/fim/quantidade/altura do nível; sem diretório global nem campos persistidos novos. Para mínimo de um interno, seguir child0 até folha, soltando o pin de leitura antes da próxima descida. Nunca usar seu primeiro separador como mínimo.
5. Antes do nível superior, reparar o último par do atual. Copiar os mínimos de ligação necessários antes de fixar o par; somente listas locais de no máximo dois nós/páginas. Não manter todos os descritores em RAM nem gravar arquivo temporário de descritores. Se só houver um filho, ele é raiz; vazio e uma folha seguem D10.
6. Área por página, conforme arquitetura §3.3: folhas primárias DATA; meta e internos primários INDEX; meta/internos/folhas/auxiliares secundários INDEX. Nunca trocar área de bloco já residente. CATALOG é de P2. Sem allow_prefetch nos arquivos P3: primária heterogênea, versão secundária também sem prefetch automático. Sem alteração das capacidades/políticas globais.
7. Construção com no máximo dois pins próprios simultâneos. Para expandir auxiliar, suspender/desfixar escritor de folha se haveria terceiro pin; guardar só contexto escalar e retomar depois. Correção de par usa dois pins; gravação meta ocorre sem pins de nós. Validar capacidade disponível por área antes de iniciar; tratar falha por pins externos mesmo após conferir capacidade nominal. Um iterador de entrada externo pode possuir pins próprios; não incluí-los fraudulentamente na garantia P3. Memória local inclui overhead Python e não se resume a 2B.
8. Em qualquer saída/erro, liberar pins em finally; marcar escrita dirty, copiar bytes/decodificar antes de liberar views. Falha ordinária numa tentativa iniciada vazia: descartar frames próprios via bp.drop_file após unpin, delete/create pelo FileManager e reconstituir meta vazio no buffer, mesmo nome/configuração e novo fid. Não tocar arquivo fonte/outros índices. Falha de limpeza invalida objeto e informa ambas as falhas; sem retry/sucesso fictício. Não reconstruir automaticamente árvore já publicada.
9. Persistir raiz/altura/contagens finais após concluir árvore. Sem garantia de atomicidade contra crash nem entre vários índices/catálogo; L05 coordena esse limite. Não escrever novo campo de estado em BPT1. Ler/gravar bytes de todos os blocos, mesmo na preparação, exclusivamente via buffer.

Critérios de teste do futuro builder: comparar árvore com referência ordenada, mínimos em cada altura, folhas secundárias intercaladas, grupo atravessando várias auxiliares, último par reparado, contiguidade verificada, pico de pins<=2 próprios, áreas corretas, falhas durante cada fase/limpeza, fonte preservada e nenhum pin/view escapando. Pré-processamento de P2 ainda usa RAM; orçamento adicional local é escolha P3 e não regra inventada do PDF para toda preparação. Reler mínimos aumenta solicitações/I/O de preparação; resetar buffer e contadores antes de medir consultas conforme bancada.

## 5. Comportamentos a implementar e dependências

| Componente | Passos / invariantes | Dependências / partes pendentes |
| :--- | :--- | :--- |
| Bytes dos internos | Ler/escrever contador, primeiro filho, pares; conferir offsets/limites; comparar separadores completos | Não precisa de meta persistida em testes isolados que forneçam k e contexto explicitamente |
| Entradas primárias | Codificar/decodificar os dois formatos; extrair chave/ID; aplicar limites; preencher SlottedPage mantendo ordem | Não precisa de escolha de preenchimento para testar entradas/páginas isoladas |
| RID público e fetch de página | Reproduzir formato P2, localizar slot, remover prefixo quando aplicável e decodificar registro | Objeto de arquivo persistente e tratamento de referências inválidas dependem L02/L05 |
| Percurso descendente | Em cada interno, escolher filho pela comparação completa e igualdade à direita; usar nível para interpretar página | Perfil e altura fornecidos pelo chamador em teste; abertura real depende L02 |
| Igualdade/faixas primárias | Procurar início da faixa pelo campo; na NOT UNIQUE incluir/excluir todos os IDs de uma chave conforme os limites; seguir next até fim da faixa | Não inventar sentinelas persistidas; representação exata dos limites em memória e validação em L05 |
| Scan primário | Percorrer folhas em ordem e emitir `(RID, registro)` sem vazar views; preservar identidade dos slots | Primeira folha/árvore vazia de L02; recursos em D12, iteradores/API final L05 |
| Leitura auxiliar | Procedimento da seção 4.4, retornando referências sem interpretar registros de dados | Formato da entrada fechado D09; pins em D12 e política final de erro L05 |
| Construção das folhas | Receber entradas ordenadas; IDs na primária NOT UNIQUE; ligações para a frente; limites de entrada | D11/D12 aprovadas, implementar §4.6–4.7 |
| Construção do secundário | Agrupar chaves iguais sem materializar implicitamente lista ilimitada; registrar primeiro slot e quantidade; gerar folhas distintas do fluxo auxiliar | D09/D11/D12 aprovadas; implementar fluxo local §4.7 e validar recursos |
| Construção dos níveis internos | A partir dos filhos, representar cada mínimo e bloco; construir de baixo para cima até raiz | D10/D11/D12 aprovadas; implementar releitura e níveis §4.7 |
| create/open/close | Implementar chamadas reais do catálogo; persistir/reabrir o mesmo formato; limpar recursos | L02: não gravar um bloco1 inventado para declarar create/open prontos |
| stats/recusa de manutenção | Cumprir forma consumida pelo catálogo/P4; recusar operações antes de alteração parcial | L05; não copiar expectativas de manutenção do guia antigo |

A organização dos helpers privados não é outra API pública. Não criar um motor genérico separado para cada layout nem três implementações de internos. Também não pressupor que toda operação já esteja implementada só porque existe uma assinatura.

## 6. Buffer, recursos e integração

- Usar `bp.page(fid,bno,ptype)` para escopo de leitura quando apropriado ou pin/unpin em try/finally; `bp.new_page` devolve página fixada e dirty; liberar a página mesmo em erro.
- Marcar alterações dirty. SlottedPage não faz isso; usar Page.mark_dirty ou unpin(dirty=True) conforme operação real de P1.
- `SlottedPage.get` retorna memoryview da página, não registro independente. Não devolver view após liberar pin; copiar bytes quando forem sobreviver ao pin ou sofrer movimentação por compactação/inserção.
- Fechar iteradores quando o consumidor abandona a consulta; não depender da coleta de lixo para unpin.
- Sem acesso direto a fm.read/write; metadados de P3 também passam pelo buffer. Bloco0 permanece exclusivo de P1.
- Mapeamento de áreas e limite de dois pins próprios na construção aprovados em D12/§4.7. Implementação e integração dos iteradores ainda pendentes; não adotar prefetch do guia antigo.
- Catálogo de P2 precisa recusar carga incremental B+ e Table precisa barrar mutações incompatíveis antes de alterar dados/índices, inclusive heap/hash com secundário B+ somente leitura. Gabriel priorizou recusa direta em P3 e retirada das variantes antigas; não alterar Table/P2 nesta entrega.
- `cbd/exec/access.py::fetch_cost` ainda cobra altura da árvore para qualquer BTREE; alinhar o estimador de P4 ao fetch físico direto de D-P3-04. Comentário Ptr em contracts.py também prevê chave/seq. O repasse de Ptr em execução já é opaco.
- P6 ainda prepara variante incremental e outros fatores históricos; sua presença no código não altera D-P3-01. A integração da bancada não é entregue por stubs.

## 7. Estatísticas públicas — D-P3-13 implementada e testada na branch

Retornar um novo `dict[str, int]` a partir da meta D10 já carregada e de `fm.n_blocks(fid)`, sem pin, leitura/gravação, incremento de requests ou chamada a Catalog.analyze. Exigir arquivo aberto/válido e carga finalizada. Não expor contagens de tentativa parcial como resumo pronto; usar as verificações locais de coerência com D10/D12. Código público de stats implementado; testes conferem zero I/O, contagem independente e catálogo. Consultas D14 também implementadas; ver §11 e testes reais.

| Chave | Origem / semântica |
| :--- | :--- |
| blocks | fm.n_blocks do próprio arquivo: meta+folhas+internos+auxiliares, sem bloco0 nem arquivo de dados externo |
| records | n_leaf_entries: registros nos dois primários, chaves distintas no secundário |
| levels | height, incluindo folhas; vazio0 |
| leaf_blocks | n_leaf_pages |
| overflow_blocks | n_aux_pages no secundário;0 nos primários; não criar outro contador |
| buckets | 0 nos três perfis |
| meta_blocks | 1 nos três perfis, inclusive vazio |
| internal_blocks | n_internal_pages; complemento P3 |
| references | n_references no secundário,0 nos primários; complemento P3 |
| level_i_blocks | Nós em cada nível existente i=1…height, raiz1/folhasheight; complemento P3. Vazio não tem estas chaves |

Para níveis: começar no número REAL de folhas, repetir `(filhos+F−1)//F` até1 e inverter a sequência. D11/D12 enchem por F e corrigem só a cauda sem mudar a quantidade de páginas; conferir altura e soma interna com meta. Não usar esta recorrência para outra política de carga nem inferir folhas a partir de capacidade máxima de registros variáveis. Não persistir novo vetor/bloco/campo para stats.

As sete chaves mínimas já são consumidas conforme a arquitetura §6.3. internal_blocks/references/level_i_blocks são informações adicionais de conferência e relatório, **não dependências novas dos algoritmos P4/P5**: o código atual não as consulta. A bancada pode registrá-las no dicionário, mas não alegar que seus gráficos já as usam. Documentar as extensões em P3; preservar contratos, assinaturas e código dos colegas.

Catalog.analyze continua calculando n, tamanho médio, bfr e valores distintos pelos registros; para B+ primária seus blocos de dados são leaf_blocks. Não incluir internos/meta no bfr nem refazer a análise na função stats. I/O por operação continua exclusivamente com P1. references pode diferir do total da tabela por exclusão de NULL do secundário.

Testes implementados em test_btree_stats.py: vazio/raiz-folha/multinível nos três perfis, contagens por ponteiros/slots independentes da recorrência, coerência de todos os totais, três chaves/100 RIDs e NULL excluído, reabertura, nenhum pin retido. Snapshot antes/depois de stats deve ter zero I/O/requests mesmo com buffer limpo. O percurso de auditoria fica nos testes de corretude P3, fora das medições P6. Provar Catalog.load_table→analyze e reabertura; isso não implementa search/range/fetch públicos.

## 8. Lacunas controladas — estado de fechamento das decisões

| ID | Falta decidir | Não fazer antes de fechar |
| :--- | :--- | :--- |
| L01 — Contador secundário — FECHADA | D-P3-09: u32 LE de 4 B, domínio1…2³²−1; formato K+10 B | Implementar formatos L01/L02; implementar D12 e fechar L05; não confundir decisão com código entregue |
| L02 — Bloco1 e abertura — FECHADA como decisão | D-P3-10: BPT1,32/40 B, códigos privados, vazio sem folha e validação básica; §4.5 | Implementar e testar create/open/bytes; não alegar garantia de carga/publicação ou stats finais (L04/L05) |
| L03 — Preenchimento/ocupação — FECHADA como decisão | D11/§4.6: encaixe denso e correção só do último par; mínimos exatos fixos e conservador por esquema nas primárias; raiz e auxiliares com regras próprias | Implementar/testar regra aprovada; construção/recursos aprovados em D12, API final L05 pendente |
| L04 — Construção e memória — FECHADA como decisão | D12/§4.7: reler mínimos, percorrer níveis finais, estado local, áreas e dois pins próprios; limpeza de tentativa vazia | Implementar/testar a estratégia; não confundir com ordenação externa de ponta a ponta ou publicação transacional; L05 ainda aberta |
| L05 — Comportamento compartilhado — IMPLEMENTADO no escopo aprovado | Stats D13/leituras D14 e proteção antecipada Table/Catalog (P2/PR118) implementadas. Issue51 retira o esqueleto sem consumidores expected_height; validação estrutural não é previsão genérica por registros | Manter recusas explícitas. Alinhar custos com consumidores e bancada; não prometer atomicidade geral ou estimativa inexistente |

O estado de L02 pertence ao item do grupo 4 no Notion, não impede aprovar o formato dos nós/folhas. Com L01 fechada, o formato dos internos e das três folhas está decidido; metadados, preenchimento e construção continuam itens separados. Implementação e decisão têm estados separados. A lista é um checklist de dependências, não compromisso de cinco novas discussões extensas: podemos fechar convenções relacionadas juntas.

## 9. Sequência incremental e critérios de entrega

### Estado executável atual — carga persistente D09–D12

| Componente | Implementado e verificado | Ainda não entregue |
| :--- | :--- | :--- |
| `btree_node.py` | Internos D06, entradas primárias D07, `_SecondaryEntries` D09 e `_TreeMeta` D10; códigos/offsets e limites | API pública final de referências/limites não pertence a estes codecs |
| `btree_core.py::_TreeStorage` | Criar/abrir/fechar, validar contexto/meta/contagens locais; preservar descritor já aberto em tentativa rejeitada; limpeza D12 | Sem transação contra crash ou coordenação de múltiplos índices |
| `_SlottedWriter` e `build_parents` | Fluxo local, correção final D11 e releitura por níveis D12; mínimos via child0; conferência de níveis internos contíguos; áreas e pins | Não existe inserção incremental nem split/delete dinâmicos |
| `BTreeFile` | create/open/bulk_load/scan/height/close; geração de IDs, UNIQUE recusa duplicatas; entrada fora de ordem recusada; recarga não apaga árvore pronta | search/range/fetch e stats implementados D13/D14; estimativa/alinhamento seguem pendentes |
| `BTreeIndex` | create/open/bulk_load/close; grupos por chave, auxiliares compartilhadas/encadeadas; leitor privado de grupo com parada exata | search/range e stats implementados D13/D14; integração da bancada ainda pendente |
| Manutenção direta P3 | insert/delete/reorganize da primária e insert/delete do secundário recusam com NotApplicable antes de I/O (D01, confirmação de Gabriel nesta etapa) | Não alterar Table/P2 nesta entrega nem criar interface geral de capacidades; não há garantia de recusa antecipada na tabela composta |
| Altura da construção | height/stats informam altura persistida; testes51 conferem por filhos e cadeia de folhas, independentemente da altura declarada | expected_height removido como esqueleto sem consumidores, por escopo aprovado da issue51; sem previsão genérica por n_records/fill |

**Evidência:** `tests/test_btree_node.py`, `test_btree_partial.py`, `test_btree_build.py`: formatos literais, P1/P2 reais, scans/reabertura, árvore de quatro níveis com cauda interna corrigida, folhas primárias variáveis, IDs/RIDs, grupo iniciado no meio e atravessando auxiliares, contagens/ordem, pico de dois pins, limpeza/retry e objeto invalidado se limpeza falhar, manutenção recusada sem I/O. Estresse próprio usa seed120926, doze cargas variáveis e secundário em vários níveis com blocos pequenos. Blocos pequenos são casos de teste, não fatores da bancada oficial4096 B.

**Integração comprovada nesta branch:** catálogo/analyze/reabertura e test_access real passaram. tests/integration/test_p3_monitor.py exercita seleções P4 e joins P4/P5 com três perfis B+, resultados contra SQLite, abandono/erro de cursores e SMJ com M3. Custo SMJ de dois percursos completos medido60, estimador atual62; alinhar P5. Não confundir estes testes com execução da matriz completa de P6. Issues#114/#115 cobrem bulk-only e4096 B; relatório ainda falha em dois testes por decisões P3 ausentes/índice antigo.

**Registro bruto:** `ai/P3/raw/*_v1.py` permanece intacto. Os quatro `*_v2.py` preservam a primeira geração desta etapa, anterior à correção de abertura compartilhada; são evidência, não módulos importados pelo produto. Testes de stubs de create/open/bulk foram substituídos por testes de comportamento real; stubs ainda existentes permanecem testados como lacunas.

### Próximas entregas

| Entrega | Estado | Evidência necessária |
| :--- | :--- | :--- |
| Formatos e construção persistente | Implementada nos limites acima | Testes de construção/reabertura, recursos e falhas; revisão independente |
| Estatísticas públicas | Implementada/testada na branch | tests/test_btree_stats.py: resumo sem I/O, contagem independente e ciclo completo pelo catálogo |
| Acessos públicos | Implementados/testados D14 na branch | test_btree_reads: igualdade/faixas/fetch, limites, referências, reabertura, cursores e custos frios |
| Integração P2/P4/P5/P6 | Catálogo/monitor testados; bancada pendente | test_p3_monitor e catálogo reais passaram; alinhar estimadores, issues#114/#115 e relatório antes da matriz oficial |

### Verificação por comportamento

- Comparar multiconjuntos de registros, não apenas contagem; UNIQUE recusa valores repetidos e NOT UNIQUE preserva todas as ocorrências.
- Testar igualdade/faixas com extremos abertos, inclusivos/exclusivos, chave ausente e duplicatas atravessando folhas/níveis. Confirmar propagação de mínimos no builder.
- No secundário, verificar ausência de chave repetida e equivalência entre RIDs devolvidos e registros do arquivo de dados. Testar fronteira de grupo/página sem vazar grupo seguinte.
- Conferir RID→fetch antes/depois de reabrir; não prometer estabilidade após reconstrução.
- Toda operação/iterador, inclusive erro/abandono, termina sem pins vazando. Operação não suportada não pode modificar parte da tabela.
- Medições com pilha real e cache frio; custos esperados calculados e explicados. Separar página de folha, interno, auxiliar e meta. Níveis aplicáveis e suíte completa antes de declarar entrega pronta, conforme AGENTS.md.
- Antes de cada etapa, definir casos de borda relevantes; não escrever testes que apenas copiem a implementação.

## 10. Fontes e acompanhamento

Os cartões D-P3-01…14 contêm as justificativas: enunciado vigente, SKS §§13.2.2,14.3.1,14.3.5,14.4.1,14.4.4 e E&N §§17.1.3,17.3.2,17.6.1–2, mais decisões/código de P1/P2. Arquitetura/contratos existentes definem consumidores; divergências estão explicitadas acima, não resolvidas por copiar o guia antigo.

[Mapa de decisões no Notion](https://app.notion.com/p/4269ab021b6d81508de1d7317021236f): mesmos 23 itens/cinco grupos, com estado da decisão separado da implementação. A entrega parcial acima não aprova as lacunas; o estado executável deste documento é mais específico que o estado amplo de decisão no mapa.

## 11. Consultas públicas — D-P3-14

Implementados search/range/fetch nos contratos existentes, com convenções do cartão D14. selected_entries recebe limites codificados apenas do campo; acrescenta sentinela de ID só na descida NOT UNIQUE, compara campo nas folhas e devolve cópia de entrada/RID. Não materializar respostas nem grupos completos. Sem lo, usar first_leaf; faixa inválida/vazio não pede página. Secundário decodifica valor e percorre exatamente count referências desde start, fechando explicitamente cursor auxiliar e cursor folha em finally. fetch primário valida intervalo das folhas contíguas e slot; não descender pela raiz. Não aceitar meta/interno como RID de registro. Erros de codec propagam antes de qualquer leitura.

Provas: igualdade/faixas dos três perfis; extremos/NULL/tipos/NaN; duplicatas10000/100; VARCHAR acentuado; fetch e reabertura; zero pins após abandono/erro; custos frios; P4 seleções e P5 joins reais. Table/Catalog já têm proteção antecipada por P2/PR118; não há pendência de implementar expected_height (§14).


## 12. Próximos passos após esta entrega

1. Item14 conferido: limites e erros já definidos por D06/D07/D09/D10/D14; test_btree_input_limits.py acrescenta fronteiras/excesso e efeitos colaterais. Nenhuma alteração de produção ou decisão adicional necessária.
2. Política dos itens21/22 implementada por P2 no PR118 e integrada ao main; issue116 fechada. P3 mantém recusas diretas; não alterar Table nesta entrega.
3. PR113 integrado ao main. Concluir validação51/56/57 conforme §14 e alinhar estimadores de leitura com P4/P5.
4. Acompanhar P6 nas issues#114 (bulk-only) e#115 (4096 B), depois executar a bancada oficial e atualizar relatório. Issues antigas de manutenção precisam adequação explícita, não fechamento como recurso implementado.


## 13. Conferência do item14 e relatório — 29/11/2026

Os limites existentes são: registro P2 até B−14 na primária UNIQUE e B−18 na NOT UNIQUE (o prefixo ocupa4 B); folha secundária K+10 por entrada, com slot4 e cabeçalho10; interno exige ao menos dois filhos. Em B4096, K máximo do secundário4072; separador completo máximo4086, logo campo máximo4086 UNIQUE ou4082 NOT UNIQUE. São limites de formato, não escolhas novas.

Testes públicos em test_btree_input_limits.py conferem fronteira exata/+1, rejeição maior, criação recusada sem arquivo/I/O, carga com falha após registro anterior seguida de limpeza/retry e preservação de dados de origem do índice. Tipos/NaN e contexto de abertura permanecem em test_btree_reads/build. Código de produção não precisou alteração.

O capítulo2 do relatório foi alinhado aos cartões D01–D14 e o índice gerado atualizado. Removidas as hipóteses antigas de ID8/fill90%/split-fusão; preservadas as escolhas dos colegas e os ajustes pendentes de P6 em#114/#115. Não apresentar essa sincronização documental como rodada experimental concluída.

## 14. Validação final51/56/57 — especificação vigente

Gabriel atualizou os critérios das três issues e autorizou sua execução. A branch
`p3/51-validacao-bulk-custos-estresse` parte do main03ef9ef, com PR113/118.
Não há novo formato, manutenção dinâmica ou mudança de contratos.

### 14.1 Construção e altura (#51)

Retirar `expected_height(n_entries, fanout, fill)` e `_pending`, usados apenas
pelo teste de esqueleto; nenhum consumidor de produção os chama. O campo JSON
opcional `expected_height` de compare_cost é independente dessa função e fica
intacto. height/stats continuam informando altura real, sem I/O adicional.
Não estimar folhas a partir de n_records: registros variáveis não têm essa relação
fixa. Também não introduzir fill configurável.

Em `tests/test_btree_validation.py`, auditar a cadeia de folhas e depois os filhos
dos internos. Reconhecer folhas pelo conjunto descoberto por next, não por
meta.height; verificar profundidade uniforme, alcance único, ordem de folhas,
separadores iguais ao mínimo do filho direito e mínimos D11. Só depois comparar
com metadados/stats e com o número de páginas por nível da carga densa.
Casos0/1/1600 nos três perfis, antes/depois de reabrir, mais limpeza/retry de
entrada desordenada no secundário e testes primários já existentes.

### 14.2 Custos (#56)

Janela começa com objetos abertos: primeiro flush/clear, depois zerar contadores.
A abertura/bloco1, construção e auditoria estão fora. A medição usa P1 real,
sem inspeção auxiliar durante a janela. Cada cenário confere zero escritas e pins.

| Cenário controlado | Leituras esperadas | Medidas | Prova |
| --- | --- | ---: | --- |
| Primária UNIQUE altura4, busca presente | 3 internos +1 folha =4 | 4 | test_btree_reads::test_primary_deep_cold_costs |
| Primária NOT UNIQUE mesmo caso | 3 internos +3 folhas de fronteira/resposta =6 | 6 | Mesmo teste; não afirmar custo6 para toda busca |
| Fetch primário por RID | 1 folha | 1 | Mesmo teste, sem descida |
| Faixa seis respostas, uma por folha | UNIQUE3+6=9; NOT UNIQUE3+8=11 | 9 / 11 | Mesmo teste; duas fronteiras no segundo perfil |
| Percurso completo442 folhas | 442 | 442 | Mesmo teste, first_leaf dispensa internos |
| Secundário multinível com grupo pequeno | 2 internos +1 folha +1 auxiliar =4 | 4 | test_secondary_multilevel_public_ranges_reopen |
| Secundário de uma chave/1000 RIDs | 1 folha +3 auxiliares =4 | 4 | test_secondary_index_cost_separate_from_primary_fetch |
| Recuperar um registro do heap por RID | 1 página DATA separadamente | 1 | Mesmo teste, janela própria |

Auxiliar: header10, RID6+slot4 ->408 por bloco4096;1000 RIDs exigem3 páginas.
As fórmulas são para esses percursos/cache frio, não médias de toda carga.
Busca secundária devolve RIDs; buscar registros na organização primária é custo
adicional. Estimadores P4/P5/P6 não são alterados por estes testes.

### 14.3 Estresse e comparação (#57)

`test_large_seeded_bulk_queries_and_reopen`: seed29005157,12000 registros por
perfil, CHAR200/INT/VARCHAR700, B4096 e dois frames por área. Entrada embaralhada
e ordenada pelo oráculo; cenário NOT UNIQUE com5000 repetições de uma chave.
Conferir estrutura/minimos, registros completos, RIDs, buscas presentes/ausentes,
faixas abertas/fechadas e reabertura. No secundário usar heap real, conferir cada
RID por fetch e grupos longos atravessando auxiliares. As listas/dicionários de
oráculo pertencem aos testes, não ao operador ou a uma medição de memória P3.

`test_raw_v2_vs_current_rejected_open_stress`: carregar snapshotsv2 sem editá-los,
verificar hashes e restaurar módulos de Python. Mesma carga de3000 registros e
até100 ciclos de abertura incompatível seguida de scan/fechamento/reabertura.
A versão bruta perde o objeto válido no primeiro ciclo; a atual preserva todos.
O ganho demonstrado é de corretude, sem alegar melhora de altura/ocupação/tempo.
Não é crash recovery nem estresse global de todos os módulos.

### 14.4 Resultado e mapa de aceite

29/11/2026, UTF-8: suíte sem stress948 passaram/1 ignorado/63 desmarcados;
conjunto P3+monitor+proteção P2, incluindo stress próprio:136 passaram.
Não somar rodadas. Revisores independentes de testes, I/O e contratos não
encontraram defeitos concretos. Sem estresse global de outros módulos.

| Issue | Critério | Evidência |
| --- | --- | --- |
| 51 | Três perfis0/1/multinível, altura e estrutura | test_three_profiles_empty_single_and_multilevel; audit; stats existentes |
| 51 | Fora de ordem, limpeza/retry | test_secondary_unsorted_restores_empty_and_retry_preserves_data; test_failed_load_restores_empty_and_can_retry |
| 51 | Ocupação e caudas | audit; testes de caudas primária/secundária/interna em test_btree_build |
| 51 | Retirar stub sem consumidores; guia/estado | core/partial atualizados, busca de imports e revisão de contratos; §14/ESTADO |
| 56 | Busca/fetch/faixa/scan e janela | Tabela14.2; test_btree_reads; measured |
| 56 | Secundário separado dos dados; zero escritas/pins | test_secondary_index_cost_separate_from_primary_fetch; test_secondary_multilevel_public_ranges_reopen |
| 57 | Seed, carga maior, três perfis, oráculo e reabertura | test_large_seeded_bulk_queries_and_reopen; audit |
| 57 | Raw preservado e comparação reproduzível | test_raw_v2_vs_current_rejected_open_stress; hashes; ai/P3/stress.md |
| 57 | Comandos, números e limites sem ganho inventado | ai/P3/stress.md |

As evidências estão na branch; fechamento das issues acompanha revisão/merge.
Arquitetura geral §6 ainda lista a assinatura histórica expected_height. Não há
consumidor quebrado; seu alinhamento documental deve ir em PR separado conforme
AGENTS, sem alterar contratos usados pelos colegas neste diff.
