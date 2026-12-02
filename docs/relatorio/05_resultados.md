# Resultados

Todos os números deste capítulo vêm da rodada final em escala 1 (`results/`). Nas
figuras de barras, a barra é o medido (leituras + gravações) e o traço preto é o
estimado pela fórmula de custo do operador; onde os valores variam em ordens de
grandeza, o eixo é logarítmico. As tabelas completas, linha a linha, estão em
`docs/relatorio/gerado/resultados.md`.

## Ocupação em disco {#sec:res-ocupacao}

![Blocos de cada estrutura depois da carga em massa (à esquerda) e blocos de
overflow antes e depois da manutenção de +10% de inserções e −10% de remoções (à
direita). Nas barras de heap, o rótulo da direita traz o total de blocos.](figuras/ocupacao.pdf){#fig:ocupacao width=100%}

A Figura \ref{fig:ocupacao} mostra o primeiro indicador do §6.1. Três observações
explicam boa parte dos custos que vêm depois.

**O hash ocupa cerca de 25% mais que o heap.** O heap de aluno tem 1.666 blocos (1.664
de dados, o descritor e o bloco do mapa de espaço livre); o hash por dre, 2.085, porque
cada bucket nasce 80% cheio. Inscricao vai de 3.451 para 4.351. Esses blocos a mais são
lidos em toda varredura e em todo particionamento sobre um arquivo hash.

**A B+ primária custa quase nada a mais que o heap.** Em aluno por dre, 1.660 folhas e 5
nós internos (1.666 blocos, como o heap); em inscricao, 3.938 folhas e 13 internos. O
fan-out de 512 faz os níveis internos serem desprezíveis, e as folhas cheias da carga
em massa ficam quase tão densas quanto o heap.

**A B+ secundária guarda pouco nas folhas e muito nas páginas de RIDs.** O índice em
`aluno.cr` tem 922 chaves em só 5 folhas, mas 123 páginas auxiliares com os 50.000 RIDs;
o de `inscricao.dre`, 221 folhas e 1.226 páginas de RIDs. É o efeito de não repetir a
chave nas folhas, como pede o §4.2: a folha fica pequena e a lista de ponteiros vai para
fora.

**Manutenção.** Depois de 5.000 inserções e 5.000 remoções intercaladas em aluno (50.000
e 50.000 em inscricao), o heap de aluno manteve 1.666 blocos e o de inscricao ganhou 1:
o mapa de espaço livre devolve as inserções aos buracos deixados pelas remoções, e
sobram 207 e 250 slots livres, que só uma reorganização recupera. No hash, a inserção
vai para o bucket da chave, e não para onde há espaço. Em aluno.dre, sem colisões, nada
mudou. Em inscricao.dre, com cerca de dez registros por chave, buckets cheios
transbordaram e o overflow foi de 39 para 96 blocos (a cadeia média passou de 0,009 para
0,022 blocos por bucket). Como a carga mantém o número de registros, o ensaio mede o
efeito estrutural das alterações, e não o custo de consultas depois delas. A B+ não
entra, porque é só leitura (seção \ref{sec:bmais}).

## Seleções {#sec:res-selecoes}

### Igualdade em `aluno.dre`

![Busca de um aluno pelo DRE: média dos 20 valores sorteados, por caminho de
acesso.](figuras/sel_igualdade.pdf){#fig:igualdade width=55%}

A Figura \ref{fig:igualdade} segue o custo de livro de cada caminho. O hash primário lê
1 bloco: o bucket do DRE, sem overflow. O índice hash secundário sobre o heap lê 2: o
bucket do índice, que dá o RID, e o bloco do registro. A B+ primária lê 3, a altura da
árvore. A varredura para quando acha o registro e leu, em média, 877,8 blocos, perto
de $b/2 = 832$. Nesse caso o estimado só é bom na média: buscas individuais leram de 45
a 1.655 blocos, conforme a posição do DRE no heap embaralhado. Todos os caminhos com
índice fizeram um seek por bloco, porque cada bloco lido está longe do anterior.

### Faixa em `aluno.cr`

![Faixa em CR com seletividade de 1% e 50%, por caminho de acesso. O tracejado marca
o custo da varredura (1.664 blocos).](figuras/sel_faixa.pdf){#fig:faixa width=100%}

A Figura \ref{fig:faixa} responde à pergunta clássica: até que seletividade vale usar um
índice? Três leituras saem dela.

**A B+ primária em `cr` é o melhor caminho nas duas faixas.** Com o arquivo ordenado
pelo CR, a faixa de 1% desce a árvore (2 nós internos) e lê 19 folhas seguidas: 21
blocos. A de 50% ($cr \leq 6{,}45$) não tem limite inferior, começa na primeira folha
sem descer a árvore e lê 859 folhas. É o índice *clustering* no sentido do E&N: o
arquivo está fisicamente ordenado pelo campo da faixa.

**O índice secundário só compensa com seletividade baixa.** Sobre o heap, a B+ secundária
lê 485 blocos na faixa de 1% (509 registros, quase um bloco por registro, porque o heap
está embaralhado) e 22.715 na de 50%: 14 vezes a varredura. Cada um dos 25.058 RIDs
leva a um bloco ao acaso, e a DATA, com 128 páginas, segura só 8% do heap; a taxa de
acerto do buffer foi de 11,6%. É o que o SKS antecipa para o algoritmo A6 (p. 698):
com muitos registros, o índice secundário pode sair mais caro que a varredura.

**Ordenar os RIDs por bloco muda a conclusão.** Com os RIDs ordenados antes do fetch,
cada bloco do heap é lido uma vez e serve todos os seus registros (no pior caso, diz o
SKS na p. 699, pouco mais caro que a varredura): a faixa de 50% cai de
22.715 para 1.730 blocos (taxa de acerto de 93,3%), só 4% acima da varredura, e a de 1%
de 485 para 454. O mesmo vale sobre B+ e hash por dre (os secundários "clustering" do
§4.2, na nossa leitura): 22.661 para 1.726 e 23.184 para 2.150. Sobre o hash o custo
fica maior porque o arquivo tem 2.085 blocos, e não 1.664.

## Junções {#sec:res-juncoes}

### Menor com menor: curso $\bowtie$ disciplina

![curso $\bowtie$ disciplina nos 13 arranjos. Em a, nested-loop em blocos; em b–e,
nested-loop indexado.](figuras/join_small_small.pdf){#fig:jss width=100%}

As duas tabelas somam 23 blocos e cabem juntas na WORK. Em todos os arranjos, os três
algoritmos leem cada bloco uma vez, e as diferenças vêm só do tamanho dos arquivos de
cada organização: de 23 blocos sobre heaps a 31 sobre dois hash (Figura \ref{fig:jss}).
Para tabelas que cabem na memória, a organização física não muda o resultado, e
qualquer algoritmo serve.

### Menor com maior: curso $\bowtie$ aluno

![curso $\bowtie$ aluno nos 13 arranjos.](figuras/join_small_large.pdf){#fig:jsl width=100%}

Curso (2 blocos) cabe em memória. O hash join constrói a tabela com curso e lê aluno uma
vez; o nested-loop em blocos põe curso no lote externo e também lê aluno uma vez: 1.666
blocos nos dois (Figura \ref{fig:jsl}). O sort-merge sobre heaps paga a ordenação de
aluno (8.356 blocos): com dois lados a ordenar, cada um recebe 32 páginas, e aluno
precisa de uma fusão intermediária. Quando aluno está numa B+ por curso, o sort-merge lê
as folhas em ordem e empata com o hash join (1.716; a B+ por curso tem 1.714 folhas).

Dois arranjos custam uma ordem de grandeza a mais, e por motivos diferentes. Em
`d_r_*` e `e`, aluno tem um índice B+ secundário em `curso`: o nested-loop indexado faz
50 buscas, cada uma devolvendo os RIDs de um curso (de 416 a 6.192 alunos), e cada RID
leva a um bloco ao acaso do heap: 32.927 blocos. O sort-merge usa o mesmo índice para ler
aluno em ordem e paga o mesmo (30.522). Em `c_hash_eq`, os dois arquivos hash usam o $N$
de curso, que é 3; aluno fica com três buckets de cerca de 555 blocos cada, e cada uma
das 50 buscas do nested-loop lê uma cadeia inteira: 27.832 blocos. Escolher o $N$ para
permitir o bucket-join prejudica a busca pontual no lado grande.

![Lado externo do nested-loop e construtor do hash join em curso $\bowtie$ aluno
(configuração a), escolhidos pelo operador (curso) e forçados (aluno).](figuras/lados.pdf){#fig:lados width=55%}

**Qual lado fica dentro (§5.1.3).** A Figura \ref{fig:lados} força as duas escolhas. No
nested-loop em blocos, pôr aluno por fora custa pouco a mais (1.713 contra 1.666):
aluno é lido em 27 lotes, e curso, com 2 blocos, fica no buffer entre as passadas. No hash
join, construir com aluno faz o construtor não caber, e o operador particiona: 9.473
blocos, 5,7 vezes o automático. O pior aqui é o skew. Como a chave é o curso, todos os
6.192 alunos do curso 1 (cerca de 206 blocos) caem na mesma partição, qualquer que seja
a semente; o operador chegou a três níveis de partição (83 partições) e terminou 7
partições por laço em blocos. A regra do SKS, construir com a relação menor, é a que o
operador já aplica (D-P4-01, D-P5-01).

### Maior com maior: aluno $\bowtie$ inscricao

![aluno $\bowtie$ inscricao nos 13 arranjos.](figuras/join_large_large.pdf){#fig:jll width=100%}

Esta é a junção que mais discrimina as configurações, como o §5 do enunciado previa. A
Figura \ref{fig:jll} separa três regimes.

**Sem organização pela chave (a).** A Figura \ref{fig:maiorheap} decompõe os três
algoritmos sobre dois heaps. O nested-loop em blocos lê inscricao uma vez para cada um
dos 27 lotes de aluno: $1.664 + 27 \times 3.449 = 94.787$ blocos pela fórmula, 93.422
medidos (o MRU aproveitou 1.365 páginas do interno entre passadas). O GRACE lê os dois
lados, grava as partições e as relê: $3(1.664 + 3.449) + 4 \times 33 = 15.471$
estimados, 15.403 medidos. O sort-merge transfere 25.455: cada lado é ordenado com 32
páginas e precisa de uma fusão intermediária, o que dá cerca de $5(b_r + b_s)$. É o custo
da divisão de WORK que a seção \ref{sec:operadores} declarou; o plano preterido ficaria
em torno de 18.667.

![aluno $\bowtie$ inscricao sobre dois heaps. À esquerda, leituras e gravações de cada
algoritmo com $M = 64$; à direita, o efeito da memória de trabalho no sort-merge e no
hash join. "Passadas" conta as vezes em que um lado é gravado em disco (formação de runs
e fusões intermediárias, somadas nos dois lados); "partições" soma as de todos os
níveis do GRACE.](figuras/maior_heap.pdf){#fig:maiorheap width=100%}

A memória muda a ordem dos algoritmos. Com WORK de 16 páginas, o sort-merge precisa de
mais fusões e chega a 42.730 blocos; o GRACE, com $P$ limitado a 15, precisa de um segundo
nível de partição e transfere 25.876. Com 64 páginas, o GRACE já resolve em um nível
(pelo SKS, p. 715, não há recursão quando $M$ passa de cerca de $\sqrt{b_{constr}} \approx 41$) e fica em 15.403. Com 256, o
sort-merge forma runs grandes o bastante para fundir tudo na fusão final, sem passadas
intermediárias, e também chega a cerca de $3(b_r + b_s)$: 15.194 blocos, 155 a menos que o
GRACE. O GRACE vence com pouca memória e na configuração-base; com memória farta os dois
empatam, porque ambos passam a ler, gravar e reler cada bloco uma única vez.

**Organizado pela chave (b e c).** Organizar as duas tabelas pela chave da junção é o
que mais reduz o custo. Com as duas em B+ por dre (`c_btree`), o sort-merge não ordena
nada: lê as 1.660 folhas de aluno e as 3.938 de inscricao, 5.598 blocos, um terço do
GRACE sobre heaps. O nested-loop indexado empata na prática (5.611): como aluno é lido em
ordem de DRE, as buscas em inscricao percorrem as folhas em ordem, cada folha é lida uma
vez, e os 13 blocos a mais são os nós internos de inscricao. Com as duas em hash com o
mesmo $N$ e a mesma semente (`c_hash_eq`), o bucket-join junta o bucket $i$ com o bucket
$i$ sem gravar nada: 6.241 blocos, o tamanho dos dois arquivos.

Quando só um lado pode ser organizado, vale organizar o detalhe, que é o maior. Com
inscricao em B+ (`b_s_btree`), o sort-merge só ordena aluno: 8.928 blocos, contra 12.005
quando é aluno que está em B+ e inscricao que precisa ser ordenada. Com inscricao em hash
(`b_s_hash`), o hash join reaproveita os buckets e só reparte aluno: 9.378, contra 12.463
quando o hash está em aluno. E dois hash com parâmetros diferentes (`c_hash`) não ajudam
nada: o operador cai no GRACE e transfere 16.734 blocos, mais que sobre heaps, porque os
arquivos hash têm 25% mais blocos.

**Índice secundário no detalhe (d_r e e).** É o pior caso da matriz. O nested-loop
indexado faz 50.000 buscas na B+ secundária de inscricao.dre, e cada uma devolve cerca de
dez RIDs espalhados pelo heap de inscricao: de 485.000 a 576.000 blocos. O sort-merge usa o
mesmo índice para ler inscricao em ordem e paga um fetch por registro: cerca de 500.000.
Só o hash join, que ignora o índice e varre os dois heaps, fica nos 15.400 do caso a. Com
os caminhos fixados pelo experimento, a matriz mostra o que um otimizador evitaria: um
índice secundário não agrupado é uma péssima fonte de ordem para uma tabela grande.

Os arranjos `d_s_*` repetem os números de `b_s_*` nos três algoritmos, como explicado na
seção \ref{sec:config}: o índice do mestre é hash (dre é UNIQUE) e não é usado.

### Quem vence em cada configuração

![Algoritmo com menos blocos em cada arranjo e combinação de tamanho; células divididas
indicam empate. O número é o custo do vencedor.](figuras/vencedores.pdf){#fig:vencedores width=100%}

A Figura \ref{fig:vencedores} resume as três anteriores. Em menor $\bowtie$ menor, quase
tudo empata. Em menor $\bowtie$ maior, o hash join em memória vence ou empata em todos os
arranjos. Em maior $\bowtie$ maior, o vencedor segue a organização: sort-merge quando há B+
pela chave no detalhe ou nos dois lados, hash join quando há hash pela chave, sobre
heaps ou quando o caminho disponível é um índice secundário.

## Buffer pool {#sec:res-buffer}

### Política de substituição

![Leituras com MRU divididas pelas leituras com LRU, por operação (abaixo de 1, o MRU lê
menos). A primeira linha usa DATA de 3.445 páginas, logo abaixo do tamanho de
inscricao, só para reproduzir o caso de livro.](figuras/politica.pdf){#fig:politica width=100%}

A Figura \ref{fig:politica} confirma o argumento da seção \ref{sec:buffer}: a política só
pesa onde há releitura. O caso de livro é o nested-loop em blocos com a área DATA quase do
tamanho do interno: o LRU expulsa sempre a página que vai ser pedida em seguida e lê
94.787 blocos; o MRU mantém quase todo o interno e lê 7.180. Na configuração-base (DATA de
128 páginas), a vantagem do MRU cai para 1,4% (93.422 contra 94.787), porque só cabem 128
das 3.449 páginas do interno.

No nested-loop indexado com inscricao em B+, o LRU ganha (54.451 contra 55.840). Os
acertos na INDEX são iguais nas duas (99.987, os dois níveis internos de inscricao em
cada uma das 50.000 buscas); a diferença está na DATA, onde o LRU mantém as folhas usadas
recentemente, que as buscas seguintes voltam a pedir (1.561 acertos contra 172). No
sort-merge e no hash join, que leem cada página uma vez, a maior diferença foi de 0,5%.
Na faixa por índice secundário sem ordenar os RIDs, o MRU leu 2% menos.

### Descarte imediato e leitura antecipada

| Fator e operação | Medida | Desligado | Ligado |
|:----------------------------|:---------|---------:|-------:|
| toss, NL em blocos (MRU) | leituras | 93.422 | 94.787 |
| prefetch 8, NL indexado | seeks | 50.327 | 48.890 |
| prefetch 8, NL indexado | leituras | 54.451 | 54.498 |

: Efeito do *toss-immediate* e da leitura antecipada em aluno $\bowtie$ inscricao (NL =
nested-loop; o indexado é o arranjo `b_s_btree`). Nas varreduras isoladas de aluno
(controle), os dois recursos deixam 1.664 leituras e 1 seek. {#tbl:fatores}

O *toss-immediate* piora o nested-loop em blocos até o custo do LRU: a fila de descarte é
consultada antes da política, e as páginas do interno que o MRU guardaria são descartadas
logo depois do uso. Na varredura isolada ele não muda nada, porque cada página já seria
expulsa sem ser relida.

A leitura antecipada não muda uma varredura isolada: a leitura já é sequencial, e o
contador não cobra seek. No nested-loop indexado, em que a varredura de aluno se intercala
com buscas em inscricao, antecipar 8 blocos de aluno evita que cada bloco externo seja um
seek depois de uma busca: os seeks caem 2,9%, e as leituras sobem 47, porque as páginas
antecipadas ocupam quadros da DATA que antes guardavam folhas de inscricao.

### Contadores do buffer

| Operação | Requisições | Acertos | Taxa | Sujas gravadas |
|:------------------------------|--------:|--------:|-----:|-------:|
| NL em blocos, heaps (MRU) | 94.787 | 1.365 | 1,4% | 0 |
| sort-merge, heaps | 15.342 | 72 | 0,5% | 10.185 |
| GRACE, heaps | 10.259 | 1 | 0,0% | 5.145 |
| NL indexado, `b_s_btree` | 155.999 | 101.548 | 65,1% | 0 |
| NL indexado, `c_btree` | 155.995 | 150.384 | 96,4% | 0 |
| faixa 50%, B+ sec. | 25.686 | 2.971 | 11,6% | 0 |
| faixa 50%, B+ sec., RIDs ord. | 25.686 | 23.956 | 93,3% | 0 |

: Requisições ao buffer, acertos, taxa de acerto e páginas sujas gravadas na expulsão.
As junções são aluno $\bowtie$ inscricao (NL = nested-loop); as faixas, em `aluno.cr`
sobre o heap. As gravações forçadas foram zero em todas as linhas. {#tbl:buffer}

A Tabela \ref{tbl:buffer} mostra os outros indicadores do §6.1. Os algoritmos de uma
passada (sort-merge e GRACE) quase não têm acertos: cada página é pedida uma vez. Toda
gravação medida é a expulsão de uma página suja de arquivo temporário (runs e partições),
e por isso as gravações sujas são iguais às gravações físicas. As gravações forçadas
foram zero porque só o catálogo as usa, na preparação. Os caminhos com busca, ao
contrário, vivem de acertos: praticamente o mesmo número de requisições (156 mil) vira
54.451 leituras quando as buscas chegam ao acaso e 5.611 quando chegam em ordem.

## Estimado × medido {#sec:res-estimado}

![Estimado pela fórmula contra o medido, nas 235 linhas válidas (escala log nos dois
eixos). A faixa cinza é a tolerância de 10%; as cores agrupam as linhas fora dela pelo
motivo principal.](figuras/estimado_medido.pdf){#fig:estimado width=100%}

Das 235 linhas, 170 ficaram dentro de 10% (ou 1 bloco) da fórmula (Figura
\ref{fig:estimado}). As outras 65 se dividem em grupos com causa conhecida. Para cada
um, a explicação vem dos contadores, e não só do rótulo.

**Reuso no buffer (27 linhas).** As fórmulas de nested-loop indexado contam uma visita
ao interno por busca: elas estimam *requisições*, e o buffer transforma parte delas em
acertos. No INL de aluno com curso em B+ (`b_r_btree`), a fórmula dá 101.665 e as
requisições medidas foram 101.664; mas 99.997 delas foram acertos, porque os 3 blocos de
curso nunca saem do buffer, e só 1.667 viraram leituras. Em `c_btree`, maior $\bowtie$
maior, o estimado é 105.611 e o medido 5.611. A diferença, exatamente 100.000, é dois
níveis internos de inscricao em cada uma das 50.000 buscas; a INDEX registrou 99.987
acertos, e as folhas também foram reaproveitadas, porque as buscas chegam em ordem de DRE.
O teto do estimador (D-P4-08) só credita o reuso quando tudo o que o INL toca cabe na área.
Na DATA, o externo (1.660 blocos) e as folhas do interno nunca cabem em 128 páginas, e o
teto não vê que as páginas quentes ficam. Um modelo melhor separaria o externo, lido uma
vez, das páginas do interno, e levaria em conta a ordem das buscas.

**Varredura que para no achado (19 linhas).** A fórmula usa a posição média, $b/2 = 832$.
Cada busca individual cai longe da média (de 45 a 1.655), mas a média das 20 ficou em
877,8, 5,5% acima.

**CR não uniforme (5 linhas).** O estimador supõe CR uniforme entre o mínimo e o máximo.
Para $cr \geq 9{,}76$, isso dá $(10 - 9{,}76)/10 = 2{,}4\%$ dos alunos, cerca de 1.204
registros; a Normal tem cauda fina e devolveu 509. Para $cr \leq 6{,}45$, a uniforme dá
64,5% (32.197) e a real, 25.058. Por isso a B+ primária foi estimada em 44 e 1.106 blocos
e leu 21 e 859. Um histograma do CR (E&N §19.3.3) corrigiria a seletividade.

**Teto do INL em hash (7 linhas).** Quando o interno é hash, o estimador cobra cada busca
pela cadeia mais longa do arquivo, para ser um teto. Em inscricao.dre, a cadeia mais longa
tem 2 blocos (bucket + 1 overflow), mas só 39 dos 4.311 buckets transbordam: o estimado é
$1.664 + 50.000 \times 2 = 101.664$ e o medido, 50.882, perto de um bloco por busca.

**Temporários e RIDs ordenados (6 linhas, mais as faixas com `sort_ptrs` no grupo de
reuso).** As fórmulas de sort-merge e GRACE supõem que runs e partições têm a densidade do
arquivo de origem. Quando a origem é um arquivo hash (80% cheio), os temporários saem
cheios e menores: em `c_hash`, os dois arquivos somam 6.434 blocos e as partições,
5.150, o que dá $6.434 + 2 \times 5.150 = 16.734$ medidos contra 19.466 estimados. Na
faixa com RIDs ordenados, o estimador mantém o custo do fetch não ordenado (29.932 blocos
na faixa de 50%) e o medido é 1.730; aqui a fórmula não modela o algoritmo, e a
comparação não valida nada. É a lacuna mais clara dos nossos estimadores.

**Skew no GRACE (1 linha).** É o construtor forçado em aluno, discutido acima: a fórmula
de uma rodada uniforme dá 5.130 blocos e o medido foi 9.473, com três níveis de partição
e 7 partições terminadas por laço em blocos.
