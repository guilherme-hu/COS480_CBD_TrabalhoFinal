# Conclusão

## Busca pontual e faixa

Para uma carga dominada por buscas pontuais por DRE, recomendamos o hash primário
nessa coluna. A busca leu um bloco, ante três na B+ primária e uma média de 877,8
na varredura. Se o arquivo já for heap, o índice hash secundário atende em dois
blocos. Esses ensaios usaram as áreas padrão do buffer e a política da matriz.

A B+ primária em CR teve o menor custo nas duas faixas: 21 blocos para cerca de
1% e 859 para cerca de 50%. Para a faixa estreita, um índice B+ secundário é uma
alternativa quando o arquivo já está organizado por outro atributo. Para a faixa
de 50% sobre heap, a varredura leu 1.664 blocos. O secundário leu 22.715 com os
RIDs na ordem do índice e 1.730 ao ordená-los por bloco. A ordem física reduz o
custo do secundário, mas a varredura ainda tem vantagem nesse caso.

## Junções mestre-detalhe

Na junção de curso com disciplina sobre heap, os três algoritmos executados em
a empataram em 23 blocos. Em curso–aluno, usar curso como externo no nested-loop
em blocos ou como construtor do hash join permite fazer uma leitura de cada
tabela, somando 1.666 blocos. Forçar aluno como construtor aciona o GRACE e faz
a concentração por curso pesar: foram 9.473 blocos. Um número de buckets escolhido
pelo lado pequeno também pode prejudicar o INL. No par hash compatível de
curso–aluno, $N=3$ resultou em cadeias longas e 27.832 leituras no INL.

Em aluno–inscrição, já compensa organizar pela chave de junção. Com B+ nos dois
lados, o sort-merge lê as folhas em ordem e transfere 5.598 blocos. O nested-loop
indexado nessa organização fica 13 blocos acima. Se a carga também favorece
hashing, arquivos com o mesmo número de buckets e a mesma semente permitem
bucket-join em 6.241 blocos. Quando só um lado pode ser organizado, o detalhe
maior oferece o melhor reaproveitamento medido: 8.928 blocos para sort-merge
com inscrição em B+ e 9.378 para hash join com inscrição em hash.

Sobre dois heaps, GRACE é a primeira escolha com WORK de 64 páginas, a 15.403
blocos. Com WORK de 16, GRACE transfere 25.876, ante 42.730 do sort-merge. Com
256 páginas, o sort-merge precisa de uma fusão por lado e transfere 15.194,
155 blocos a menos que GRACE. Esses resultados comparam a junção grande em a.
A menor reserva possível para os demais arranjos ficou fora do ensaio.

## Buffer pool e manutenção

O nested-loop em blocos aproveita MRU com *toss-immediate* desligado. Na faixa de
buffer em que o interno quase cabe em DATA, essa política preservou boa parte do
início do arquivo para a próxima passada. No INL de maior porte com B+ no detalhe,
LRU foi mais eficaz pela localidade nos dados: a área INDEX registrou o mesmo
número de acertos nas duas políticas. Para sort-merge e hash join, o maior ganho
em transferências nas linhas do ensaio de política ficou abaixo de 0,5%.
A leitura antecipada no INL testado reduziu seeks em 2,9%, com 47 leituras a
mais nas folhas da tabela interna. O ganho depende da importância de buscas
sequenciais em relação ao volume de blocos transferidos.

Quando o espaço após manutenção é importante, heap é um candidato. O heap de
aluno ficou em 1.666 blocos e o de inscrição passou de 3.451 para 3.452. O hash
de aluno por DRE permaneceu estável. O de inscrição teve o overflow elevado
de 39 para 96 blocos. O ensaio descreve essas cópias e seus índices, sem medir
o custo de consultas depois das alterações.

## Limites da avaliação

A rodada usa dados sintéticos em escala 1 e blocos de 4 KiB. Das 235 configurações
válidas, 170 ficaram na tolerância de 10% ou um bloco para leituras e gravações.
As demais receberam rótulos automáticos. Casos como acesso às folhas, distribuição
do CR e descarte de temporários precisam dos contadores próprios para confirmar a
explicação.

O nested-loop em blocos ficou sem medição nas 36 combinações em b–e onde rodou o
indexado. Os caminhos por varredura ignoram índices instalados nas variantes de
heap. Os secundários B+ em CR agrupam referências por chave, e o agrupamento
físico por CR foi avaliado separadamente com B+ primária. Como a B+ é somente
leitura após a carga em massa, o ensaio de manutenção cobre heap e hash.
A comparação com SQLite usa a quantidade de linhas e o checksum das chaves,
sem verificar todas as colunas da saída. A avaliação de autoria e os testes de
estresse estão no relatório de IA e em `POST_MORTEM.md`.

# Referências {.unnumbered}

- SILBERSCHATZ, A.; KORTH, H. F.; SUDARSHAN, S. *Database System Concepts*. 7. ed. McGraw-Hill, 2020. Caps. 13–15.
- ELMASRI, R.; NAVATHE, S. B. *Fundamentals of Database Systems*. 7. ed. Pearson, 2016. Caps. 16–19.
