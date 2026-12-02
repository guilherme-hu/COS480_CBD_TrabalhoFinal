## Tabelas de resultados

Gerado de `results/summary.csv` (base `674aab6dbbe4`, mediana das repetições), `results/policy/choice.csv` e `results/occupancy.csv`. Blocos transferidos = leituras + gravações; entre parênteses, o estimado pela função de custo de P4/P5.

### Junções: blocos por configuração e algoritmo

Vencedor de cada configuração em negrito; em itálico, a variante que o algoritmo usou.

### curso $\bowtie$ disciplina (menor $\bowtie$ menor)

| Config. | nested-loop | sort-merge | hash join |
| :--- | :--- | :--- | :--- |
| `a` | **23** (23) *block* | **23** (23) *sort-both* | **23** (23) *in-memory* |
| `b_r_btree` | 24 (24) *indexed* | **23** (23) *sort-one* | **23** (23) *in-memory* |
| `b_s_btree` | 25 (25) *indexed* | **24** (24) *sort-one* | **24** (24) *in-memory* |
| `b_r_hash` | **24** (24) *indexed* | **24** (24) *sort-both* | **24** (24) *in-memory* |
| `b_s_hash` | **30** (30) *indexed* | **30** (30) *sort-both* | **30** (30) *in-memory* |
| `d_r_btree` | 27 (27) *indexed* | 27 (27) *ordered* | **23** (23) *in-memory* |
| `d_s_btree` | 25 (25) *indexed* | **24** (24) *sort-one* | **24** (24) *in-memory* |
| `d_r_hash` | 28 (28) *indexed* | 28 (28) *sort-one* | **24** (24) *in-memory* |
| `d_s_hash` | **30** (30) *indexed* | **30** (30) *sort-both* | **30** (30) *in-memory* |
| `c_btree` | 25 (25) *indexed* | **24** (24) *ordered* | **24** (24) *in-memory* |
| `c_hash` | **31** (31) *indexed* | **31** (31) *sort-both* | **31** (31) *in-memory* |
| `c_hash_eq` | **25** (25) *indexed* | **25** (25) *sort-both* | **25** (25) *in-memory* |
| `e` | 27 (27) *indexed* | 27 (27) *sort-one* | **23** (23) *in-memory* |

### curso $\bowtie$ aluno (menor $\bowtie$ maior)

| Config. | nested-loop | sort-merge | hash join |
| :--- | :--- | :--- | :--- |
| `a` | **1.666** (1.666) *block* | 8.356 (8.322) *sort-both* | **1.666** (1.666) *in-memory* |
| `b_r_btree` | 1.667 (101.665) *indexed* | 5.014 (4.994) *sort-one* | **1.666** (1.666) *in-memory* |
| `b_s_btree` | 1.769 (1.823) *indexed* | **1.716** (1.716) *sort-one* | **1.716** (1.716) *in-memory* |
| `b_r_hash` | **1.667** (51.664) *indexed* | 8.357 (8.323) *sort-both* | **1.667** (1.667) *in-memory* |
| `b_s_hash` | **1.694** (10.302) *indexed* | 8.339 (8.462) *sort-both* | **1.694** (1.694) *in-memory* |
| `d_r_btree` | 32.927 (50.225) *indexed* | 30.522 (46.437) *ordered* | **1.666** (1.666) *in-memory* |
| `d_s_btree` | 1.769 (1.823) *indexed* | **1.716** (1.716) *sort-one* | **1.716** (1.716) *in-memory* |
| `d_r_hash` | 32.956 (50.226) *indexed* | 30.553 (46.438) *sort-one* | **1.667** (1.667) *in-memory* |
| `d_s_hash` | **1.694** (10.302) *indexed* | 8.339 (8.462) *sort-both* | **1.694** (1.694) *in-memory* |
| `c_btree` | 1.723 (1.823) *indexed* | **1.716** (1.716) *ordered* | **1.716** (1.716) *in-memory* |
| `c_hash` | **1.695** (10.303) *indexed* | 8.340 (8.463) *sort-both* | **1.695** (1.695) *in-memory* |
| `c_hash_eq` | 27.832 (32.253) *indexed* | 8.360 (8.328) *sort-both* | **1.668** (1.668) *in-memory* |
| `e` | 32.947 (50.225) *indexed* | 30.538 (46.437) *sort-one* | **1.666** (1.666) *in-memory* |

