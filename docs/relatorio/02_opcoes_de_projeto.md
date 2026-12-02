# Opções de projeto

Este capítulo justifica as escolhas de projeto camada por camada, de baixo para
cima. Para cada uma, dizemos que problema ela resolve, qual é a solução dos
livros, o que escolhemos, o que preterimos e com que números. Os cartões de
decisão (D-Px-NN, em `docs/decisoes/`) guardam o debate completo de cada uma.

## Arquivos de blocos {#sec:arquivos}

**Tamanho do bloco.** Usamos blocos de 4 KiB, e uma página do buffer guarda
exatamente um bloco, de modo que cada falta no buffer custa uma leitura. O tamanho
foi escolhido pelo que ele faz com a base. Com 4 KiB, o maior registro (cerca de
520 bytes) cabe com folga, sem precisar partir registros entre blocos; curso (2
blocos) e disciplina (21) cabem nas 62 páginas que os operadores reservam; e
aluno (1.664) e inscricao (3.449) passam de dez vezes a área de dados do buffer
(128 páginas). É essa separação que cria as três combinações de tamanho pedidas
no §5.1. Com 2 KiB, cada varredura leria cerca do dobro de blocos; com 8 KiB,
cerca da metade, mas cada busca pontual traria 8 KiB para devolver um registro de
130 bytes (D-P1-01). Medimos a matriz só em 4 KiB: comparar três tamanhos exigiria três
bases físicas e triplicaria a carga, e o §6.2 não pede esse fator (D-P1-06, D-P6-02).

**Alocação e descritor.** O arquivo é contíguo: o bloco $i$ começa no byte
$i \cdot B$, sem cadeia de blocos nem tabela de *extents* (Figura \ref{fig:arquivo}).
Com isso, achar um bloco é uma conta, e "o próximo bloco" é de fato o próximo no
disco, o que dá sentido à distinção entre acesso sequencial e aleatório. A
alocação encadeada obrigaria a ler o bloco anterior para achar o seguinte, e os
*extents* só se pagariam com arquivos que crescem muito depois da carga, o que não
acontece aqui (D-P1-02). O bloco 0 guarda o descritor: 32 bytes fixos (tamanho de
bloco, número de blocos, topo da lista de livres) e a pilha de blocos livres,
que fica em memória enquanto o arquivo está aberto (D-P1-03).

**Blocos livres.** Um bloco liberado é empilhado; alocar desempilha. As duas
operações custam tempo constante, sem varrer nada. O descritor comporta 1.016
entradas em 4 KiB; acima disso a pilha continua em blocos de extensão, gravados
no fechamento. Um bitmap seria mais compacto com muitos blocos livres, mas
exigiria procurar um bit livre a cada alocação, e na nossa carga quase não há
liberação de blocos (D-P1-04).

```{=latex}
\begin{figure}[htbp]\centering
\diagArquivo
\caption{Arquivo contíguo de blocos de 4 KiB. O bloco 0 guarda o descritor. Ler o
bloco seguinte ao último lido conta como acesso sequencial; qualquer outro conta um seek.}
\label{fig:arquivo}
\end{figure}
```

**Contadores.** O gerente conta leituras e gravações por arquivo e no total,
separando sequenciais de aleatórias. Um acesso é sequencial só quando lê o bloco
seguinte ao último bloco acessado *no disco inteiro*, e não no mesmo arquivo. A
cabeça de leitura é uma só: quando o nested-loop indexado alterna entre o arquivo
externo e o interno, cada troca é um seek, mesmo que cada arquivo, isolado, esteja
sendo lido em ordem. Um cursor por arquivo esconderia exatamente o efeito que
queremos medir no ensaio de leitura antecipada. O I/O do descritor fica fora da
contagem das consultas (D-P1-05).

## Buffer pool {#sec:buffer}

**Tamanho e áreas.** O buffer tem 264 páginas divididas em quatro áreas fixas por
tipo de página (Figura \ref{fig:buffer}): CATALOG (8), INDEX (64), DATA (128) e WORK
(64). A WORK é a memória $M$ dos operadores: os lotes do nested-loop, as *runs* da
ordenação e as partições do hash join vivem nela, e cada operador desconta dela
as estruturas que mantém em Python (D-P1-06, D-P1-10).

