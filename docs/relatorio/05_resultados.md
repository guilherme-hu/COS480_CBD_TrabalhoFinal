# Resultados

Todos os números deste capítulo saem da rodada final em escala 1 (D-P6-17): 237
experimentos e 891 medições, das quais 235 linhas são válidas contra o SQLite. As 2 restantes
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
índice, faz o scan e fica no mínimo.

![aluno $\bowtie$ inscricao (maior $\bowtie$ maior).](../../results/figs/joins_large_large.png)

**Maior $\bowtie$ maior.** É a combinação que discrimina as configurações:

- **Sem índice (a):** o hash join (GRACE) ganha, o sort-merge (ordenação externa dos dois
  lados) fica em segundo e o nested-loop em blocos, que relê `inscricao` a cada lote de
  `aluno`, transfere várias vezes mais blocos que o hash join.
- **Um lado em B+ pela chave do join (b e d com o detalhe em B+, c B+–B+):** o sort-merge
  aproveita a ordem da B+, ordena só o outro lado (sort-one) ou nenhum (ordered, em c) e
  passa a ser o melhor. Em c B+–B+ ele dá o menor custo da combinação inteira, e o
  nested-loop indexado fica a poucos blocos dele. As buscas chegam em ordem de chave, e as
  folhas e os níveis de cima da árvore ficam no buffer entre uma busca e a seguinte.
- **Um lado em hash (b e d com hash; c com hash de parâmetros diferentes):** o hash join usa
  o arquivo já particionado (prepartitioned) e ganha. Na configuração c com o mesmo número de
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
  lógico (chave, seq). Cada registro desce a árvore, e ordenar os ponteiros não se aplica
  (arquitetura §5, `selection._can_sort_ptrs`): as duas linhas são iguais. A faixa em hash
  primário é `N/A`.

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
parte das releituras do interno. No indexado, o LRU guarda os níveis de cima da árvore. No caso
de *flooding* (DATA logo abaixo do tamanho do interno), o MRU lê uma fração pequena do que o LRU
lê, que é o exemplo clássico do SKS §13.5.1.

**Por que MRU no hash join e no sort-merge (D-P6-15).** A regra do grupo é a mesma para toda
operação: vale a política de menor contagem de blocos, sem limiar de empate. A escolha é por
**consistência**: a contagem é exata, e qualquer limiar seria uma segunda regra arbitrária. Por
essa regra, o hash join e o sort-merge ficaram com MRU.

> **Observação.** Os livros tratam o LRU como a política geral e recomendam o MRU só para
> releituras como as do nested-loop (SKS §13.5.1). No hash join e no sort-merge a diferença
> medida a favor do MRU é pequena (ver a tabela da política), e na prática as duas políticas
> empatam. Mesmo assim, o grupo preferiu manter a regra única a abrir uma exceção para seguir
> o padrão do livro.

## Ocupação e manutenção (§6.1.1)

A tabela de ocupação compara as cópias de manutenção antes e depois de +10% de inserções e
−10% de remoções intercaladas (D-P6-12). O **heap** não cresce: o mapa de espaço livre manda a
inserção para o slot liberado por uma remoção. Sobram slots livres, que só um `reorganize`
recupera. O **hash** cresce em blocos de overflow: o registro novo tem de ir para o bucket da
sua chave, e o espaço liberado está em outros buckets. A cadeia média aumenta e a busca por
igualdade passa a custar um pouco mais. As **B+** aparecem só com a ocupação depois da carga em
massa (D-P3-01): são só leitura, e o "depois" da manutenção não existe para elas, o que é uma
limitação declarada.

## Estimado × medido

A tabela "Estimado × medido" resume as 235 linhas comparadas. A maioria fica dentro da
tolerância (10% ou 1 bloco), e todas as que ficam fora têm motivo. Os motivos mais frequentes:

- **Reaproveitamento do buffer:** as fórmulas de P4/P5 não assumem que uma página lida volte a
  ser útil. No nested-loop indexado, a raiz e o nível interno da B+ ficam no buffer entre as
  buscas (os hits estão em INDEX), e cada busca lê só a folha. Por isso o medido fica bem abaixo
  do estimado.
- **Posição do registro:** a igualdade UNIQUE pelo scan para no registro achado; a fórmula dá a
  média b/2, e a média das 20 consultas fica dentro da tolerância.
- **Distribuição não uniforme:** a estimativa da faixa supõe `cr` uniforme entre min e max, e a
  base tem `cr` com distribuição normal truncada (D-P6-03).
- **Páginas temporárias:** runs e partições que ficam em WORK não são gravadas e não são
  relidas.
- **Ponteiros ordenados:** a fórmula do secundário supõe um bloco por ponteiro.

Nenhuma diferença ficou sem explicação (seção "Diferenças não explicadas").
