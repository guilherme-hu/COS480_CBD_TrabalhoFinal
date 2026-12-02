# Base de dados

## Esquema

Usamos o esquema de universidade sugerido no §6.4 do enunciado, com as seis
tabelas da Figura \ref{fig:esquema}. As consultas medidas usam quatro delas:
curso, disciplina, aluno e inscricao. Turma e detalhes existem na base lógica e
na referência SQLite (que confere as chaves estrangeiras ao carregar), mas nenhuma
junção do escopo obrigatório passa por elas.

```{=latex}
\begin{figure}[htbp]\centering
\diagEsquema
\caption{Esquema físico: campos, tipos e volumes. As três junções medidas seguem as
chaves estrangeiras curso $\leftarrow$ disciplina, curso $\leftarrow$ aluno e
aluno $\leftarrow$ inscricao.}\label{fig:esquema}
\end{figure}
```

O esquema tem de propósito todos os tipos de campo que o §3.1 pede para tratar:
fixos (INT, FLOAT, DATE, CHAR), variáveis (VARCHAR), opcionais (ementa com 1/7 de
nulos, orientador com 30%), multivalorados (telefones, e-mails, pré-requisitos e
detalhes, como LIST), estruturado (endereço) e derivável (CR). O formato de cada
um está na seção \ref{sec:registro}.

## Distribuições

Duas colunas têm distribuições escolhidas para exercitar o gerente de
armazenamento (Figura \ref{fig:distribuicoes}). Em `aluno.curso`, uma Zipf de
expoente 0,7 faz o curso 1 ter 6.192 alunos e o menor, 416. Esse desequilíbrio
pesa onde a chave da junção é o curso: buckets e partições de hash desiguais,
cadeias de overflow longas. Em `aluno.cr`, uma Normal de média 6,5 e desvio 1,8,
truncada em [0, 10] e arredondada a duas casas, dá 922 valores distintos e uma
cauda fina: a faixa de 1% começa em 9,76, e não em 9,9 como daria uma
distribuição uniforme. Cada aluno tem cerca de dez inscrições.

![Distribuições geradas para a base em escala 1: alunos por curso e histograma do
CR, com os limiares das duas faixas medidas.](figuras/base_distribuicoes.pdf){#fig:distribuicoes width=100%}

A base é reproduzível: os mesmos argumentos geram os mesmos registros, e
`results/base_stats.csv` guarda o SHA-256 de cada tabela. A ordem física é
embaralhada por uma permutação de Feistel, para que nenhum heap nasça ordenado
pela chave (D-P6-03, D-P6-04).

## Volumes e blocagem

Com blocos de 4 KiB e $M = 64$ páginas de WORK, curso (2 blocos) e disciplina
(21) cabem na reserva de $M - 2 = 62$ páginas dos operadores, e aluno (1.664) e
inscricao (3.449) passam de dez vezes a área DATA. Isso dá, sem recortar tabelas,
as três combinações do §5.1: menor $\bowtie$ menor (curso $\bowtie$ disciplina),
menor $\bowtie$ maior (curso $\bowtie$ aluno) e maior $\bowtie$ maior (aluno
$\bowtie$ inscricao). As tabelas a seguir saem de `results/base_stats.csv`; o
número de blocos é o da carga física em heap, sem contar o descritor e o bloco de
metadados (por isso o heap de aluno ocupa 1.666 blocos no disco e uma varredura lê
1.664).
