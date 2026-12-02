# Resultados

Todos os números deste capítulo saem da rodada final em escala 1 (D-P6-17): 237
experimentos e 879 medições, das quais 235 linhas são válidas contra o SQLite. As 2 restantes
são `N/A`, a faixa em hash primário, que o hash não suporta. As tabelas da seção "Tabelas de
resultados" são geradas de `results/summary.csv` por `bench/report.py`, e as figuras, por
`bench/plots.py`. Nenhum número é digitado à mão; o texto só comenta o que as tabelas mostram.
Em toda figura, a barra é o medido (leituras + gravações) e o traço escuro é o estimado pela
função de custo de P4/P5.

Comandos da rodada: `python -m bench.build --scale 1 --output data/final --physical`;
`python -m bench.run --data data/final --only policy` e `python -m bench.policy`;
`python -m bench.run --data data/final --output results/raw/final.csv`;
`python -m bench.maintenance --data data/final`; `python -m bench.compare_cost`;
`python -m bench.plots`.

## Junções

![curso $\bowtie$ disciplina (menor $\bowtie$ menor).](../../results/figs/joins_small_small.png)

**Menor $\bowtie$ menor.** `curso` e `disciplina` cabem juntos na área de dados, então os três
algoritmos leem cada bloco uma vez, em qualquer configuração. As diferenças são de poucos
blocos (páginas de cabeçalho do hash, descida da B+), e várias configurações empatam. Nesta
combinação a organização física não decide nada: qualquer algoritmo serve.

![curso $\bowtie$ aluno (menor $\bowtie$ maior).](../../results/figs/joins_small_large.png)

**Menor $\bowtie$ maior.** `curso` cabe em M − 2 páginas. O nested-loop em blocos (com `curso`
como externo) e o hash join em memória (com `curso` como construtor) leem `aluno` uma vez só e
empatam no mínimo possível. O sort-merge perde sempre que precisa ordenar `aluno`. Ele só
empata quando `aluno` já está em B+ pela coluna do join. As configurações com índice
**secundário** em `aluno.curso` (d com `r` organizado, e) são as piores para o nested-loop
indexado e para o sort-merge "ordered": cada registro de `aluno` é buscado num bloco
diferente, e o custo passa de uma ordem de grandeza acima do scan. O hash join ignora o
índice, faz o scan e fica no mínimo. O nested-loop indexado também é caro em `c_hash_eq`:
para o bucket-join, `aluno` usa o número de buckets pequeno de `curso` (D-P6-01). Cada busca
percorre então uma cadeia de overflow longa, e o custo passa de dez vezes o do hash join, que
lê cada lado uma vez. É o custo que a D-P6-01 aceitou: as cadeias do lado grande não servem
para busca pontual.

![aluno $\bowtie$ inscricao (maior $\bowtie$ maior).](../../results/figs/joins_large_large.png)

**Maior $\bowtie$ maior.** É a combinação que discrimina as configurações:

- **Sem índice (a):** o hash join (GRACE) ganha, o sort-merge (ordenação externa dos dois
  lados) fica em segundo e o nested-loop em blocos, que relê `inscricao` a cada lote de
  `aluno`, transfere várias vezes mais blocos que o hash join.
- **Um lado em B+ pela chave do join (b com qualquer lado em B+, d com o detalhe em B+,
  c B+–B+):** o sort-merge aproveita a ordem da B+, ordena só o outro lado (sort-one) ou
  nenhum (ordered, em c) e
  passa a ser o melhor. Em c B+–B+ ele dá o menor custo da combinação inteira, e o
  nested-loop indexado fica a poucos blocos dele. As buscas chegam em ordem de chave, e as
  folhas e os níveis de cima da árvore ficam no buffer entre uma busca e a seguinte.
- **Um lado em hash (b e d com hash):** o hash join usa o arquivo já particionado
  (prepartitioned) e ganha. Na configuração c com hash de parâmetros diferentes (`c_hash`), os
  buckets dos dois lados não se correspondem: o hash join volta ao GRACE e, mesmo assim, é o
  melhor da configuração. Na configuração c com o mesmo número de
  buckets e a mesma seed nos dois lados (`c_hash_eq`, D-P6-01), o bucket-join lê cada lado
  uma vez e empata com o nested-loop indexado, logo atrás do sort-merge em c B+–B+.