```{=latex}
\begin{figure}[htbp]\centering
\diagBuffer
\caption{As quatro áreas fixas do buffer pool na configuração-base. A largura é
proporcional ao número de páginas.}\label{fig:buffer}
\end{figure}
```

Áreas fixas respondem a três perguntas do §2.2 de uma vez: a repartição é por tipo
de página, as áreas não se ajustam sozinhas, e há retenção preferencial de índice e
catálogo, porque uma varredura que enche a DATA não consegue expulsar a raiz de uma
B+ que está na INDEX. A alternativa natural era um único conjunto de quadros
compartilhado, que aproveitaria melhor a memória ociosa. Ela foi preterida porque
faria a memória disponível para um operador depender do que outro operador fez
antes, e então $M$ deixaria de ser um número fixo que podemos colocar na fórmula
de custo (D-P1-07). Uma política com prioridade (por exemplo, LRU que evita
expulsar páginas de índice) teria o mesmo efeito de retenção, mas sem garantia:
basta uma varredura longa o bastante.

**Política de substituição.** Implementamos LRU e MRU, e a bancada escolhe, para
cada classe de operação, a que leu menos (D-P1-08, D-P6-15, D-P5-16). O SKS mostra
por que essas duas bastam para a nossa carga (§13.5.2, pp. 607–609). O caso que
diferencia políticas é o laço interno do nested-loop em blocos: a relação interna é
lida do início ao fim a cada lote do externo. Se ela não cabe na DATA, LRU expulsa
sempre a página mais antiga, que é justamente a primeira a ser pedida na passada
seguinte, e nenhuma leitura é aproveitada (*sequential flooding*). FIFO faz o
mesmo, porque numa leitura cíclica a página mais antiga em chegada é também a menos
recentemente usada; e o Clock aproxima o LRU. As três dariam o mesmo número que o
LRU nesse padrão. O MRU expulsa a página recém-usada e preserva o início do
arquivo para a passada seguinte, e é o único que muda o resultado. Nos demais
operadores (ordenação, hash join, varredura) cada página é lida uma vez, e
nenhuma política faz diferença. FIFO e Clock, portanto, acrescentariam código sem
acrescentar um caso distinto à comparação. O preço desta escolha é que o relatório
não tem uma medição que prove isso para FIFO e Clock; o argumento é o da sequência
de referências, não um número.

**Toss-immediate e leitura antecipada.** O *toss-immediate* (SKS p. 608) devolve
ao buffer, assim que a operação termina de usá-la, uma página que não será lida de
novo. Implementamos como uma fila consultada antes da política. A matriz o deixa
desligado: no nested-loop em blocos ele descarta justamente as páginas do interno
que o MRU queria guardar (D-P1-09). A leitura antecipada (*prefetch*) traz $k$
blocos seguidos de uma vez nos cursores de varredura do heap e do hash; as páginas
antecipadas ficam fixadas no cursor até serem consumidas, para não vazarem nem
serem expulsas antes do uso. Ela não vale para os saltos de bucket em bucket do
hash, que não são sequenciais (D-P1-12, D-P2-19). O ensaio de fator repete com
*prefetch* uma varredura isolada, como controle, e o nested-loop indexado, onde
duas leituras se intercalam e a antecipação poderia economizar seeks (D-P6-10).

**Fixação e gravação.** Cada quadro tem um contador de fixações, e só pode ser
expulso com o contador em zero; toda página alterada é marcada suja e só vai ao
disco ao ser expulsa ou forçada (D-P1-10). A gravação forçada existe para o
catálogo: ao criar uma tabela, os metadados novos precisam estar no disco antes da
linha que os referencia (D-P1-11). Como isso acontece na preparação, e não dentro
de uma consulta, todas as linhas da matriz registram zero gravações forçadas, e
toda gravação medida é a expulsão de uma página suja de um arquivo temporário.

## Registro e página {#sec:registro}

**Formato do registro.** Os campos fixos vêm primeiro, em posições conhecidas; cada
campo variável vem depois, precedido do seu tamanho em 2 bytes (Figura
\ref{fig:registro}). A solução do SKS (§13.2.2, pp. 592–593) é outra: um diretório
de pares (deslocamento, tamanho) no início do registro, que permite saltar direto
para o $k$-ésimo campo variável. Preterimos o diretório porque nenhuma chave da
nossa carga é variável, então o salto nunca seria usado, e ele gasta mais bytes:
na comparação do cartão, aluno passaria de 1.885 para 1.962 blocos, 4% a mais em
toda varredura (D-P2-01).

