# Metodologia

## Como uma medição é feita

A Figura \ref{fig:bancada} mostra o caminho de uma medição. A bancada gera a base,
carrega de uma vez todas as variantes físicas e percorre a matriz. Para cada linha,
calcula primeiro o custo estimado (a função `*_cost` irmã de cada operador, com as
estatísticas reais dos arquivos), depois esvazia o buffer (`eng.cold()`: grava as
páginas sujas, descarta todas e zera os contadores), executa o operador consumindo
toda a saída, tira o *snapshot* dos contadores e valida o resultado contra o SQLite.
A janela de medida contém só o operador: nem o estimador nem a validação entram na
contagem.

```{=latex}
\begin{figure}[htbp]\centering
\resizebox{\linewidth}{!}{\diagBancada}
\caption{Da semente ao CSV (em cima) e a janela de medida de cada linha da matriz
(embaixo). Nenhum número do relatório é digitado: todos saem de \texttt{results/}.}
\label{fig:bancada}
\end{figure}
```

Cada linha registra os indicadores do §6.1: leituras e gravações físicas (separadas
em sequenciais e aleatórias), seeks, requisições ao buffer, acertos, faltas e taxa
de acerto (no total e por área), páginas sujas gravadas na expulsão e gravações
forçadas. O indicador principal é **blocos transferidos = leituras + gravações**.

## Carga de trabalho

### Junções

As três junções são NATURAL JOINs mestre-detalhe, sempre da chave
primária do mestre (`r`) com a chave estrangeira do detalhe (`s`): curso $\bowtie$
disciplina pelo código do curso, curso $\bowtie$ aluno pelo curso e aluno $\bowtie$
inscricao pelo DRE. O símbolo $\bowtie$ (junção) indica que o resultado tem uma
linha para cada par (mestre, detalhe) com a mesma chave.

### Seleções

A seleção $\sigma$ devolve as linhas que satisfazem um predicado. Na
igualdade em campo UNIQUE, $\sigma_{dre = v}(\text{aluno})$, medimos 20 valores de
$v$ sorteados com semente fixa, e cada busca devolve uma linha. Na faixa em campo
NOT UNIQUE, os limiares foram escolhidos na distribuição real do CR:
$\sigma_{cr \geq 9{,}76}$ devolve 509 alunos (1%) e $\sigma_{cr \leq 6{,}45}$ devolve
25.058 (50%).

## Configurações físicas {#sec:config}

As cinco configurações do §5.1 viram 13 arranjos físicos, porque b e d podem pôr a
organização no mestre ou no detalhe e com B+ ou hash, e c pode juntar dois B+, dois
hash com parâmetros diferentes ou dois hash com o mesmo $N$ e a mesma semente
(Figura \ref{fig:configs}). Nos gráficos, cada arranjo aparece com a organização de
`r` em cima e a de `s` embaixo.

```{=latex}
\begin{figure}[htbp]\centering
\resizebox{\linewidth}{!}{\diagConfigs}
\caption{Os 13 arranjos físicos das configurações a–e. Cada coluna mostra como
estão o mestre (r) e o detalhe (s) quanto à chave da junção.}\label{fig:configs}
\end{figure}
```

O tipo do índice secundário é o que o §4.2 manda: hash para campo UNIQUE e B+ sem
repetição de chave para NOT UNIQUE. Isso tem uma consequência que aparece nos
resultados. Em `d_s_*`, o índice secundário fica no mestre, sobre a chave primária
(UNIQUE), e portanto é um índice hash: ele não entrega os registros em ordem, e o
nested-loop indexado usa o mestre como externo, onde o índice não serve. Por
construção, `d_s_btree` e `d_s_hash` medem o mesmo que `b_s_btree` e `b_s_hash`.
Em `d_r_*` e em `e`, o índice está no detalhe, sobre a chave estrangeira (NOT
UNIQUE), e é uma B+ que o operador usa.

### O que cada coluna de algoritmo mede

Sort-merge e hash join rodam nos 13
arranjos. Na coluna "nested-loop", a configuração a mede o nested-loop em blocos,
porque não há índice; em b–e mede o nested-loop indexado, que é a variante que usa
a organização ou o índice da configuração. O nested-loop em blocos não foi medido
em b–e (36 linhas). A justificativa é que ele não consulta índice: seu custo depende
só do número de blocos de cada arquivo, $b_{ext} + \lceil b_{ext}/(M-2) \rceil
\cdot b_{int}$, e não da organização. Medi-lo em b–e repetiria a configuração a com
arquivos um pouco maiores (o hash, com fator de carga 0,8, ocupa cerca de 25% mais
blocos que o heap). Sabemos que o enunciado pede os três algoritmos em todas as
configurações; registramos a lacuna e o cálculo que a substitui.

Os caminhos de acesso são fixados pelo experimento, como pede o §1 do enunciado:
não há otimizador. Se a configuração oferece um índice que entrega a chave em ordem,
o sort-merge o usa, mesmo quando ordenar seria mais barato. Isso é proposital: a
matriz mede o custo de cada caminho, inclusive dos ruins.

### Caminhos das seleções

Medimos varredura (a), organização primária (b: B+ e hash) e índice
secundário (c). Na faixa, o índice secundário em `cr` é uma B+ e foi medido sobre
três arquivos (heap, B+ por dre e hash por dre), com e sem ordenar os RIDs por bloco
antes do fetch. O hash primário não responde faixa: as duas linhas aparecem como
N/A.

No total, a matriz tem 117 linhas de junção (3 combinações $\times$ 13 arranjos
$\times$ 3 algoritmos), mais 4 com o lado externo ou o construtor forçado; 98 de
seleção (20 igualdades em 4 caminhos e 2 faixas em 9); e 18 de fator único. As
tabelas completas estão em `docs/relatorio/gerado/` e `results/summary.csv`.

## Configuração-base e fatores

A configuração-base usa blocos de 4 KiB, buffer de 264 páginas (CATALOG 8, INDEX
64, DATA 128, WORK 64), carga em massa, e *toss-immediate* e leitura antecipada
desligados. Os fatores do §6.2 (tamanho das tabelas e seletividade) já estão na
matriz. Além deles, três ensaios variam um único fator em torno da base: memória
de trabalho (WORK = 16, 64 e 256 em aluno $\bowtie$ inscricao sobre heaps),
*toss-immediate* e leitura antecipada (8 blocos).

### Política de substituição

O §6.2 pede que a política seja a mais apropriada a
cada teste. A bancada roda as operações representativas com LRU e com MRU e escolhe,
por classe de operação, a de menos leituras; empate vai para menos seeks e depois
para LRU (D-P6-15). O ensaio escolheu MRU para o nested-loop em blocos, o sort-merge,
o hash join e a seleção por índice, e LRU para o nested-loop indexado e a varredura
(que empatou). Essa escolha vale para toda a matriz.

## Validação e repetições

O SQLite executa cada consulta sobre os mesmos dados, e comparamos o número de
linhas e a soma (módulo $2^{64}$) do hash das chaves de cada linha. As 235 linhas
executadas passaram; as 2 restantes são as faixas por hash primário (N/A). A
validação não olha as colunas fora da chave, e uma troca de valor numa delas
passaria.

Cada linha foi repetida de 3 a 10 vezes, até a variação de tempo das três últimas
ficar abaixo de 5%. Os contadores de blocos se repetiram idênticos em todas as
execuções de todas as linhas, como esperado de um disco simulado; o tempo não entra
em nenhuma análise. O resumo (`summary.csv`) guarda a mediana, e o CSV bruto
identifica a base pelos 12 primeiros dígitos do SHA-256 de `workload.json`.