- **Índice secundário no detalhe (`d_r_*`, e):** `inscricao.dre` é NOT UNIQUE e o índice
  secundário não é agrupado. Cada registro do detalhe custa um acesso aleatório, e o
  nested-loop indexado e o sort-merge que lê em ordem pelo índice transferem centenas de
  milhares de blocos. O hash join, que faz o scan, fica muito abaixo.
- **Orientação:** o nested-loop indexado com `inscricao` como externo (`b_r_btree`, `b_r_hash`)
  faz uma busca por inscrição e é muito pior que com `aluno` como externo (`b_s_*`).

**Nested-loop nas configurações b–e.** O algoritmo 1 do enunciado é o nested-loop em
blocos. Quando um dos lados tem caminho de busca, o operador da P4 escolhe o nested-loop
indexado (D-P4-01). Por isso, nas configurações b–e a coluna "nested-loop" é o INL, e o
nested-loop em blocos aparece na configuração a (e no experimento de política).

**Tabela interna e externa (§5.1.3).** A tabela "Tabela interna e externa" força os dois
sentidos em `curso` $\bowtie$ `aluno`. A escolha automática (o menor como externo no
nested-loop e como construtor no hash join) é sempre a de menor custo. Inverter custa pouco
no nested-loop, porque `curso` é minúsculo e o interno cabe no buffer. No hash join custa
caro: `aluno` como construtor não cabe em memória e força o particionamento.

## Seleções

![Seleções por caminho e seletividade.](../../results/figs/selecoes.png)

- **Igualdade em `dre` (UNIQUE):** o hash primário lê 1 bloco. O índice secundário (hash
  UNIQUE sobre o heap) lê 2: o bucket do índice e o bloco do registro. A B+ primária lê a
  altura da árvore. O scan para no registro achado e lê, em média, metade do arquivo.
- **Faixa em `cr` (NOT UNIQUE), 1%:** a B+ primária em `cr` lê só a fatia de folhas da faixa.
  Os índices secundários leem algumas centenas de blocos, um por registro, contra o arquivo
  inteiro do scan, e ainda ganham do scan.
- **Faixa em `cr`, 50%:** o secundário com os ponteiros na ordem do índice lê **mais que o scan**
  (um bloco por registro, com repetição). Ordenar os ponteiros por bloco (`sort_ptrs`) traz o
  custo para perto do scan: cada bloco é lido uma vez. A B+ primária lê metade das folhas e é
  o melhor caminho. No secundário sobre a B+ primária (`c_secondary_on_btree_*`), o ponteiro é
  o RID físico (bloco, slot) da folha (D-P3-04), como no heap e no hash. Por isso ordenar os
  ponteiros também vale ali (D-P4-06) e tem o mesmo efeito: perto do scan, em vez de dezenas
  de milhares de blocos. A faixa em hash primário é `N/A`.

## Fatores de um de cada vez

![toss-immediate.](../../results/figs/fator_toss.png)

**toss-immediate.** Nos scans não muda nada: cada bloco é lido uma vez de qualquer jeito. No
nested-loop em blocos com MRU, ligar o toss **piora** a contagem até o valor do LRU. A fila de
descarte imediato é FIFO e é consultada antes da política (D-P1-09), então o MRU deixa de
segurar o começo do interno. Isso confirma que o toss e o MRU disputam o mesmo papel.

![prefetch (eixo: seeks).](../../results/figs/fator_prefetch.png)

**prefetch.** Num scan de um arquivo só, a leitura já é sequencial e o prefetch não muda
leituras nem seeks (linhas de controle, D-P6-10). No nested-loop indexado, em que o scan do
externo se intercala com as buscas no índice, o prefetch reduz os seeks e acrescenta umas
poucas leituras (blocos trazidos à frente e não usados).

![memória WORK.](../../results/figs/fator_work.png)