```{=latex}
\begin{figure}[htbp]\centering
\diagRegistro
\caption{Um aluno real da base (dre 6132) como sai do codec: 36 bytes de campos
fixos e 95 de variáveis, 131 no total. Os números abaixo são deslocamentos em bytes.}
\label{fig:registro}
\end{figure}
```

**Nulos, listas, estruturados e derivados.** Um valor nulo é gravado como um
valor reservado do tipo (por exemplo, o menor inteiro representável, que o codec
recusa como valor comum). O SKS usa um *null bitmap* (p. 593); ele custaria 1 byte
por registro e, em inscricao, reduziria de 145 para 140 os registros por bloco.
Com a sentinela, a posição dos campos fixos não muda quando um nulo é preenchido
(D-P2-02). Campos multivalorados (e-mails, telefones, pré-requisitos) são gravados
na própria linha, com 1 byte de tamanho por item; guardá-los em outra relação
custaria uma busca a mais para montar cada registro (D-P2-03). O endereço fica num
campo textual, porque nunca consultamos suas partes. A idade é derivada e não é
gravada; o CR também seria derivável das notas, mas fica gravado e indexável,
porque a base não guarda o histórico completo do aluno (D-P2-04).

**Chaves que preservam a ordem.** Inteiros usam 4 bytes; 8 bytes levariam inscricao
de 24 para 32 bytes por registro. Para a B+, toda chave vira uma sequência de bytes
de tamanho fixo cuja ordem lexicográfica é a ordem dos valores (inteiro com o bit
de sinal invertido, FLOAT de 8 bytes com o zero negativo normalizado). Assim a
árvore compara bytes sem saber o tipo; nulo e NaN não entram em chave (D-P2-05).

**Página com slots.** Cada registro fica inteiro numa página (blocagem não
estendida). A estendida permitiria registros maiores que o bloco, ao custo de uma
segunda leitura e de remontar as partes, e nenhum registro nosso chega perto de 4
KiB (D-P1-01). Quem insere verifica se o registro cabe, porque é quem conhece o
tamanho da página; o codec só converte valores (D-P2-06). Dentro do bloco usamos a
*slotted page* do SKS (p. 593): um cabeçalho de 10 bytes, um vetor de slots de 4
bytes (deslocamento, tamanho) que cresce do início, e os registros que crescem do
fim (Figura \ref{fig:slotted}). O identificador do registro (RID) é (bloco, slot);
como os índices apontam para o slot e não para o byte, o registro pode ser movido
dentro da página sem invalidar nenhum ponteiro. Slots de tamanho fixo reservariam
espaço para o maior registro em todas as entradas (D-P2-07).

```{=latex}
\begin{figure}[htbp]\centering
\diagSlotted
\caption{Página com slots: os slots crescem a partir do cabeçalho e os registros a
partir do fim do bloco; o espaço livre fica no meio.}\label{fig:slotted}
\end{figure}
```

## Heap {#sec:heap}

**Registro apagado e compactação.** Remover um registro libera o slot e marca o
espaço como buraco; a página só é compactada quando uma inserção precisa de espaço
contíguo que existe, mas está fragmentado. Compactar a cada remoção gastaria CPU
sem necessidade, e nunca compactar desperdiçaria espaço (D-P2-08).

**Achar espaço para inserir.** O SKS descreve duas soluções: a *free list* (p. 591),
uma lista encadeada dos espaços livres, e o mapa de espaço livre (pp. 596–597), um
vetor com a ocupação de cada bloco. Escolhemos o mapa com 1 byte por bloco, que
guarda a fração livre arredondada para baixo em passos de 16 bytes. A *free list*
exige seguir ponteiros pelo arquivo e manter a lista coerente a cada remoção; com o
mapa, uma página de 4 KiB descreve 4.096 blocos, e a inserção consulta o mapa em
memória antes de ler o bloco candidato. Uma entrada de 2 bytes seria exata, mas
dobraria o mapa para ganhar menos de 16 bytes de precisão (D-P2-09).