### aluno $\bowtie$ inscricao (maior $\bowtie$ maior)

| Config. | nested-loop | sort-merge | hash join |
| :--- | :--- | :--- | :--- |
| `a` | 93.422 (94.787) *block* | 25.455 (25.565) *sort-both* | **15.403** (15.471) *grace* |
| `b_r_btree` | 465.387 (1.003.454) *indexed* | **12.005** (12.007) *sort-one* | 15.389 (15.459) *grace* |
| `b_s_btree` | 54.451 (105.615) *indexed* | **8.928** (8.930) *sort-one* | 15.892 (16.938) *grace* |
| `b_r_hash` | 473.090 (503.449) *indexed* | 25.856 (27.665) *sort-both* | **12.463** (12.513) *prepartitioned* |
| `b_s_hash` | 50.882 (101.664) *indexed* | 26.366 (30.070) *sort-both* | **9.378** (9.408) *prepartitioned* |
| `d_r_btree` | 484.842 (702.886) *indexed* | 501.902 (484.823) *ordered* | **15.389** (15.459) *grace* |
| `d_s_btree` | 54.451 (105.615) *indexed* | **8.928** (8.930) *sort-one* | 15.892 (16.938) *grace* |
| `d_r_hash` | 485.473 (703.310) *indexed* | 506.384 (489.415) *sort-one* | **12.463** (12.513) *prepartitioned* |
| `d_s_hash` | 50.882 (101.664) *indexed* | 26.366 (30.070) *sort-both* | **9.378** (9.408) *prepartitioned* |
| `c_btree` | 5.611 (105.611) *indexed* | **5.598** (5.598) *ordered* | 15.878 (16.926) *grace* |
| `c_hash` | 52.549 (102.084) *indexed* | 26.767 (32.170) *sort-both* | **16.734** (19.466) *grace* |
| `c_hash_eq` | **6.241** (152.080) *indexed* | 26.569 (31.205) *sort-both* | **6.241** (6.241) *bucket-join* |
| `e` | 576.142 (702.890) *indexed* | 505.961 (488.155) *sort-one* | **15.403** (15.471) *grace* |

### Vencedor por configuração

