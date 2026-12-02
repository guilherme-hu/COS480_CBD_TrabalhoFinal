# Resultados

Na rodada em escala 1, as 235 configurações executadas passaram pela validação
com SQLite. A matriz registra também dois casos `N/A`, correspondentes a faixas
por hash primário. O CSV bruto contém 879 linhas: 877 execuções e os dois
registros `N/A`. Nas figuras de custo, as barras mostram leituras mais
gravações e os traços mostram a estimativa. As tabelas do fim deste capítulo
conservam os valores por configuração.

## Junções

### Curso e disciplina

![Junção de curso com disciplina. Nested-loop em blocos em a e indexado em b–e.](../../results/figs/joins_small_small.png)

Curso e disciplina cabem juntos na área de dados da configuração-base. Em a, uma
leitura dos dois heaps soma 23 blocos, atingidos pelos três algoritmos. Nas outras
configurações, a ocupação do arquivo e as páginas do índice mudam o custo, que não
passou de 31 blocos. Para essa carga isolada, organizar por chave ou criar índices
não reduziu o mínimo observado.

### Curso e aluno

![Junção de curso com aluno. Nested-loop em blocos em a e indexado em b–e.](../../results/figs/joins_small_large.png)

Com curso na memória, o nested-loop em blocos e o hash join leem aluno uma vez:
1.666 blocos na configuração a. A ordenação externa de aluno encarece o
sort-merge. Quando aluno já está em B+ pela chave, o sort-merge pode empatar com
o hash join na mesma configuração. As leituras pelo índice secundário de
aluno.curso custam dezenas de milhares de blocos quando a ordem do índice
percorre registros espalhados no heap.

Forçar aluno como construtor do hash join eleva o custo de 1.666 para 9.473
blocos. O construtor excede WORK, e as chaves mais frequentes de curso não se
separam quando a semente muda. A execução usa o laço em blocos nas partições
que continuam grandes. No INL sobre o par hash compatível (`c_hash_eq`), as
buscas pagam cadeias longas porque ambos os lados usam os três buckets de
curso. Foram 27.832 blocos para o INL e 1.668 para hash join em memória.
Escolher parâmetros para reusar buckets pode, portanto, piorar a busca pontual.

### Aluno e inscrição

![Junção de aluno com inscrição. Nested-loop em blocos em a e indexado em b–e.](../../results/figs/joins_large_large.png)

Sobre dois heaps, GRACE transfere 15.403 blocos. Sort-merge transfere 25.455,
e o nested-loop em blocos, que relê inscrição a cada lote de aluno, 93.422.
Com os dois lados em B+ pela chave, basta ler 1.660 folhas de aluno e 3.938 de
inscrição, totalizando 5.598 no sort-merge. Nessa mesma organização, o INL faz
as buscas em ordem de DRE e aproveita as páginas já carregadas. O custo medido
de 5.611 corresponde às folhas mais 13 páginas internas de inscrição.

A organização do detalhe oferece o melhor reaproveitamento quando só um
lado pode ser organizado. Sort-merge sobre inscrição em B+ transfere 8.928
blocos, pois só ordena aluno. Com inscrição em hash, o hash join divide só a
outra entrada e transfere 9.378. Se ambos estão em hash mas os parâmetros
divergem, `c_hash` executa GRACE e transfere 16.734 blocos. No par compatível
`c_hash_eq`, bucket-join e INL empatam em 6.241. Quando a busca usa um secundário
sobre o heap de inscrição, a dispersão dos registros eleva o custo de INL e
sort-merge a centenas de milhares de blocos. GRACE varre as entradas e evita
esse caminho.

## Seleções

![Buscas por DRE e faixas por CR, separadas por caminho de acesso.](../../results/figs/selecoes.png)

A igualdade por DRE usa um bloco no hash primário e dois no hash secundário
sobre heap. A B+ primária usa três. A varredura para quando acha o registro:
nas 20 buscas, leu em média 877,8 blocos, ante 832 estimados pela média de meio
arquivo.

A B+ primária em CR lê só as folhas da faixa e, quando há limite inferior, a
descida até a primeira delas. Na faixa de 1%, leu dois nós internos e 19 folhas;
na faixa de 50%, começou na primeira folha e leu 859 folhas. No heap, a B+
secundária leu 485 blocos na faixa estreita e 22.715 na larga. Ordenar os RIDs
reduziu o custo da faixa larga a 1.730, ante 1.664 da varredura. As variantes
sobre B+ e hash em DRE se beneficiam pelo mesmo motivo: o RID identifica o bloco
físico e permite agrupar pedidos ao mesmo bloco.