**memória WORK (M).** Com M menor, a ordenação externa gera mais runs e mais passadas de
fusão, e o hash join gera mais partições. Os dois transferem mais blocos e o sort-merge é o mais
sensível. Com M grande, o sort-merge cai para uma fusão e o hash join fica perto de
`3(b_r + b_s)`, como prevê a fórmula do GRACE.

## Política de substituição

A tabela "Escolha da política de substituição" (D-P6-15) mostra que, com a área DATA da
configuração-base, a política quase não muda os joins por ordenação e por hash: as páginas são
lidas uma vez e as temporárias ficam em WORK. Ela conta no nested-loop. Em blocos, o MRU poupa
parte das releituras do interno. No indexado, o LRU ganha nos blocos de dados do interno, não no índice (ver abaixo). No caso
de *flooding* (DATA logo abaixo do tamanho do interno), o MRU lê uma fração pequena do que o LRU
lê, que é o exemplo clássico do SKS §13.5.1.

### Por que a regra é "a menor contagem" (D-P6-15)

O enunciado (§6.2) pede a política "mais apropriada à execução do teste", e o resultado do
trabalho é o número de blocos transferidos. Essa contagem é **exata**: a mesma base, com cache
frio, dá o mesmo número em todas as repetições (é conferido em todas). Por isso qualquer diferença
medida é real, não ruído, e a regra natural é escolher a política de menor contagem. O grupo
aplicou essa regra sem exceção e sem limiar de empate, por **consistência**: um limiar ("abaixo de
1% conta como empate") seria uma segunda regra, arbitrária, que também precisaria de
justificativa. A regra está em `bench/policy.py`, e a escolha sai de um script, não de uma tabela
digitada.

### Por que o resultado diferiu do esperado pela teoria

A teoria (SKS §13.5.1) diz duas coisas: o MRU é melhor quando uma relação é relida em
sequência (o nested-loop), e o LRU é a política geral, melhor para buscas por índice porque
mantém a raiz e os níveis de cima da árvore. Os dados confirmam as duas escolhas no nested-loop (MRU em blocos, LRU no indexado), mas o
LRU do indexado não ganha pelo motivo do livro, e a seleção por índice, o sort-merge e o hash join ficaram com MRU. A
explicação está nas colunas de hits por área da tabela da política. No nosso buffer **cada área
(DATA, INDEX, WORK) tem a própria política**, e a política só decide dentro da área.

- **Seleção por índice.** Os hits em INDEX são **iguais** com LRU e com MRU (562), e as
  leituras de índice também (66, um pouco mais que as 64 páginas da área INDEX). Numa faixa a
  árvore é descida uma vez só, e as folhas e as listas de RIDs são lidas em ordem de chave, sem
  voltar a um bloco já deixado para trás. A política escolhe quem sai da área, mas quem sai não é
  pedido de novo, e o argumento do livro a favor do LRU não tem onde agir. Toda a diferença está
  em DATA. O índice secundário em `cr` não é agrupado e o heap está em ordem embaralhada
  (D-P6-04), então os blocos de dados são pedidos em ordem praticamente aleatória. Sem
  localidade, nenhuma política baseada em "uso recente" tem vantagem teórica: as duas acertam
  perto da fração do arquivo que cabe em DATA. A pequena vantagem do MRU vem da sequência
  específica de ponteiros desta base, não de um princípio. Com os ponteiros ordenados por bloco,
  as duas empatam exatamente.
- **Sort-merge e hash join.** As relações de entrada são lidas **uma vez**: zero hits em DATA com
  as duas políticas. As runs e as partições são gravadas e relidas uma vez em WORK. Sem
  releitura, a política quase não tem o que decidir, e a diferença se resume a poucas páginas
  temporárias que o MRU manteve e voltaram a ser pedidas na fusão ou na troca de partição. O
  livro não dá preferência de política para essas operações. O LRU é só o padrão geral, e por
  isso a escolha "contraria" o padrão por uma margem desprezível.
- **Nested-loop em blocos.** Confirma o livro, mas o ganho na matriz é pequeno: com a área DATA
  muito menor que a relação interna, só uma pequena parte do interno sobrevive de uma passada para
  a outra. Quando DATA fica logo abaixo do tamanho do interno (linha `flood`), o MRU lê uma
  fração pequena do que o LRU lê, que é o exemplo clássico do livro.
- **Nested-loop indexado.** A política do livro (LRU) ganhou, mas não pelo motivo do livro. Os
  hits em INDEX são **iguais** nas duas políticas (99 987): o índice cabe na área INDEX, e a
  raiz fica lá com qualquer uma. A diferença está em DATA (1 561 hits com LRU, 172 com MRU):
  buscas seguidas voltam a pedir blocos de dados do interno lidos há pouco, e o MRU expulsa
  justamente o bloco mais recente. É localidade temporal nos dados, não a raiz da árvore.

> **Observação.** No hash join e no sort-merge a regra deu MRU por uma diferença desprezível, e os
> livros tratam o LRU como padrão. O grupo manteve a regra única (menor contagem) em vez de abrir
> uma exceção para seguir o padrão do livro. Na prática, as duas políticas empatam nessas
> operações.

## Ocupação e manutenção (§6.1.1)

A tabela de ocupação compara as cópias de manutenção antes e depois de +10% de inserções e
−10% de remoções intercaladas (D-P6-12). O **heap** praticamente não cresce (`aluno` fica com o
mesmo número de blocos e `inscricao` ganha 1): o mapa de espaço livre manda a inserção para o
slot liberado por uma remoção. Sobram slots livres, que só um `reorganize` recupera. No
**hash**, o registro novo tem de ir para o bucket da sua chave, e o espaço liberado pode estar
em outros buckets. O resultado depende da chave. Em `aluno` por `dre` (UNIQUE), as chaves se
espalham e os buckets primários têm cerca de 20% de folga, então as inserções cabem sem
overflow e o arquivo não cresce. Em `inscricao` por `dre` (NOT UNIQUE), as ~10 inscrições de um
aluno vão para o mesmo bucket, os buckets mais cheios transbordam e o arquivo cresce em blocos de
overflow. A cadeia média aumenta e a busca por igualdade passa a custar um pouco mais. As
**B+** aparecem só com a ocupação depois da carga em massa (D-P3-01): são só leitura, e o
"depois" da manutenção não existe para elas, o que é uma limitação declarada.

## Estimado × medido

A tabela "Estimado × medido" resume as 235 linhas comparadas. A maioria fica dentro da
tolerância (10% ou 1 bloco), e todas as que ficam fora têm motivo. Os motivos mais frequentes:

- **Reaproveitamento do buffer:** as fórmulas de P4/P5 não assumem que uma página lida volte a
  ser útil. No nested-loop indexado, a raiz e o nível interno da B+ ficam no buffer entre as
  buscas (os hits estão em INDEX), e cada busca lê só a folha. Por isso o medido fica bem abaixo
  do estimado.
- **Teto do nested-loop indexado (D-P4-08):** com o interno em hash, a estimativa cobra cada
  busca pela cadeia de overflow **mais longa** do arquivo, que é um limite superior. O medido
  segue a cadeia média. Ex.: em `curso` $\bowtie$ `aluno` com `aluno` em hash por `curso`,
  o teto é 2 + 50 × 206 = 10 302 blocos, e o medido é 1 694 (a cadeia média, 34 blocos, daria
  1 702).
- **Posição do registro:** a igualdade UNIQUE pelo scan para no registro achado; a fórmula dá a
  média b/2, e a média das 20 consultas fica dentro da tolerância.
- **Distribuição não uniforme:** a estimativa da faixa supõe `cr` uniforme entre min e max, e a
  base tem `cr` com distribuição normal truncada (D-P6-03).
- **Páginas temporárias:** runs e partições que ficam em WORK não são gravadas e não são
  relidas.
- **Ponteiros ordenados:** a fórmula do secundário supõe um bloco por ponteiro.

Nenhuma diferença ficou sem explicação (seção "Diferenças não explicadas").