**Ponteiro e reorganização.** O RID usa 4 bytes para o bloco e 2 para o slot, 6
no total. Um número de bloco mais curto economizaria espaço nos índices, mas
limitaria os arquivos a um alcance menor que o do gerente de arquivos, que grava o
número do bloco em 4 bytes (D-P2-10). A
reorganização do arquivo inteiro (mover registros entre blocos para fechar
buracos) é um comando explícito, e não acontece sozinha durante uma alteração:
ela muda RIDs, e todo índice que aponta para o heap teria de ser refeito (D-P2-11).

## Catálogo {#sec:catalogo}

O catálogo guarda, para cada tabela, o esquema, a organização, os índices e os
parâmetros (número de buckets, semente, ordem). Ele é feito de quatro heaps na
área CATALOG, com o mesmo codec e as mesmas páginas do resto do sistema, em vez
de um arquivo JSON ou um formato binário próprio: assim o catálogo também passa
pelo buffer e pelos contadores, e não há um segundo formato para manter (D-P2-12).
Ao criar uma tabela ou um índice, os arquivos e as linhas de detalhe são gravados
de forma forçada antes da linha principal; se o processo parar no meio, o pior caso
é uma linha de detalhe sem dono, e não uma tabela que aponta para o que não existe
(D-P2-13).

## Hash estático {#sec:hash}

**Estrutura.** O bucket $i$ fica no bloco $2+i$ (o bloco 0 é o descritor e o 1 os
metadados); quando um bucket enche, os registros seguem numa cadeia de blocos de
*overflow* alocados depois dos buckets (Figura \ref{fig:hash}). O endereço direto
dispensa diretório, e um bucket de um bloco faz a busca de uma chave sem colisões
custar exatamente uma leitura. Buckets de vários blocos reduziriam o overflow, mas
toda busca pagaria os blocos do bucket inteiro (D-P2-15).

```{=latex}
\begin{figure}[htbp]\centering
\diagHash
\caption{Arquivo hash estático: descritor, metadados, $N$ buckets de um bloco e a
cadeia de overflow.}\label{fig:hash}
\end{figure}
```

**Número de buckets.** Seguindo o SKS (p. 660), $N = \lceil n/(0{,}8 \cdot bfr)\rceil$:
cada bucket nasce 80% cheio, e os 20% restantes absorvem a variação entre buckets
(o *fudge factor* do livro). Em campo NOT UNIQUE, $N$ não passa do número de valores
distintos, porque todos os registros de uma chave vão para o mesmo bucket e buckets
a mais ficariam vazios. Para aluno.dre isso dá $N = 2.084$; para inscricao.dre,
4.311. Ajustar $N$ arquivo a arquivo pouparia espaço em alguns casos, mas
exigiria calibrar cada um separadamente (D-P2-16).

**Função de hash.** Para chave inteira usamos $h(k) = (k + \mathit{seed}) \bmod N$.
O SKS pede uma função que distribua as chaves de modo uniforme e aleatório pelos
buckets (§24.5.1.1, p. 1192), mas nossas
chaves inteiras são densas (DRE de 1 a 50.000): o resto da divisão distribui uma
faixa contígua com perfeição. Na comparação do cartão, o hash de aluno.dre teria 210
blocos de overflow com FNV-1a e tem zero com o módulo. Para os demais tipos (o
único caso medido é aluno.cr, FLOAT) usamos `hash_value`: FNV-1a de 64 bits com
semente e mistura final. Nunca usamos o `hash()` do Python, que muda entre execuções
para strings. A mesma `hash_value` alimenta o checksum de validação e as
partições do GRACE, onde precisamos de uma família de funções (uma semente por
nível), e não de um deslocamento do módulo, que mudaria só o número das partições
sem separar os grupos (D-P2-14).

**Overflow, skew e carga.** A carga em massa agrupa os registros por bucket e grava
cada cadeia em blocos seguidos. Inserções reaproveitam espaço na cadeia e remoções
liberam slots. O comprimento médio e máximo das cadeias e o fator de carga ficam
nas estatísticas do arquivo, e a reorganização é um comando, como no heap. Uma
reorganização automática no meio de uma inserção pagaria uma reescrita completa
numa operação que deveria custar um bloco (D-P2-17). O skew entra pelos dados: em
aluno.curso há só 50 chaves, e o curso mais popular tem 6.192 alunos (cerca de 206
blocos); essas cadeias longas reaparecem no nested-loop indexado (seção
\ref{sec:res-juncoes}).