| Combinação | Config. | Algoritmo vencedor | Blocos |
| :--- | :--- | :--- | ---: |
| small_small | `a` | empate: nested-loop = sort-merge = hash join | 23 |
| small_small | `b_r_btree` | empate: sort-merge = hash join | 23 |
| small_small | `b_s_btree` | empate: sort-merge = hash join | 24 |
| small_small | `b_r_hash` | empate: nested-loop = sort-merge = hash join | 24 |
| small_small | `b_s_hash` | empate: nested-loop = sort-merge = hash join | 30 |
| small_small | `d_r_btree` | hash join | 23 |
| small_small | `d_s_btree` | empate: sort-merge = hash join | 24 |
| small_small | `d_r_hash` | hash join | 24 |
| small_small | `d_s_hash` | empate: nested-loop = sort-merge = hash join | 30 |
| small_small | `c_btree` | empate: sort-merge = hash join | 24 |
| small_small | `c_hash` | empate: nested-loop = sort-merge = hash join | 31 |
| small_small | `c_hash_eq` | empate: nested-loop = sort-merge = hash join | 25 |
| small_small | `e` | hash join | 23 |
| small_large | `a` | empate: nested-loop = hash join | 1.666 |
| small_large | `b_r_btree` | hash join | 1.666 |
| small_large | `b_s_btree` | empate: sort-merge = hash join | 1.716 |
| small_large | `b_r_hash` | empate: nested-loop = hash join | 1.667 |
| small_large | `b_s_hash` | empate: nested-loop = hash join | 1.694 |
| small_large | `d_r_btree` | hash join | 1.666 |
| small_large | `d_s_btree` | empate: sort-merge = hash join | 1.716 |
| small_large | `d_r_hash` | hash join | 1.667 |
| small_large | `d_s_hash` | empate: nested-loop = hash join | 1.694 |
| small_large | `c_btree` | empate: sort-merge = hash join | 1.716 |
| small_large | `c_hash` | empate: nested-loop = hash join | 1.695 |
| small_large | `c_hash_eq` | hash join | 1.668 |
| small_large | `e` | hash join | 1.666 |
| large_large | `a` | hash join | 15.403 |
| large_large | `b_r_btree` | sort-merge | 12.005 |
| large_large | `b_s_btree` | sort-merge | 8.928 |
| large_large | `b_r_hash` | hash join | 12.463 |
| large_large | `b_s_hash` | hash join | 9.378 |
| large_large | `d_r_btree` | hash join | 15.389 |
| large_large | `d_s_btree` | sort-merge | 8.928 |
| large_large | `d_r_hash` | hash join | 12.463 |
| large_large | `d_s_hash` | hash join | 9.378 |
| large_large | `c_btree` | sort-merge | 5.598 |
| large_large | `c_hash` | hash join | 16.734 |
| large_large | `c_hash_eq` | empate: nested-loop = hash join | 6.241 |
| large_large | `e` | hash join | 15.403 |

### Tabela interna e externa (§5.1.3)

curso $\bowtie$ aluno em heap (config. a), com o lado externo do nested-loop e o construtor do hash join escolhidos automaticamente e forçados nos dois sentidos.

| Algoritmo | Pedido | Lado usado | Blocos medidos (estimados) |
| :--- | :--- | :--- | :--- |
| nested-loop | outer = auto | r | 1.666 (1.666) |
| nested-loop | outer = r | r | 1.666 (1.666) |
| nested-loop | outer = s | s | 1.713 (1.718) |
| hash join | build = auto | r | 1.666 (1.666) |
| hash join | build = r | r | 1.666 (1.666) |
| hash join | build = s | s | 9.473 (5.130) |

### Seleção por igualdade em `aluno.dre` (UNIQUE), média de 20 valores

| Caminho | Leituras (média) | Seeks (média) | Estimado (média) |
| :--- | ---: | ---: | ---: |
| `a_scan` | 877,8 | 1,0 | 832,0 |
| `b_btree` | 3,0 | 3,0 | 3,0 |
| `b_hash` | 1,0 | 1,0 | 1,0 |
| `c_secondary_unsorted` | 2,0 | 2,0 | 2,0 |

### Seleção por faixa em `aluno.cr` (NOT UNIQUE)

Leituras medidas (estimadas) e seeks.

| Caminho | 1% das linhas | 50% das linhas |
| :--- | :--- | :--- |
| `a_scan` | 1.664 (1.664); 1 seeks | 1.664 (1.664); 1 seeks |
| `b_btree` | 21 (44); 3 seeks | 859 (1.106); 1 seeks |
| `b_hash` | N/A | N/A |
| `c_secondary_unsorted` | 485 (1.209); 480 seeks | 22.715 (29.932); 21.709 seeks |
| `c_secondary_sorted` | 454 (1.209); 336 seeks | 1.730 (29.932); 4 seeks |
| `c_secondary_on_btree_unsorted` | 480 (1.209); 472 seeks | 22.661 (29.926); 21.732 seeks |
| `c_secondary_on_btree_sorted` | 442 (1.209); 321 seeks | 1.726 (29.926); 4 seeks |
| `c_secondary_on_hash_unsorted` | 487 (1.209); 481 seeks | 23.184 (30.431); 22.384 seeks |
| `c_secondary_on_hash_sorted` | 456 (1.209); 360 seeks | 2.150 (30.431); 4 seeks |

