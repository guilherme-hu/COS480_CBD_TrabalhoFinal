# Conclusão

## O que os testes mostram

1. **A organização primária pela coluna do join é o que mais pesa.** No maior $\bowtie$ maior,
   ter um lado em B+ ou em hash pela chave do join derruba o custo do melhor algoritmo em
   relação à configuração a. O ganho vem de aproveitar a ordem (sort-merge) ou o
   particionamento (hash join) que o arquivo já tem. Com os dois lados em hash compatível
   (mesmo N, mesma seed), o bucket-join lê cada lado uma vez só.
2. **Índice secundário não agrupado num detalhe grande é armadilha.** Para joins e para faixas
   largas, um acesso aleatório por registro custa mais que ler o arquivo inteiro. O hash join,
   que ignora o índice, e o scan, com ou sem ponteiros ordenados, ficam abaixo.
3. **O tamanho decide quando a organização importa.** Em menor $\bowtie$ menor tudo cabe no
   buffer e as configurações empatam. Em menor $\bowtie$ maior, o algoritmo que põe a tabela
   pequena em memória lê a grande uma vez e não precisa de índice nenhum.
4. **A política de substituição importa onde há releitura.** No nested-loop em blocos o MRU
   ganha, e no *flooding* ganha por larga margem. No nested-loop indexado ganha o LRU, pela
   localidade nos blocos de dados do interno, não pela raiz do índice: os nós do índice cabem
   na área INDEX e ficam lá com qualquer política. Na seleção por índice e nos joins por
   ordenação e por hash a política é quase indiferente.
5. **Memória de trabalho** muda o sort-merge e o hash join em passadas e partições; o
   sort-merge é o mais sensível.
6. **As fórmulas dos livros acertam a maioria das linhas** (170 de 235 dentro da tolerância).
   Onde erram, o motivo é conhecido: reaproveitamento do buffer, posição do registro no scan,
   distribuição não uniforme, teto do nested-loop indexado em hash (D-P4-08) ou temporários
   que não vão ao disco. O caso extremo é o nested-loop indexado, cuja fórmula não conta o
   reuso do buffer: com `curso` em B+ (3 blocos, que ficam no buffer), `curso` $\bowtie$ `aluno`
   mede 1 667 blocos contra 101 665 estimados.

## Recomendações

Para cada tipo de carga: organização primária, índices e configuração do buffer pool. A
coluna "evidência" aponta a tabela do capítulo de resultados que sustenta a escolha.

| Carga | Organização primária | Índices | Buffer pool | Evidência |
| :--- | :--- | :--- | :--- | :--- |
| Seleção pontual por chave (igualdade em campo UNIQUE) | hash pela chave | — (ou hash secundário, se a primária for por outra coluna) | qualquer política; pouca memória basta | igualdade em `dre` |
| Faixas estreitas em campo NOT UNIQUE (~1%) | B+ pela coluna da faixa | B+ secundário serve, se a primária for por outra coluna | qualquer política (a faixa lê só 4 blocos do índice) | faixa em `cr`, 1% |
| Faixas largas em campo NOT UNIQUE (~50%) | B+ pela coluna da faixa | evitar o secundário não agrupado; se usar, ordenar os ponteiros por bloco | indiferente | faixa em `cr`, 50% |
| Join PK–FK grande (maior $\bowtie$ maior), sem organização prévia | heap | nenhum índice ajuda; não criar secundário no detalhe para o join | hash join (GRACE) com o máximo de WORK; política indiferente | config. a, fator WORK |
| Join PK–FK grande, com liberdade de organizar | os dois em B+ pela chave (sort-merge sem ordenação, o menor custo medido) ou os dois em hash pela chave do join, com o mesmo N e a mesma seed (bucket-join) | — | política indiferente; WORK pequeno basta | `c_btree`, `c_hash_eq` |
| Join menor $\bowtie$ maior | qualquer | dispensáveis | nested-loop em blocos ou hash join em memória, com a pequena como externa/construtora | menor $\bowtie$ maior, tabela interna e externa |
| Memória escassa (WORK pequeno) | organizar a tabela grande pela chave do join | — | evitar o sort-merge que ordena os dois lados; preferir hash join ou nested-loop em blocos com **MRU** | fator WORK, política |
| Carga com muitas alterações | heap (reaproveita o espaço) ou hash com folga nos buckets | — | — | ocupação e manutenção |

## Limitações

- Só o NATURAL JOIN mestre-detalhe e as seleções obrigatórias. Os itens opcionais do
  enunciado não foram feitos (escopo, AGENTS §0).
- A B+ é só leitura depois da carga em massa (D-P3-01). A manutenção não tem o "depois" das
  B+.
- Nas configurações b–e, o nested-loop medido é o indexado (D-P4-01), não o em blocos.
- A validação compara contagem e checksum das chaves lógicas (D-P6-05). Uma coluna errada fora
  da chave não seria detectada.
- Tempos de execução são do Python sobre disco simulado e só servem para comparar
  configurações entre si. O resultado do trabalho é a contagem de blocos.
