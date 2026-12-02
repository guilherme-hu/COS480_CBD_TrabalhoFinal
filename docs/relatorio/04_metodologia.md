# Metodologia

## Carga de trabalho

A matriz mede três junções mestre-detalhe: curso com disciplina, curso com aluno
e aluno com inscrição. São os pares menor–menor, menor–maior e maior–maior.
O símbolo $\bowtie$ representa a igualdade entre a chave primária do mestre e
a chave estrangeira do detalhe. O mestre é sempre `r`.

As 20 buscas por DRE usam valores sorteados com semente fixa. Cada chave é única
e devolve uma linha. As faixas em CR usam o limiar da cauda superior de 1%
(CR ≥ 9,76) e o da cauda inferior de 50% (CR ≤ 6,45). Com os empates nos
limites, elas retornam 509 e 25.058 linhas, respectivamente.

## Configurações físicas

Sort-merge e partition-hash rodam nas configurações a–e do enunciado. A coluna de
nested-loop usa o algoritmo em blocos (BNL) em a e o indexado (INL) em b–e.
As 36 combinações de BNL em b–e ficaram sem medição. Em b e d, a organização
primária pela chave pode ficar no mestre ou no detalhe. Em c, há pares B+ e
pares hash. Para hash, comparamos parâmetros compatíveis, que permitem
bucket-join, e incompatíveis. Os caminhos por varredura ignoram os índices
já instalados nas variantes de heap.

As seleções usam varredura (a), organização primária (b) e índice secundário (c).
Nas faixas, a B+ secundária é testada sobre heap, B+ e hash, com e sem ordenar
os ponteiros por bloco. O hash primário não oferece busca por faixa.

## Buffer e fatores

A configuração-base usa 4 KiB por bloco. O buffer reserva 8 páginas a
CATALOG, 64 a INDEX, 128 a DATA e 64 a WORK. A carga é feita em massa, e
os testes-base usam descarte imediato e leitura antecipada desligados.
Variamos unicamente o fator que cada ensaio pretende medir. O tamanho
de bloco permanece fixo (D-P1-01, D-P6-02).

A política é escolhida por classe de operação pela menor soma de leituras,
com desempate por seeks e depois por LRU (D-P6-15). O ensaio selecionou MRU
para BNL, sort-merge, hash join e busca por índice. Para INL e varredura,
a escolha foi LRU. A varredura empatou nos dois indicadores.

## Execução e validação

Calculamos o custo estimado antes da medição. O comando `eng.cold()` grava
páginas sujas, esvazia o buffer e zera os contadores. A bancada chama o
operador e consome toda a saída para completar a medição. Em seguida,
`eng.snapshot()` registra leituras, gravações e seeks, além de requisições,
acertos, faltas e taxa de acerto do buffer. A rodada verifica que nenhuma
página ficou fixada ao final.

SQLite executa a consulta de referência sobre os mesmos dados. Comparamos o
número de linhas e a soma, módulo $2^{64}$, dos hashes das chaves da saída.
A ordem das linhas não afeta essa assinatura. Uma alteração em outro campo
da saída pode passar sem ser detectada. Os caminhos sem suporte, como a faixa
por hash primário, são registrados como `N/A`.

## Repetições e identificação dos dados

Cada configuração roda de três a dez vezes. A bancada encerra a série quando
a variação de tempo nas três últimas repetições cai abaixo de 5%, ou quando
atinge o teto. Ela confere os contadores em todas as execuções. A igualdade
`select.eq_dre_05.b_hash` atingiu dez repetições e ainda apresentou 5,26% de
variação nos tempos finais registrados. Sua contagem de I/O ficou estável.

O CSV bruto identifica a base pelos 12 primeiros hexadecimais do SHA-256 de
`workload.json`. A rodada pode ser retomada sem repetir as execuções já
registradas. O resumo usa a mediana e mantém separadas as bases.
