## Volumes e cardinalidades

Gerado de `results/base_stats.csv`. Tamanho médio do registro em bytes, no formato do P2. V(A) só nas colunas usadas em junções e seleções, sem contar nulos.

| Tabela | n | Registro (B) | V(A) |
| :--- | ---: | ---: | :--- |
| curso | 50 | 132,5 | codigo = 50 |
| disciplina | 1.000 | 80,2 | curso = 50 |
| turma | 10.000 | 38,0 | — |
| aluno | 50.000 | 129,7 | cr = 922, curso = 50, dre = 50.000 |
| inscricao | 500.000 | 24,0 | dre = 49.997 |
| detalhes | 50.000 | 111,8 | — |

## Blocos e fator de blocagem

Empacotamento heap calculado com o codec do P2 e a slotted page (cabeçalho de 10 bytes e slot de 4 bytes), enchendo cada bloco na ordem de carga, como o `HeapFile.bulk_load`. Nas tabelas carregadas pela pilha real (curso, disciplina, aluno e inscricao), o número coincide com os blocos de dados medidos depois da carga (coluna `b` de `base_stats.csv`); turma e detalhes não são carregadas e ficam só com o cálculo.

| Tabela | b (B = 4096) | bfr (B = 4096) |
| :--- | ---: | ---: |
| curso | 2 | 25,0 |
| disciplina | 21 | 47,6 |
| turma | 104 | 96,2 |
| aluno | 1.664 | 30,0 |
| inscricao | 3.449 | 145,0 |
| detalhes | 1.443 | 34,7 |

## Adequação das combinações de tamanho

Critério (P6 §2.3): a tabela menor cabe em M − 2 blocos e a maior tem pelo menos 10 × DATA blocos, com as áreas padrão do buffer em B = 4096 (D-P1-01, D-P1-06):

| B | WORK = M | DATA | menor ≤ | maior ≥ |
| ---: | ---: | ---: | ---: | ---: |
| 4096 | 64 | 128 | 62 | 1.280 |

| Combinação | B | Situação |
| :--- | ---: | :--- |
| small_small | 4096 | ok |
| small_large | 4096 | ok |
| large_large | 4096 | ok |
