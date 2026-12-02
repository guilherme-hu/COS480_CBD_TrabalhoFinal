```{=latex}
\clearpage
```

# Introdução

## Pergunta e métrica

O enunciado pede uma resposta para uma pergunta prática: qual configuração do
gerente de armazenamento processa melhor uma dada carga de trabalho sobre uma
dada base? Para responder, o Grupo 3 construiu um SGBD didático em Python e uma
bancada que executa cada seleção e cada junção sob várias organizações de
arquivo, índices e configurações de buffer. O código, os scripts de geração da
base e de execução da bancada e os arquivos de resultados estão no repositório
do grupo:
<https://github.com/guilherme-hu/COS480_CBD_TrabalhoFinal>.

A unidade de comparação é o **bloco transferido** entre o disco simulado e o
buffer pool: a soma das leituras e gravações físicas. Escolhemos essa medida
porque ela não depende da máquina, se repete igual entre execuções e é a mesma
que os livros usam nas fórmulas de custo (SKS §15.2, p. 692; E&N §19.4–19.5, p. 714). O número de
*seeks* (acessos que não continuam do bloco anterior) e os contadores do buffer
(requisições, acertos e faltas) entram como explicação: eles mostram *por que*
dois planos com custo parecido no papel acessam o disco de formas diferentes.

## O que foi construído

O sistema segue as quatro camadas sugeridas no enunciado (Figura \ref{fig:pilha}).
Cada camada usa só a interface da camada logo abaixo, definida em
`cbd/contracts.py`, e só o buffer pool chama o gerente de arquivos. Essa regra
garante que toda leitura feita por um operador passe pelos mesmos contadores:
uma leitura "por fora" do buffer deixaria a contagem menor do que a real, que é o
primeiro erro da lista do §7.1 do enunciado.

```{=latex}
\begin{figure}[htbp]\centering
\diagPilha
\caption{As quatro camadas do sistema e quem implementou cada uma. As setas indicam a
única dependência permitida: de uma camada para a de baixo.}\label{fig:pilha}
\end{figure}
```

- **Camada 4 (P1):** arquivos de blocos fixos com contadores de I/O e um buffer
  pool dividido em áreas, com LRU, MRU, *toss-immediate* e leitura antecipada.
- **Camada 3 (P2, P3):** formato de registro, página com slots, heap, hash
  estático, árvore B+ primária e secundária, índice hash secundário e catálogo.
- **Camada 2 (P4, P5):** seleção por varredura e por índice, nested-loop em
  blocos e indexado, ordenação externa, sort-merge e hash join (em memória,
  GRACE e variantes que reaproveitam arquivos hash).
- **Camada 1 (P6):** gerador da base, carga física das variantes, matriz de
  experimentos, referência SQLite, comparação estimado × medido e este relatório.

## Escopo

Fizemos tudo o que o enunciado marca como obrigatório e nada do que ele marca como
opcional. Entram as cinco organizações primárias (heap, B+ e hash, estes dois com
chave UNIQUE e NOT UNIQUE), os métodos de acesso da tabela do §4.2, o NATURAL JOIN
mestre-detalhe nas três combinações de tamanho com os três algoritmos e as
configurações a–e, e as seleções por igualdade em campo UNIQUE (`aluno.dre`) e
por faixa em campo NOT UNIQUE (`aluno.cr`), com seletividades de 1% e 50%.
Ficaram fora os dois equijoins opcionais e a faixa em campo UNIQUE.

Há três limitações que o leitor deve ter em mente desde já, porque reaparecem
nos resultados: a árvore B+ é construída por carga em massa e depois só é lida
(seção \ref{sec:bmais}); o nested-loop em blocos só foi medido na configuração a, e
nas configurações b–e a coluna "nested-loop" mede o nested-loop indexado (seção
\ref{sec:config}); e as políticas FIFO e Clock não foram implementadas (seção
\ref{sec:buffer}).

## Resultados em uma página

- **Busca por chave:** o hash primário em `dre` lê 1 bloco; o índice hash
  secundário, 2; a B+ primária, 3 (a altura); a varredura, 877,8 em média.
- **Faixa:** a B+ primária em `cr` lê só as folhas da faixa (21 blocos em 1%,
  859 em 50%). O índice secundário vence a varredura em 1% (485 contra 1.664),
  mas perde por 14 vezes em 50% (22.715), a menos que os ponteiros sejam
  ordenados por bloco antes da leitura (1.730).
- **Junção pequena com grande:** se o lado pequeno cabe na memória, nested-loop
  e hash join leem cada tabela uma vez (1.666 blocos); a organização física
  não ajuda, mas um índice secundário mal usado custa 20 vezes mais.
- **Junção grande com grande:** sobre dois heaps, o GRACE hash join é o melhor
  (15.403 blocos). Organizar as duas tabelas pela chave da junção corta o custo
  para 5.598 (sort-merge sobre B+) ou 6.241 (bucket-join sobre hash com os mesmos
  parâmetros). Um índice secundário no lado detalhe leva o custo a meio milhão.
- **Buffer:** a política só muda o resultado onde há releitura. MRU ganha no
  nested-loop em blocos e LRU no indexado; nos demais operadores a diferença
  ficou abaixo de 0,5%.

O capítulo 2 justifica cada decisão de projeto, o 3 descreve a base, o 4 a
metodologia, o 5 analisa os resultados e o 6 reúne as recomendações. Os
cartões de decisão citados como D-Px-NN estão em `docs/decisoes/` e trazem, para
cada escolha, as opções preteridas e os números do debate.
