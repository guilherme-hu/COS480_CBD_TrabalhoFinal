# Conclusão

## O que os resultados mostram

Três ideias resumem o capítulo 5.

**A organização física pesa mais que o algoritmo.** Em aluno $\bowtie$ inscricao, trocar
de algoritmo sobre os mesmos heaps vai de 93.422 (nested-loop em blocos) a 15.403
blocos (GRACE), um fator de 6. Organizar as duas tabelas pela chave da junção leva o
custo a 5.598, mais um fator de 2,8 sobre o melhor algoritmo sem organização. Nas
junções em que uma tabela cabe na memória, a organização deixa de importar.

**Índice secundário é a melhor e a pior escolha, conforme a seletividade.** Para
poucos registros (igualdade, faixa de 1%), ele lê uma fração da tabela. Para muitos
(faixa de 50%, ou a junção com um detalhe grande), cada registro custa um bloco ao
acaso, e o custo passa o da varredura (ou do GRACE) por um fator de 14 na faixa e de
mais de 30 na junção. Ordenar os ponteiros por
bloco antes de buscar os registros desfaz a maior parte do prejuízo.

**A política de buffer só importa onde há releitura.** O MRU vence no laço interno do
nested-loop em blocos, de pouco (1,4%) na configuração-base a muito (13 vezes) quando
o interno quase cabe na área de dados. O LRU vence no nested-loop indexado, onde as
buscas voltam às mesmas folhas. Em todo o resto, a escolha mudou menos de 0,5%.

## Recomendações por carga de trabalho

A Figura \ref{fig:recomenda} reúne as recomendações. Cada uma vem de uma medição do
capítulo 5.

```{=latex}
\begin{figure}[htbp]\centering
\diagRecomenda
\caption{Configuração física recomendada para cada tipo de carga, com o custo medido
que a sustenta.}\label{fig:recomenda}
\end{figure}
```

**Organização primária.**

- Carga dominada por busca pontual por chave única: **hash primário** na chave, com
  $N$ para fator de carga 0,8. Lê 1 bloco, contra 3 na B+ e 877,8 em média na
  varredura.
- Carga dominada por faixas num atributo: **B+ primária** nesse atributo. Lê só as
  folhas da faixa (21 blocos em 1%, 859 em 50%) e é o melhor caminho nas duas
  seletividades.
- Junções mestre-detalhe entre tabelas grandes: **as duas tabelas organizadas pela
  chave da junção**, em B+ (sort-merge, 5.598 blocos) ou em hash com o mesmo $N$ e a
  mesma semente (bucket-join, 6.241). Se só uma puder ser organizada, a **do
  detalhe**, que é a maior (8.928 com B+, 9.378 com hash). Dois hash com parâmetros
  diferentes não ajudam (16.734, pior que heaps).
- Carga com inserções e remoções frequentes: **heap**, que reaproveita o espaço
  liberado sem crescer. O hash com chave muito repetida acumula overflow (de 39 para
  96 blocos em inscricao.dre). Nesta implementação a B+ não aceita alterações.

**Índices.**

- Chave única com a primária ocupada por outro atributo: **índice hash secundário**
  (2 blocos por busca).
- Faixa com a primária ocupada: **B+ secundária**, que compensa para seletividade
  baixa (485 contra 1.664 blocos em 1%). Para faixas largas, **ordenar os RIDs por
  bloco** (1.730 em 50%) ou simplesmente varrer (1.664).
- **Não usar índice secundário no detalhe grande como caminho de junção**: o
  nested-loop indexado e o sort-merge por esse índice custam de 485 mil a 576 mil
  blocos, contra 15.403 do GRACE sobre os mesmos heaps.

**Algoritmo.** Se a tabela menor cabe em $M - 2$ páginas, hash join em memória ou
nested-loop em blocos, com a menor por fora ou como construtora ($b_r + b_s$). Sobre
heaps grandes, GRACE. Com as duas tabelas em B+ pela chave, sort-merge.

**Buffer pool.**

- **Áreas fixas por tipo de página**, para que uma varredura não expulse índice e
  catálogo e para que $M$ seja um número conhecido.
- **WORK** de pelo menos $\sqrt{b}$ da menor relação grande (cerca de 41 páginas aqui)
  para o GRACE particionar em um nível. Com 64 páginas o GRACE já está no mínimo
  (15.403); a partir daí, mais memória só ajuda o sort-merge (15.194 com 256).
- **DATA** é o que decide o nested-loop em blocos: com o interno quase cabendo, o
  custo cai de 94.787 para 7.180 leituras. Com 128 páginas, o ganho é pequeno.
- **Política:** MRU no nested-loop em blocos, LRU no nested-loop indexado,
  indiferente nas demais. **Toss-immediate desligado** no nested-loop em blocos, porque
  anula o MRU. **Leitura antecipada** só onde varreduras se intercalam com buscas
  (2,9% menos seeks no ensaio); numa varredura isolada não muda nada.

## Limites da avaliação

A base é sintética, em escala 1, com blocos de 4 KiB. Os números absolutos dependem
dessa escala; as relações entre configurações dependem das proporções (tabelas que
cabem e que não cabem nas áreas do buffer), que o enunciado pede.

Três lacunas em relação ao enunciado ficaram registradas. A B+ não implementa
divisão, redistribuição e fusão em atualizações (§3.4.3); a ocupação mínima está
definida e é respeitada na carga em massa, mas nunca foi exercitada por inserções, e
a manutenção cobre só heap e hash. O nested-loop em blocos foi medido só na
configuração a; nas configurações b–e, a coluna mede o nested-loop indexado, e o
custo do nested-loop em blocos é o da fórmula sobre os blocos de cada arquivo. FIFO e
Clock não foram implementados; o argumento de que dariam o mesmo resultado que o LRU
nesta carga vem da sequência de referências, e não de uma medição.

Os estimadores acertaram 170 das 235 linhas dentro de 10%. As 65 restantes têm causa
identificada nos contadores, mas três delas são limitações dos modelos que valeria
corrigir: o teto do nested-loop indexado ignora a ordem das buscas e o reuso das
páginas quentes, a seletividade do CR supõe distribuição uniforme quando um
histograma resolveria, e o fetch com RIDs ordenados não tem fórmula própria.

Por fim, o sort-merge sobre dois heaps usa um plano de memória 27% mais caro que a
alternativa preterida (seção \ref{sec:operadores}), o que favorece o GRACE na
comparação com $M = 64$. A conclusão "GRACE sobre heaps" se mantém com o plano
melhor (18.667 estimados contra 15.403), mas a distância diminui.

A avaliação da autoria, com os prompts, o código bruto da IA, os defeitos achados e os
testes de estresse, está no relatório de IA e em `POST_MORTEM.md`.

# Referências {.unnumbered}

- SILBERSCHATZ, A.; KORTH, H. F.; SUDARSHAN, S. *Database System Concepts*. 7. ed. Nova York: McGraw-Hill, 2020. Caps. 13–15 e 24.
- ELMASRI, R.; NAVATHE, S. B. *Fundamentals of Database Systems*. 7. ed. Hoboken: Pearson, 2016. Caps. 16–19.