### Fator: toss-immediate

L = leituras, G = gravações.

| Linha da matriz | toss = off | toss = on |
| :--- | :--- | :--- |
| `select.range_cr_0.01.a_scan` | 1.664 L / 0 G / 1 seeks | 1.664 L / 0 G / 1 seeks |
| `select.range_cr_0.5.a_scan` | 1.664 L / 0 G / 1 seeks | 1.664 L / 0 G / 1 seeks |
| `join.large_large.a.nl_join` | 93.422 L / 0 G / 54 seeks (passes = 27) | 94.787 L / 0 G / 54 seeks (passes = 27) |

### Fator: prefetch (leitura antecipada)

L = leituras, G = gravações.

| Linha da matriz | prefetch = 0 | prefetch = 8 |
| :--- | :--- | :--- |
| `select.range_cr_0.01.a_scan` | 1.664 L / 0 G / 1 seeks | 1.664 L / 0 G / 1 seeks |
| `select.range_cr_0.5.a_scan` | 1.664 L / 0 G / 1 seeks | 1.664 L / 0 G / 1 seeks |
| `join.large_large.b_s_btree.nl_join` | 54.451 L / 0 G / 50.327 seeks (passes = 50000) | 54.498 L / 0 G / 48.890 seeks (passes = 50000) |

### Fator: memória WORK

L = leituras, G = gravações.

| Linha da matriz | work = 16 | work = 64 | work = 256 |
| :--- | :--- | :--- | :--- |
| `join.large_large.a.sort_merge_join` | 23.920 L / 18.810 G / 28.040 seeks (passes = 7) | 15.270 L / 10.185 G / 13.499 seeks (passes = 4) | 10.109 L / 5.085 G / 5.218 seeks (passes = 2) |
| `join.large_large.a.hash_join` | 15.493 L / 10.383 G / 17.090 seeks (partitions = 165) | 10.258 L / 5.145 G / 8.408 seeks (partitions = 33) | 10.231 L / 5.118 G / 8.350 seeks (partitions = 8) |

### Escolha da política de substituição (D-P6-15)

Cada operação com LRU e com MRU (toss desligado). A política da matriz é a de menos leituras somadas por operação; empate em leituras decide por seeks e, depois, LRU. A linha `flood` usa DATA logo abaixo do tamanho da relação interna, só para mostrar o caso de livro, e não entra na escolha. Hits por área do buffer (D = DATA, I = INDEX, W = WORK): cada área tem a própria política, e as colunas mostram onde ela fez diferença.

| Operação | Linha | DATA | Leituras LRU | Leituras MRU | Hits LRU (D/I/W) | Hits MRU (D/I/W) | Escolhida |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| flood | `join.large_large.a.nl_join` | 3445 | 94.787 | 7.180 | 0/0/0 | 87.607/0/0 | (demonstração) |
| hash_join | `join.large_large.a.hash_join` | 128 | 10.259 | 10.258 | 0/0/0 | 0/0/1 | MRU |
| hash_join | `join.large_large.b_s_btree.hash_join` | 128 | 10.748 | 10.747 | 0/0/0 | 0/0/1 | MRU |
| nl_join.block | `join.large_large.a.nl_join` | 128 | 94.787 | 93.422 | 0/0/0 | 1.365/0/0 | MRU |
| nl_join.indexed | `join.large_large.b_s_btree.nl_join` | 128 | 54.451 | 55.840 | 1.561/99.987/0 | 172/99.987/0 | LRU |
| select.index | `select.range_cr_0.5.b_btree` | 128 | 859 | 859 | 0/0/0 | 0/0/0 | MRU |
| select.index | `select.range_cr_0.5.c_secondary_sorted` | 128 | 1.730 | 1.730 | 23.394/562/0 | 23.394/562/0 | MRU |
| select.index | `select.range_cr_0.5.c_secondary_unsorted` | 128 | 23.190 | 22.715 | 1.934/562/0 | 2.409/562/0 | MRU |
| select.scan | `select.range_cr_0.5.a_scan` | 128 | 1.664 | 1.664 | 0/0/0 | 0/0/0 | LRU |
| sort_merge_join | `join.large_large.a.sort_merge_join` | 128 | 15.342 | 15.270 | 0/0/0 | 0/0/72 | MRU |
| sort_merge_join | `join.large_large.b_s_btree.sort_merge_join` | 128 | 7.266 | 7.265 | 0/0/0 | 0/0/1 | MRU |