**Índice hash secundário.** O índice UNIQUE sobre o heap, que o §4.2 exige para
campo UNIQUE, reaproveita a mesma estrutura na área INDEX, com entradas (chave,
bloco, slot). Uma busca paga o bucket do índice e o bloco do registro. O índice é
criado depois da carga, com o número de registros já conhecido para dimensionar $N$
(D-P2-18).

## Árvore B+ {#sec:bmais}

**Chave e referência.** A chave de ordenação é um único atributo, o da carga
(dre, curso ou cr); uma chave composta não ajudaria nenhum predicado medido
(D-P3-02). Na primária NOT UNIQUE, um contador de 4 bytes acrescentado à chave
desempata registros com o mesmo valor, de modo que toda entrada da árvore é única
(D-P3-03, D-P3-05). Por fora, o registro continua identificado pelo RID físico
(bloco da folha, slot) de 6 bytes, como no heap e no hash: um índice secundário
sobre a B+ lê a folha direto, sem descer a árvore. O preço é que uma reconstrução
da árvore move registros e obriga a refazer os índices que apontam para eles
(D-P3-04).

**Nós e ordem.** O nó interno guarda o número de chaves, o primeiro filho e os pares
(separador, filho) em posições calculadas, sem slots (Figura \ref{fig:bmais}). Com
separadores de $k$ bytes cabem $F = 1 + \lfloor (B-6)/(k+4) \rfloor$ filhos: 512 em
`dre` (INT, 4 bytes), 341 em `curso` (INT com desempate, 8 bytes) e 256 em `cr`
(FLOAT com desempate, 12 bytes). Com $F = 512$,
três níveis cobrem os 50.000 alunos, e foi essa a altura medida (D-P3-06). As folhas
primárias reaproveitam a página com slots e o codec do registro, ligadas pelo
campo `next` (D-P3-07). As folhas secundárias seguem o §4.2, "sem repetição de chave
nas folhas": uma entrada por valor, com a contagem e o início da lista de RIDs numa
página auxiliar compartilhada. Uma página inteira por chave desperdiçaria espaço com
as chaves de poucos registros (D-P3-08, D-P3-09).

```{=latex}
\begin{figure}[htbp]\centering
\diagBmais
\caption{Nó interno compacto, folhas primárias encadeadas e entrada de uma folha
secundária, que aponta para a lista de RIDs da chave numa página auxiliar.}\label{fig:bmais}
\end{figure}
```

**Metadados e consultas.** O bloco 1 guarda raiz, altura, primeira folha e contagens;
a árvore reabre sem recontar níveis, e os estimadores usam a altura real
construída, com $\lceil \log_F(\text{folhas}) \rceil + 1$ como referência teórica
(D-P3-10, D-P3-13, D-P6-13). Uma faixa sem limite inferior começa na primeira folha,
sem descer a árvore; igualdade com nulo e faixa invertida devolvem vazio, e tipos
errados levantam erro (D-P3-14).

**Carga em massa e ocupação mínima.** A árvore é construída de baixo para cima a
partir da entrada ordenada (SKS §14.4.4, p. 653): folhas cheias em ordem e, acima
delas, os níveis internos (Figura \ref{fig:bulk}). A ocupação mínima segue o SKS
(§14.3, pp. 635–636): metade da capacidade, arredondada para cima, nos nós internos
e nas folhas secundárias fora da raiz; nas folhas primárias, a capacidade garantida
com o maior registro. Só o último par de páginas de cada nível pode ficar abaixo do
mínimo, e o construtor redistribui esse par (D-P3-11). Para montar os níveis, o
construtor relê os mínimos dos filhos em vez de guardá-los em memória: gasta um
pouco de I/O na preparação e respeita a WORK (D-P3-12).

```{=latex}
\begin{figure}[htbp]\centering
\diagBulk
\caption{Carga em massa: folhas cheias na ordem da chave, só o último par ajustado
para respeitar a ocupação mínima, e níveis internos montados de baixo para cima.}
\label{fig:bulk}
\end{figure}
```

