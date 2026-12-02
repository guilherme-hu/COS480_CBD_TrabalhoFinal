# Base de dados

## Esquema

A base universitária reúne `curso`, `disciplina`, `turma`, `aluno`, `inscricao`
e `detalhes`. O SQLite verifica chaves primárias e estrangeiras ao carregar
a referência. Professores e orientadores aparecem como identificadores nos
registros. Turma e detalhes fazem parte da base lógica, enquanto as consultas
medidas usam as outras quatro tabelas.

## Geração

A geração usa uma semente por tabela. Uma permutação Feistel embaralha as chaves
para evitar que o heap seja carregado em ordem de chave e dê uma vantagem
acidental ao índice secundário. Os mesmos argumentos reproduzem a base. O
arquivo `results/base_stats.csv` registra o SHA-256 de cada tabela.

A alocação de alunos por curso segue uma Zipf moderada. Essa concentração afeta
as junções por curso quando aluno é o lado construtor do hash. O CR segue
uma normal de média 6,5 e desvio 1,8, truncada entre 0 e 10 e arredondada a
duas casas. Cerca de 30% dos orientadores são nulos. Cada aluno tem, em média,
dez inscrições.

## Volumes e blocagem

A bancada usa blocos de 4 KiB e 64 páginas de trabalho na configuração-base.
Curso e disciplina cabem, cada um, na reserva de $M-2$ páginas dos operadores.
Aluno e inscrição ultrapassam, cada um, dez vezes a área DATA. Essa diferença
permite escolher os pares menor–menor, menor–maior e maior–maior sem criar
subconjuntos. As tabelas seguintes mostram as cardinalidades e o fator de
blocagem (D-P1-01, D-P1-06, D-P6-02).