### Ocupação antes e depois da manutenção +10%/−10% (§6.1.1, D-P6-12)

| Cópia | Estrutura | Fase | Blocos | Registros | Overflow | Slots livres | Cadeia média ×1000 |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `aluno__heap_mnt` | data | before | 1.666 | 50.000 | 0 | 0 | — |
| `aluno__heap_mnt` | index:dre | before | 247 | 50.000 | 0 | — | 0 |
| `aluno__heap_mnt` | data | after | 1.666 | 50.000 | 0 | 207 | — |
| `aluno__heap_mnt` | index:dre | after | 247 | 50.000 | 0 | — | 0 |
| `aluno__hs_dre_mnt` | data | before | 2.085 | 50.000 | 0 | — | 0 |
| `aluno__hs_dre_mnt` | data | after | 2.085 | 50.000 | 0 | — | 0 |
| `inscricao__heap_mnt` | data | before | 3.451 | 500.000 | 0 | 0 | — |
| `inscricao__heap_mnt` | data | after | 3.452 | 500.000 | 0 | 250 | — |
| `inscricao__hs_dre_mnt` | data | before | 4.351 | 500.000 | 39 | — | 9 |
| `inscricao__hs_dre_mnt` | data | after | 4.408 | 500.000 | 96 | — | 22 |

### Ocupação das B+ depois da carga em massa (só leitura, D-P3-01)

| Variante | Estrutura | Blocos | Níveis | Folhas | Internos |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `aluno__heap` | index:cr | 130 | 2 | 5 | 1 |
| `aluno__heap` | index:curso | 125 | 1 | 1 | 0 |
| `aluno__bt_dre` | data | 1.666 | 3 | 1660 | 5 |
| `aluno__bt_curso` | data | 1.722 | 3 | 1714 | 7 |
| `aluno__bt_cr` | data | 1.723 | 3 | 1714 | 8 |
| `inscricao__heap` | index:dre | 1.449 | 2 | 221 | 1 |
| `inscricao__bt_dre` | data | 3.952 | 3 | 3938 | 13 |

### Estimado × medido

Tolerância: 10% ou 1 bloco, o que for maior (`bench/compare_cost.py`).

| Tipo | Comparados | Dentro da tolerância | Fora, com rótulo | Fora, sem rótulo |
| :--- | ---: | ---: | ---: | ---: |
| join | 131 | 99 | 32 | 0 |
| select | 104 | 71 | 33 | 0 |

**Classificação automática das diferenças:**

| Motivo | Linhas |
| :--- | ---: |
| reaproveitamento do buffer (páginas reaproveitadas entre passadas ou buscas, ex.: interno do BNL, níveis de cima do índice) | 27 |
| posição do registro no arquivo (estimativa = média b/2 do scan que para no achado) | 19 |
| distribuição não uniforme (estimativa por min/max) | 14 |
| teto do INL (D-P4-08): cada busca no hash cobrada pela cadeia mais longa, e o medido segue a cadeia média | 9 |
| páginas temporárias descartadas sem ir ao disco | 6 |
| ponteiros ordenados por bloco (estimativa assume fetch convencional) | 6 |
| páginas temporárias que ficaram no buffer não são relidas | 5 |
| skew de chaves (fallback do hash join) | 1 |

**Diferenças sem rótulo:**

Todas as diferenças fora da tolerância receberam rótulos automáticos.