**A limitação: a B+ só é lida depois da carga.** Não implementamos inserção,
remoção, divisão, redistribuição e fusão em atualizações; `insert` e `delete`
levantam erro (D-P3-01). Isso deixa de fora parte do §3.4.3 do enunciado e o item
do §7.1 sobre propagar divisões até a raiz. O grupo aceitou a limitação porque a
carga de trabalho é toda de consultas sobre tabelas prontas: as seleções e as
junções medidas não dependem de a árvore aceitar inserções, e o tempo foi usado na
revisão da ordenação, da persistência e das contagens. Folhas cheias são a melhor
escolha para essa carga (ocupação de 100% menos o último par, o menor número de
folhas a varrer); se a árvore recebesse inserções, deixaríamos cerca de 10% de folga
em cada folha para adiar as divisões. A mesma limitação impede a manutenção
(+10%/−10%) das variantes B+, que por isso só têm a ocupação depois da carga
(D-P6-12).

**"Índice secundário clustering".** O §4.2 pede, sobre B+ e hash, um "acesso via
índice secundário clustering" que deve ser uma "árvore B+ sem repetição de chave
nas folhas". No E&N (§17.1.2, p. 606), índice *clustering* é o índice sobre o campo
não chave pelo qual o arquivo está fisicamente ordenado. Lemos o enunciado de forma
literal: a estrutura pedida é a mesma B+ secundária do heap (que agrupa os RIDs de
cada chave numa entrada), agora sobre um arquivo organizado por outro campo
(aluno por dre, faixa em cr). O caso do E&N, arquivo ordenado pelo próprio campo da
faixa, está medido na linha da B+ primária em cr, e o capítulo 5 compara as duas
(D-P6-09).

## Seleção, nested-loop e ordenação {#sec:operadores}

**Seleção.** Os caminhos seguem os algoritmos A1–A6 do SKS (§15.3, pp. 695–700):
varredura, busca na organização primária e busca por índice secundário. O fetch por
RID lê o bloco indicado em qualquer organização, inclusive na folha da B+, sem
descer a árvore (D-P4-04). Na B+ secundária, a igualdade conta também a página
auxiliar com os RIDs da chave (D-P4-05). Numa faixa por índice secundário, os RIDs
podem ser ordenados por bloco antes do fetch (`sort_ptrs`): cada bloco do arquivo é
lido uma vez e serve todos os registros que estão nele. Isso vale sobre heap, hash
e B+, porque nos três o RID é físico (D-P4-06). O estimador do fetch não ordenado
modela o reuso do buffer pela fórmula de referências independentes sob LRU, em vez
de cobrar uma falta por ponteiro (D-P4-07); o efeito dessa aproximação aparece na
comparação estimado × medido.

**Nested-loop em blocos e indexado.** No nested-loop em blocos (SKS §15.5.2, pp.
705–707), o externo é lido em lotes de até $M-2$ páginas e o interno é lido uma vez
por lote (Figura \ref{fig:bnl}); o externo é o lado com menos blocos, que minimiza
o número de passadas pelo interno (D-P4-01). O lote é medido pelos bytes reais dos
registros, e não por uma estimativa de registros por página, para nunca ultrapassar
a WORK (D-P4-02). Quando o lado interno tem índice ou organização primária na chave,
o operador vira o nested-loop indexado (SKS §15.5.3, p. 707): para cada registro
externo, uma busca no interno. Se os dois lados têm busca, o externo é o de menos
registros, como recomenda o SKS (p. 708), sem estimar os dois planos (D-P4-01). O
estimador do indexado é um teto por área do buffer: numa área em que tudo o que o
INL toca cabe, cada página é cobrada uma vez; nas outras, cada busca paga o caminho
inteiro (D-P4-08). Esse teto é conservador quando as buscas chegam em ordem, como
mostra o capítulo 5.

```{=latex}
\begin{figure}[htbp]\centering
\diagBNL
\caption{Nested-loop em blocos: a WORK guarda um lote do externo, uma página do
interno e uma de saída.}\label{fig:bnl}
\end{figure}
```