## Descarte, antecipação e memória de trabalho

![Efeito do toss-immediate sobre o total de blocos.](../../results/figs/fator_toss.png)

O *toss-immediate* deixa os scans isolados em 1.664 blocos. No nested-loop em
blocos, ligar o descarte com MRU eleva o custo de 93.422 para 94.787 leituras.
A fila de descarte é consultada antes da política, e a execução perde os
acertos que MRU obtinha nas passadas seguintes.

![Efeito do prefetch sobre o número de seeks.](../../results/figs/fator_prefetch.png)

Com leitura antecipada, o INL que intercala a varredura de aluno com buscas em
inscrição reduz os seeks de 50.327 para 48.890 e acrescenta 47 leituras.
O externo percorre seus 1.664 blocos nos dois casos e INDEX lê 13 páginas.
Subtraindo esses valores do total físico de leituras, as folhas do lado
interno respondem por 52.774 leituras sem antecipação e 52.821 com ela.
Os scans isolados têm a mesma contagem de leituras e seeks com ou sem o recurso.

![Efeito do tamanho de WORK na junção de aluno com inscrição sobre heaps.](../../results/figs/fator_work.png)

De 16 a 256 páginas de WORK, o sort-merge cai de 42.730 para 15.194 blocos
com a redução de passadas de fusão. GRACE cai de 25.876 para 15.349, pois com
16 páginas precisa de dois níveis de partição e com 256 precisa de um.
Na configuração-base, de 64 páginas, GRACE ainda transfere menos que sort-merge.

## Política de substituição

No nested-loop em blocos, MRU preserva parte do início do interno para a próxima
passada. Com DATA ajustada logo abaixo do tamanho do interno, o ensaio de
*flooding* mostra 7.180 leituras com MRU e 94.787 com LRU. No INL de maior porte
com B+ no detalhe, LRU lê 54.451 blocos e MRU lê 55.840. Ambos registram 99.987
acertos em INDEX. A diferença surge em DATA, onde LRU registra 1.561 acertos
e MRU, 172.

Nas duas linhas de sort-merge e nas duas de hash join usadas para a política,
a escolha de MRU muda pouco o total de blocos. Na seleção por índice, o ganho
de MRU está concentrado na faixa larga com RIDs na ordem do índice, que deu
22.715 leituras contra 23.190 com LRU. Os caminhos que percorrem as folhas ou
ordenam os ponteiros tiveram empate em leituras. A escolha por classe soma
leituras nas linhas do ensaio, com desempate por seeks e depois por LRU.

## Ocupação e manutenção

Nos heaps, o reaproveitamento de espaço deixou aluno em 1.666 blocos e inscrição
passou de 3.451 para 3.452. O hash de aluno em DRE ficou em 2.085 blocos e sem
overflow. No hash de inscrição, as matrículas de um aluno compartilham o bucket,
e o overflow subiu de 39 para 96 blocos. As linhas de B+ registram a ocupação
depois da carga inicial, conforme o limite de somente leitura. O CSV de ocupação
separa dados, metadados e estruturas auxiliares nas variantes medidas.

## Diferenças entre estimativas e medições

O comparador aplica a tolerância de 10% ou um bloco a leituras e gravações
separadamente. Das 235 configurações com medição, 170 ficaram na tolerância,
e as demais receberam rótulos automáticos. Os rótulos apontam hipóteses a
examinar com os contadores de área e os detalhes da execução.

Na seleção por faixa, a distribuição real de CR altera o número de folhas e
ponteiros visitados em relação à aproximação uniforme. No INL com hash no
interno, cobrar a cadeia mais longa a cada busca resulta em um teto. A
posição do registro explica a variação da igualdade por varredura em torno
da estimativa de meio arquivo. O estimador também mantém o custo convencional
de fetch na faixa com ordenação dos RIDs, que na execução reutiliza mais blocos.

Nas junções, as páginas temporárias podem ser retidas ou descartadas antes
da gravação. A densidade do arquivo temporário também importa. Na configuração
`c_hash`, os arquivos somam 6.434 blocos de entrada, mas as partições gravadas
somam 5.150. Uma gravação e uma releitura por página dão
$6.434 + 2\times 5.150 = 16.734$ transferências. O modelo parte da ocupação dos
arquivos de origem, que usam fator de carga de 0,8.