**Ordenação externa.** A fase de *runs* usa $M-1$ páginas; as fusões intermediárias
juntam $M-1$ runs com uma página de saída; a fusão final aceita até $M$ entradas,
porque não grava nada: entrega os registros direto ao merge do sort-merge (Figura
\ref{fig:sort}). Isso poupa uma gravação e uma leitura de cada lado em relação ao
algoritmo do SKS (§15.4.2, p. 702) (D-P4-03).

```{=latex}
\begin{figure}[htbp]\centering
\diagSort
\caption{Ordenação externa: runs, fusões intermediárias e a fusão final entregue
ao merge sem gravar.}\label{fig:sort}
\end{figure}
```

**Sort-merge.** Um lado que já vem ordenado pela chave (B+ primária, ou B+
secundária lida pelas folhas) não é ordenado: o operador lê as folhas em ordem
(D-P5-11, D-P5-17). Se só um lado precisa ser ordenado, ele recebe as $M$ páginas;
se os dois precisam, cada um recebe $\lfloor M/2 \rfloor$, e as duas fusões finais
alimentam o merge ao mesmo tempo (Figura \ref{fig:sortmerge}). O merge PK $\to$ FK
mantém o registro mestre parado enquanto passam os detalhes da mesma chave, sem
acumular grupos em memória (D-P5-12). O custo é calculado por entrada: leitura das
folhas, ou ordenação com o número real de passadas (D-P5-13).

```{=latex}
\begin{figure}[htbp]\centering
\diagSortMerge
\caption{Sort-merge: o lado com B+ na chave é lido em ordem; o outro passa pela
ordenação externa.}\label{fig:sortmerge}
\end{figure}
```

A divisão de WORK tem um custo que medimos depois e que precisamos declarar. Com
dois heaps e $M = 64$, cada lado forma runs de 31 páginas: aluno gera 54 runs e
inscricao 112, mais que as 32 entradas que cada fusão final aceita, e os dois lados
pagam uma fusão intermediária a mais. O plano preterido, ordenar primeiro o lado
menor com as 64 páginas e gravá-lo, deixaria cada lado com uma passada a menos; o
estimador dá 18.667 blocos para aluno $\bowtie$ inscricao, contra os 25.565 do plano
usado, 27% a menos. O cartão registra a decisão de manter o plano já medido: trocar
o operador depois da rodada final invalidaria os CSVs e acrescentaria um caminho sem
a mesma bateria de testes. Com WORK de 256 páginas a divisão já não custa nada, e
com 16 a perda cai para 16% (D-P5-15). Esse número entra na leitura dos resultados:
o sort-merge sobre dois heaps aparece cerca de 27% mais caro do que poderia.

## Hash join {#sec:hashjoin}

O operador decide a variante pelo formato dos dados, na ordem da Figura
\ref{fig:hashflow}. O construtor (*build*) é o lado com menos blocos.

```{=latex}
\begin{figure}[htbp]\centering
\diagHashFlow
\caption{Como o hash join escolhe a variante a partir do tamanho do construtor e da
organização dos dois lados.}\label{fig:hashflow}
\end{figure}
```

**Em memória.** Se o construtor cabe em $M-2$ páginas, ele vira uma tabela de hash na
WORK e o outro lado é lido uma vez: $b_r + b_s$. Em curso $\bowtie$ aluno são 1.666
blocos, contra cerca de 4.998 se os dois lados fossem particionados (D-P5-01). O
teste "cabe" usa os bytes e os slots reais (D-P5-10). Nos testes isolados, com
dublês sem codec, o limite é calculado pelo fator de blocagem, com piso de um
registro por página (D-P5-03, D-P5-06). Uma tabela com páginas alocadas pode estar
vazia; o caso vazio é decidido pela contagem de registros (D-P5-05).

**GRACE.** Quando o construtor não cabe, os dois lados são divididos pela chave em
$P$ partições e cada par é juntado em memória (Figura \ref{fig:grace}). Usamos
$P = \min(M-1, \max(2, \lceil 1{,}2\, b_{constr}/(M-2) \rceil))$: o fator 1,2 é o *fudge
factor* do SKS (p. 715), que deixa folga para partições desiguais, e o teto $M-1$
reserva um quadro para a leitura. Para aluno, $P = 33$. Uma partição que não cabe é
dividida de novo com outra semente, até três níveis (o particionamento recursivo do
SKS, p. 714); se ainda não couber, o par é juntado por laço em blocos (D-P5-02). O
caso que leva a isso é o skew: registros com a mesma chave caem sempre na mesma
partição, qualquer que seja a semente. O custo estimado é o do SKS para uma rodada
uniforme, $3(b_r + b_s) + 4P$, com arredondamento explícito (D-P5-04). Em aluno
$\bowtie$ inscricao sobre heaps, isso dá 15.471 blocos, e o medido foi 15.403.

```{=latex}
\begin{figure}[htbp]\centering
\resizebox{\linewidth}{!}{\diagGrace}
\caption{GRACE: os dois lados são divididos pela mesma função; cada par de partições
é juntado em memória.}\label{fig:grace}
\end{figure}
```

**Reaproveitar arquivos hash.** Um arquivo hash pela chave já está particionado.
Se os dois lados são hash com o mesmo $N$ e a mesma semente, o bucket $i$ de um só
encontra o bucket $i$ do outro (*bucket-join*), e nada é gravado (D-P5-08). Se só um
lado é hash pela chave, seus $N$ buckets são reunidos em $\min(N, P)$ grupos e só o
outro lado é repartido com a mesma função (pré-particionado). Um par que excede a
memória é processado em blocos, sem gravar cópias dos buckets (D-P5-09). Dois hash
com parâmetros diferentes não se alinham, e o operador cai no GRACE (D-P5-07). Para
que o bucket-join pudesse ser medido, a bancada cria pares de arquivos com o mesmo
$N$, o menor dos dois valores padrão, limitado pela cardinalidade da chave. Isso evita
buckets vazios no lado pequeno, mas alonga as cadeias do lado grande (D-P6-01).

## Bancada e validação {#sec:bancada}

**Base.** Cada tabela tem a própria semente (`Random(480 + i)`), de modo que mudar o
volume de uma não altera a sequência das outras. Os alunos se distribuem pelos cursos
com uma Zipf de expoente 0,7 e o CR segue uma Normal(6,5; 1,8) truncada em [0, 10],
porque uma distribuição uniforme esconderia o skew que afeta o particionamento e as
cadeias de hash (D-P6-03). A ordem física é embaralhada por uma permutação de
Feistel, que embaralha sem guardar todas as chaves em memória; um heap carregado em
ordem de DRE daria ao índice secundário uma vantagem acidental (D-P6-04). O CPF é
derivado do DRE para ser único sem sorteio (D-P6-07).

**Variantes físicas.** A bancada carrega, uma vez, uma variante por organização e
coluna de acesso (heap, B+ e hash de aluno por dre, curso e cr; de inscricao por dre;
e assim por diante), com os índices secundários sobre o heap. Assim nenhuma medição
reconstrói arquivos (D-P6-11). A manutenção (+10% de inserções e −10% de remoções)
roda em cópias separadas do heap e do hash, porque recarregar uma base já alterada
apagaria o espaço livre e o overflow que queremos observar (D-P6-12).

**Referência e validação.** O SQLite executa a mesma consulta sobre os mesmos dados.
A comparação usa o número de linhas e a soma, módulo $2^{64}$, de `hash_value` das
chaves de cada linha da saída: memória constante, independente da ordem. A limitação
é que um erro numa coluna fora da chave passaria (D-P6-05). Na referência, as chaves
são `INT`, e não `INTEGER PRIMARY KEY`, para o SQLite não reordenar a tabela pela
chave; listas vão como JSON e datas como texto ISO (D-P6-06, D-P6-08). Os operadores
de junção também foram testados contra um multiconjunto calculado em Python, com cache
frio e com estresse em teste separado (D-P5-14).

**Escala e repetições.** O teste integrado em escala 0,01 usa $M = 8$ para o hash join
particionar numa base pequena (D-P6-14); a rodada final usa escala 1, que preserva a
diferença de tamanho entre as relações (D-P6-17). Cada linha é repetida até a variação
de tempo das três últimas execuções ficar abaixo de 5%, com no mínimo três e no máximo
dez; os contadores de I/O são conferidos em todas e se repetiram iguais (D-P6-16). A
rodada final, que percorre a matriz inteira com a base completa e verifica que nenhuma
página fica fixada no fim, serve também como teste de estresse de sistema (D-P1-13).
