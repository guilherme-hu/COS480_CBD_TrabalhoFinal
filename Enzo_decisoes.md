# Enzo Sampaio · decisões da P5 e estudo para a apresentação

Parte P5 do COS480: **hash join** (GRACE, execução direta, aproveitamento de
HASH primário), **sort-merge join** e as **funções de custo** dos dois.
Atualizado em 29/11/2026. O histórico formal de cada decisão está em
[docs/decisoes/P5.md](docs/decisoes/P5.md); este arquivo é a versão de estudo.

**Como ler cada decisão.** Todas seguem a mesma ordem: o **problema**, o que o
**livro** diz, as **opções**, a **escolha**, **por quê** (com números da nossa
base), o **preço** que pagamos e a **pergunta provável** do professor com a
resposta curta. Se você souber de cor o "por quê" e o "preço", consegue defender
qualquer uma.

---

## 0. Números de referência (decore esta tabela)

Fonte: `results/base_stats.csv` (estimador do P6 com codec e slotted page
reais, PR #104). Todas as contas abaixo usam **B = 4096 bytes** e **M = 64
páginas WORK**, salvo quando dito.

| Tabela | Registros | Blocos (B=4096) | Blocos (B=2048) |
| :--- | ---: | ---: | ---: |
| curso | 50 | 2 | 4 |
| disciplina | 1.000 | 21 | 43 |
| aluno | 50.000 | 1.664 | 3.378 |
| inscricao | 500.000 | 3.449 | 6.945 |

| Conta | Resultado | De onde vem |
| :--- | ---: | :--- |
| curso⋈aluno, execução direta (curso cabe em M−2=62) | 2+1.664 = **1.666** | SKS §15.5.5.4, p. 717: b_r+b_s |
| curso⋈aluno se fosse GRACE | ≈ 3×1.666 = **4.998** | SKS p. 716: 3(b_r+b_s) |
| partições para aluno | ⌈1,2×1.664/62⌉ = **33**, média 50,4 blocos (limite 62) | D-P5-02 |
| aluno⋈inscricao, GRACE, uma rodada | 3×5.113 + 4×33 = **15.471** | SKS p. 716: 3(b_r+b_s)+4n_h |
| aluno⋈inscricao reaproveitando HASH de aluno | 1.664 + 3×3.449 + 2×33 = **12.077** | D-P5-08 |
| idem, reaproveitando HASH de inscricao | 3.449 + 3×1.664 + 2×33 = **8.507** | D-P5-07/08 |
| aluno⋈inscricao, sort-merge, dois heaps (atual) | 8.320 + 17.245 = **25.565** | D-P5-11/15 |
| idem, materializando o lado menor | 8.320 + 10.347 = **18.667** | D-P5-15 |

> Atenção: versões antigas deste arquivo usavam aluno = 1.962 e
> inscricao = 4.588 blocos. Esses números vieram do estimador anterior ao
> PR #104 e estão **errados** (R-P5-12). Não cite 38 partições, 19.802 nem
> 15.802.

Medições reais (pilha real, cache frio, B=2048, um registro de 1.200 B por página):

| Ensaio | Estimado | Medido | Por que difere |
| :--- | ---: | ---: | :--- |
| GRACE, 180+360 blocos, M=20 | 1.668 | 1.620 | O termo 4n_h=48 prevê páginas parcialmente cheias que não existiram |
| Sort-merge, mesmos dados, M=20 | 2.700 | 2.700 | Dois sorts com 10 páginas e as passadas previstas |
| Bucket-join, 11+11 buckets, M=4 | 22 leituras, 0 escritas | 22, 0 | Um bloco por bucket, nenhum temporário |
| Sort-merge, B+ primária nos dois lados (67+160 folhas) | 227 | 227 | Só as folhas são lidas (D-P5-17) |
| Sort-merge, B+ secundária, heap de 160 páginas (área de 127) | 708 | 801 | Modelo LRU; o outro lado também disputa a área DATA |
| Matriz da bancada, base pequena, configurações a–e | 80 experimentos | 80 iguais | Todos válidos contra o SQLite |

---

## 1. Fontes, com páginas conferidas no PDF

- **SKS**: Silberschatz, Korth e Sudarshan, *Database System Concepts*, 7ª ed.
  (página impressa = página do PDF − 29).
  - §13.5 *Database Buffer*, pp. 604–610: pin/unpin, LRU, MRU, toss-immediate.
  - §15.4 *Sorting*, pp. 701–704: sort externo e custo `b_r(2⌈log_{M−1}(b_r/M)⌉+1)` (caso b_b=1; a forma geral usa ⌊M/b_b⌋−1, p. 703).
  - §15.5.2 BNL, pp. 705–707; §15.5.4 *Merge Join*, pp. 708–711;
    §15.5.5 *Hash Join*, pp. 712–718 (15.5.5.2 recursão p. 714; 15.5.5.3
    overflow e **folga de 20%** p. 715; 15.5.5.4 custo pp. 715–717, fórmula na p. 716; 15.5.5.5
    híbrido p. 717).
  - Caps. 17 (p. 799), 18 (p. 835) e 19 (p. 907) para o Trabalho 3.
- **E&N**: Elmasri e Navathe, *Fundamentals of Database Systems*, 7ª ed.
  (página impressa = página do PDF − 31).
  - §18.2 sort externo, p. 660; §18.4 *JOIN*, p. 668 (J3 sort-merge e J4
    partition-hash na p. 669; Fig. 18.3 na p. 670); §18.7 pipeline, p. 681;
    §19.5 custos de JOIN, p. 717.
  - Caps. 20 (p. 745), 21 (p. 781) e 22 (p. 813) para o Trabalho 3.
- **Trabalho 3**: no mínimo três perguntas por aluno depois da apresentação,
  sobre transações, concorrência e recuperação (Temas I a VI, seção 4 abaixo).

---

## 2. O que a P5 construiu, em uma página

```
hash_join(eng, r, s, build="auto")
  └─ _plan(): escolhe o construtor (menos blocos) e a variante, em ordem:
       empty           → algum lado com 0 registros: nada a ler      (D-P5-05)
       in-memory       → construtor cabe em M−2 páginas: b_r+b_s     (D-P5-01)
       bucket-join     → dois HASH primários iguais (N e seed)       (D-P5-08)
       prepartitioned  → só um lado é HASH primário na chave         (D-P5-08)
       grace           → todo o resto, inclusive HASH incompatíveis  (D-P5-02/07)
sort_merge_join(eng, r, s)
  └─ ordena só o que não vem ordenado (B+), divide WORK entre os sorts e
     funde em fluxo, com o mestre UNIQUE parado no grupo  (D-P5-11/12/15)
hash_join_cost / sort_merge_join_cost
  └─ usam o MESMO _plan do operador, sem ler registros   (D-P5-04/13)
```

Regras que valem para tudo: só a área WORK (M páginas) guarda registros; todo
`pin` tem `unpin`; temporários são apagados em sucesso, abandono e erro; o hash
é o `hash_value` do P2, nunca o `hash()` do Python.

---

## 3. As decisões

### D-P5-01 · Execução direta quando o construtor cabe na memória

- **Problema.** Particionar custa gravar e reler as duas relações. Quando o
  lado menor cabe na memória, isso é desperdício.
- **Livro.** SKS §15.5.5.4, p. 717: se o construtor inteiro cabe, n_h = 0 e o
  custo cai para b_r+b_s. E&N §18.4.1 J4, p. 669, descreve exatamente essa forma
  simples (o menor arquivo fica todo em memória). O SKS ainda cita o **hash
  híbrido** (§15.5.5.5, p. 717), que mantém uma partição em memória.
- **Opções.** (a) direto se couber, GRACE senão; (b) sempre GRACE; (c) hash
  híbrido.
- **Escolha.** (a). O construtor é o lado com **menos blocos**, porque o
  orçamento é em páginas, não em registros. `build="r"`/`"s"` força o lado para
  experimentos.
- **Por quê.** curso⋈aluno: 1.666 transferências contra cerca de 4.998 com
  GRACE, três vezes menos. O híbrido economizaria parte da escrita em
  aluno⋈inscricao, mas exige controlar duas memórias ao mesmo tempo (partição
  residente + buffers de saída); não é exigido pelo enunciado.
- **Preço.** Dois caminhos de execução. Se a estatística errar e o construtor
  não couber, o operador precisa perceber **antes** de emitir resultado. Por
  isso a construção termina antes do primeiro `yield`: dá para desistir sem
  duplicar pares.
- **Pergunta provável.** *"Por que escolher o construtor por blocos e não por
  registros?"* Porque o limite é M−2 **páginas**. Uma tabela com poucos
  registros grandes pode ocupar mais páginas que outra com muitos registros
  pequenos.

### D-P5-02 · Quantas partições, recursão e skew

- **Problema.** Quantas partições criar, e o que fazer quando uma delas ainda
  não cabe na memória.
- **Livro.** SKS §15.5.5.2, p. 714: se uma partição não cabe, reparticiona com
  **outra função de hash** (recursão). §15.5.5.3, p. 715: aumentar o número de
  partições em uma folga (*fudge factor*) de **cerca de 20%**; se muitas tuplas
  têm a **mesma chave**, repartir não resolve e usa-se **block nested-loop**
  naquela partição. E&N §18.4.4 apresenta o caso geral.
- **Opções.** (a) `n = min(M−1, max(2, ⌈1,2·b_build/(M−2)⌉))`, três níveis e
  laço em blocos depois; (b) sempre M−1 partições; (c) sem folga; (d) repartir
  sem limite.
- **Escolha.** (a). Cada nível usa `hash_value` com seed `100 + nível`.
- **Por quê.** Com aluno = 1.664 e M=64: 33 partições de 50,4 blocos em média,
  com folga até o limite de 62. O teto M−1 deixa **uma página** para ler a
  entrada temporária (as outras viram buffers de saída). O mínimo 2 garante que
  dividir faz progresso. Mudar a seed por nível espalha chaves diferentes que
  colidiram; o limite de três níveis garante **término**, porque registros com a
  **mesma chave** nunca se separam, por nenhuma seed (D-P5-09 trata o laço).
- **Preço.** O laço relê o lado de sondagem várias vezes. O limite de três pode
  parar antes de uma quarta divisão que ainda ajudaria.
- **Pergunta provável.** *"O que acontece se 50% das inscrições forem do mesmo
  aluno?"* As três repartições não separam essa chave; o par cai no laço em
  blocos, que usa M−2 páginas por lote e relê a partição da outra relação a
  cada lote. Resposta correta, custo maior, memória respeitada.

### D-P5-03 · Primeira validação por bfr, depois revista

- **Problema.** No começo (N1), heap, codec e sort reais ainda não existiam.
  Como testar se o construtor cabe?
- **Livro.** O bfr (registros por bloco) é a estimativa clássica de ocupação.
- **Escolha.** Testes isolados com limite lógico `⌊(M−2)·bfr⌋` registros,
  usando dublês, **sem** usar esses números como medição.
- **Por quê.** Permitiu testar recursão, término e liberação de recursos sem
  esperar os colegas e sem escrever a parte deles.
- **Preço.** A média esconde registros grandes numa partição específica. Por
  isso foi revista duas vezes: D-P5-06 (piso) e D-P5-10 (bytes reais).
- **Pergunta provável.** *"Teste com dublê prova I/O?"* Não. Dublê prova lógica;
  toda contagem usa a pilha real com `eng.cold()`.

### D-P5-04 · Custo do GRACE por rodadas

- **Problema.** A função de custo não pode executar o join para descobrir a
  distribuição. Precisa prever pelo plano.
- **Livro.** SKS §15.5.5.4, p. 716: uma rodada custa `3(b_r+b_s) + 4n_h`
  (ler e gravar as duas relações, reler as partições; `4n_h` cobre a página
  parcial de cada partição, gravada e lida, nos dois lados). Com recursão:
  `2(b_r+b_s)⌈log_{⌊M/b_b⌋−1}(b_s/M)⌉ + b_r+b_s`. E&N §18.4.4 dá a base
  `3(b_r+b_s)`.
- **Escolha.** Mesmo `_plan` do operador, distribuição uniforme, L rodadas:
  `(2L+1)(b_r+b_s) + 4P` (P = soma das partições), mais um termo separado para
  as releituras do laço depois do terceiro nível. Seeks com uma página por
  saída. A saída do join **não** é materializada.
- **Por quê.** aluno⋈inscricao: 15.339 + 132 = **15.471**. Usar o mesmo plano
  impede escolher um caminho no operador e estimar outro no custo.
- **Preço.** Não prevê skew, cache, nem que páginas sujas de temporário
  descartado nunca cheguem ao disco. Medido 1.620 contra 1.668 estimado
  (−2,9%): o termo `4n_h` previu páginas parciais que não existiram, porque
  cada registro ocupava uma página inteira.
- **Pergunta provável.** *"Por que o medido ficou abaixo do estimado?"* Porque
  o `4n_h` é margem para páginas parcialmente cheias, e no teste elas estavam
  cheias. Não ajustamos a fórmula ao teste.

### D-P5-05 · Relação vazia é reconhecida pela cardinalidade

- **Problema.** Uma tabela pode ter zero registros e ainda manter páginas
  alocadas (depois de remoções). O operador e o custo davam respostas
  diferentes: execução sem scan, custo de 15 ou 123 transferências.
- **Livro.** Join com relação vazia não produz tuplas; se a estatística diz
  que está vazia, não há o que ler.
- **Escolha.** `n_records = 0` em qualquer lado → plano `empty`, custo 0,
  sem cursor e sem temporário.
- **Preço.** Depende de estatística atualizada; por isso o plano lê a
  contagem **corrente** do arquivo, não a do último `analyze` (D-P5-10).
- **Pergunta provável.** *"E se a estatística estiver errada?"* O plano usa a
  contagem mantida pelo próprio arquivo a cada inserção, não a do catálogo.

### D-P5-06 · Piso de um registro por página

- **Problema.** Em arquivo esparso, bfr = 0,5 (um registro a cada duas
  páginas). Com M=3, `⌊1·0,5⌋ = 0`: o join recusava um registro que cabe.
- **Livro.** Blocagem não estendida (*unspanned*): todo registro aceito cabe
  em uma página. Ocupação média não é capacidade.
- **Escolha.** `⌊(M−2)·max(1, bfr)⌋`, com bfr positivo e finito, somado ao
  teto em bytes de D-P5-10.
- **Pergunta provável.** *"Por que não arredondar para cima?"* `⌈ ⌉` poderia
  aceitar mais registros do que as páginas reservadas comportam; um teste de
  fronteira distingue piso de teto.

### D-P5-07 · Dois HASH primários incompatíveis usam GRACE comum

- **Problema.** aluno e inscricao podem estar em HASH com N (buckets) ou seed
  diferentes. Comparar o bucket 3 de um com o bucket 3 do outro perde pares.
- **Livro.** SKS §15.5.5.1, pp. 712–713: o join só compara r_i com s_i
  **porque** a mesma função h foi aplicada aos dois lados.
- **Opções.** (a) GRACE comum, como pede o aceite da issue #65; (b) escolher um
  dos HASH e realinhar só o outro pela função dele.
- **Escolha.** (a).
- **Por quê.** Segue o critério de aceite combinado com o grupo. (b) seria
  **correto** e mais barato: 15.471 com GRACE contra 12.077 usando o HASH de
  aluno como referência, ou 8.507 usando o de inscricao (grava-se o lado
  menor). A economia preterida está documentada, não escondida.
- **Pergunta provável.** *"Aproveitar um hash incompatível seria errado?"* Não.
  Seria correto se o outro lado fosse redistribuído pela função do primeiro.
  Ficamos com o aceite da issue.

### D-P5-08 · Reaproveitar a divisão física quando ela é compatível

- **Problema.** Se aluno já está em HASH na chave do join, as partições dele já
  existem no disco. Regravar é desperdício.
- **Livro.** Mesma ideia do SKS §15.5.5.1: partições correspondentes pela mesma
  função. O contrato `HashFile.bucket_of` do P2 dá a função física real.
- **Escolha.**
  - **bucket-join**: dois HASH com mesmo N e seed → pareia bucket a bucket,
    incluindo cadeias de overflow. Custo `b_r + b_s`, **zero gravações**.
  - **prepartitioned**: só um lado HASH → o outro lado é gravado em
    `n_h = min(N, M−1, partições)` grupos com `bucket_of(k) % n_h`, e o bucket
    `i` do lado HASH vai para o grupo `i % n_h`. Custo
    `b_hash + 3·b_outro + 2·n_h` = **12.077** no exemplo.
- **Por quê.** Usar `bucket_of` (e não um hash novo) garante que a chave caia no
  mesmo grupo dos dois lados, mesmo quando o P2 usa uma função especial para
  INT. Exemplo: N=10, n_h=3; o bucket 0 vai para o grupo 0, mesmo que o hash
  bruto da chave seja 10 e `10 % 3 = 1`.
- **Preço.** Herdamos a distribuição do hash persistente, que pode ser ruim.
  Índice HASH **secundário** não serve: ele não agrupa os registros fisicamente.
- **Pergunta provável.** *"Por que n_h ≤ N?"* Com mais grupos que buckets,
  sobrariam grupos sem bucket correspondente no lado HASH.

### D-P5-09 · Bucket alinhado grande: laço em blocos, sem regravar

- **Problema.** No bucket-join, um bucket (com overflow) pode não caber em M−2
  páginas, e o contrato não informa o tamanho do bucket antes da leitura.
- **Livro.** SKS §15.5.5.3, p. 715: quando muitas tuplas têm a mesma chave,
  usar block nested-loop naquela partição. BNL em SKS §15.5.2, pp. 705–707.
- **Escolha.** Tentar construir; se exceder, reabrir o par e fazer laço em
  blocos com lotes de M−2 páginas.
- **Por quê.** Repartir criaria gravações justamente na variante cujo ganho é
  não gravar, e não adianta com skew total (mesma chave).
- **Preço.** Releitura da sondagem: `b_b + ⌈b_b/(M−2)⌉·b_p`. Com b_b=100,
  b_p=200, M=64: 100 + 2·200 = 500 leituras, mais a tentativa abortada.

### D-P5-10 · Orçamento em bytes, estatísticas correntes e tipo da chave

- **Problema.** O bfr médio não garante que uma partição com registros grandes
  caiba (D-P5-03).
- **Escolha.** Reservar M−2 frames e cobrar cada registro como
  `len(codec.encode(registro)) + slot`, empacotando página a página como a
  slotted page faria (um registro que não cabe na página atual começa outra).
  O teto por registros continua valendo. O plano lê contagens **correntes** do
  arquivo. As duas colunas precisam ter o **mesmo tipo**.
- **Por quê.** Respeita o espaço útil real da página. O tipo igual é exigido
  porque o hash do P2 distingue `1` de `1.0`, que o Python considera iguais:
  no caminho particionado, os dois iriam para partições diferentes.
- **Preço.** CPU para codificar cada registro retido. O orçamento modela as
  páginas do SGBD, não a memória dos objetos Python.
- **Prova.** Teste com registros de 1.100 bytes estoura por bytes antes do
  limite de 10 registros.

### D-P5-11 · Sort-merge: reaproveitar ordem B+ e dividir WORK entre os sorts

- **Problema.** Quando ordenar, e como dividir a memória quando os dois lados
  precisam de ordenação.
- **Livro.** SKS §15.5.4, pp. 708–711: se as entradas não estão ordenadas,
  ordenar primeiro; uma B+ primária já entrega em ordem. E&N §18.4.1 J3, p. 669,
  alerta que ordem por índice **secundário** pode custar um acesso a bloco por
  registro. SKS §15.4.2, p. 702: a última passada do sort pode alimentar o
  operador seguinte sem gravar (pipeline, E&N §18.7, p. 681).
- **Escolha.** Usar `can_order/read_ordered` do P4: B+ primária ou secundária
  na chave dispensa sort. Se K lados precisam ordenar, cada sort recebe
  `⌊M/K⌋` páginas, e as duas fusões finais alimentam o merge direto.
  Se cada sort não tiver 3 páginas (exigência do P4), `NotApplicable` e a
  bancada marca N/A.
- **Preço.** Dois heaps exigem M ≥ 6. Dividir a memória pode custar uma passada
  de fusão a mais em cada lado. A justificativa antiga dizia que materializar
  **sempre** custaria mais; isso é falso (R-P5-14), e a comparação está em
  D-P5-15.
- **Pergunta provável.** *"Por que não usar sempre o índice secundário para ter
  ordem?"* Cada registro vindo do secundário pode exigir buscar um bloco
  diferente da tabela; com 500 mil inscrições, isso pode ser muito pior que
  varrer e ordenar.

### D-P5-12 · Merge PK→FK sem guardar grupos

- **Problema.** O merge geral do SKS guarda em memória o grupo de tuplas com a
  mesma chave (S_s na Fig. 15.7, p. 709), que pode não caber.
- **Livro.** SKS §15.5.4.1: exige que cada grupo caiba; E&N Fig. 18.3(a),
  p. 670, trata a repetição quando os atributos não são chave.
- **Escolha.** Exigir que pelo menos um lado seja UNIQUE (o mestre). Com
  chaves iguais, emitir o par e avançar **só o detalhe**; o mestre fica parado
  enquanto o grupo dura. `None` não casa com nada (igualdade SQL). A saída é
  sempre `r + s`.
- **Por quê.** O enunciado só pede joins mestre-detalhe (PK→FK), e isso usa
  memória constante: um registro corrente de cada lado.
- **Preço.** Não cobre muitos-para-muitos no sort-merge (é opcional e fora do
  escopo).
- **Exemplo.** Aluno 7 com três inscrições: o registro do aluno 7 participa dos
  três pares, em sequência.

### D-P5-13 · Custo do sort-merge por entrada

- **Escolha.** Somar o custo de cada entrada no caminho escolhido:
  `external_sort_cost` do P4 com as páginas daquele sort; B+ primária e
  secundária conforme D-P5-17 (a versão original cobrava uma descida `h−1`
  que a B+ real não faz). A fusão
  final do sort já entrega ao merge: sem cobrar escrita e releitura da saída.
- **Livro.** SKS §15.5.4.2, p. 710: o merge lê cada bloco uma vez (b_r+b_s);
  ordenar acrescenta o custo do sort. E&N §19.5, p. 717.
- **Preço.** Supõe consumo completo; parar quando um lado acaba pode economizar
  blocos do outro. Cache pode reduzir o real.
- **Prova.** 2.700 estimados e 2.700 medidos no cenário controlado.

### D-P5-14 · Como validamos

- **Escolha.** Três verificações separadas: (1) **resposta** por multiconjunto
  contra SQLite ou laço duplo (duplicatas importam); (2) **memória** pelo
  orçamento WORK e `bp.pinned() == 0`; (3) **I/O** com cache frio
  (`eng.cold()`) contra o estimador. Estresse com seed 480, relações ≥ 50·M,
  M=3 no hash e M=6 em sort de dois heaps.
- **Por quê.** Resposta certa não prova memória certa nem I/O certo.
- **Resultado do estresse.** Skew total (400 registros com a mesma chave): a
  versão ingênua lê 700 e não grava, mas reteve 400 registros com limite de 1.
  A versão paginada lê 14.515 e grava 1.714. Esse é o **preço de respeitar a
  memória**, não um defeito.

### D-P5-15 · Sort-merge: dividir a memória ou gravar um lado ordenado (nova, 28/11)

- **Problema.** Com os dois lados sem ordem, há duas formas de usar M=64.
- **Livro.** SKS §15.5.4.2, p. 711: o exemplo ordena **uma relação por vez,
  com toda a memória**, grava a saída e depois funde (2.500 transferências no
  exemplo com M=25).
- **Opções e números** (aluno⋈inscricao, B=4096, M=64; contas com o
  `external_sort_cost` do P4):

  | Opção | Como | Custo |
  | :--- | :--- | ---: |
  | A. Dividir (atual) | 32 páginas por sort; aluno gera 54 runs e inscricao 112, os dois > 32, então duas fusões cada | 8.320 + 17.245 = **25.565** |
  | B. Livro | Cada sort com 64 páginas (uma fusão), grava as duas saídas e relê | **25.565** (empata com A) |
  | C. Materializar o menor | aluno com 63 páginas, grava e relê; inscricao com 63 páginas em fluxo (56 runs, uma fusão) | 8.320 + 10.347 = **18.667** |
  | D. Materializar o maior | troca os lados de C | **22.237** |

  No cenário do teste (180+360 blocos, M=20): A = C = 2.700 e D = 3.060. Com
  WORK = 16, C economiza 16%; com WORK = 256, **A é a melhor** (C custaria 22%
  a mais); com B = 8192 e M = 32, empatam. Não existe opção sempre melhor:
  gravar um lado só compensa quando dividir M acrescenta uma passada de fusão.
- **Escolha.** Manter **A**.
- **Por quê.** A matriz de medições do P6 e os números do relatório foram
  produzidos com A. Trocar agora invalidaria os CSVs perto da apresentação,
  mudaria a divisão de memória (uma página de saída para o temporário) e criaria
  um caminho novo sem a mesma bateria de testes e revisão. A resposta para
  "por que não o do livro?" é que, neste caso, A **empata** com o livro; a
  alternativa realmente melhor é C.
- **Preço.** Sort-merge com dois heaps fica cerca de 27% acima do possível em
  B=4096 e M=64 (16% com WORK=16; nenhum com WORK=256), o que favorece o hash
  join na comparação.
- **Pergunta provável.** *"Vocês escolheram o pior?"* Escolhemos o que empata
  com o livro, sabendo que existe um melhor (C) e quanto ele economizaria. Um
  otimizador real compararia A, C e D pelo custo e escolheria o menor; é a
  melhoria que faríamos com mais tempo.

### D-P5-16 · Política de substituição do buffer nos joins (nova, 28/11)

- **Problema.** O enunciado deixa o grupo escolher a política por operação. A
  bancada usa LRU provisório até a issue #16 (P6). Os joins precisam de MRU ou
  de toss-immediate?
- **Livro.** SKS §13.5.2, pp. 607–609, usa justamente um join: no laço
  aninhado, o bloco interno usado mais recentemente é o último que será
  relido, então **MRU** é ótimo e LRU é o pior; páginas de uma varredura que não
  volta podem sair já (**toss-immediate**).
- **Experimento** (pilha real, cache frio, B=2048), transferências totais:

  | Cenário | LRU | LRU+toss | MRU | MRU+toss |
  | :--- | ---: | ---: | ---: | ---: |
  | GRACE, 180+360 blocos, M=20 | 1.620 | 1.618 | 1.618 | 1.619 |
  | Sort-merge, mesmos dados | 2.700 | 2.680 | 2.656 | 2.675 |
  | Skew com laço em blocos, M=6 | 485 | 484 | 484 | 482 |

- **Escolha.** Operadores **neutros**: só fazem pin/unpin, e a política vem da
  configuração. Sugestão à #16: MRU para o sort-merge (−1,6%), qualquer uma
  para o hash join.
- **Por quê.** O hash join e o sort-merge leem cada bloco **uma vez por
  passada**. Sem releitura, não há o que a política escolher. O caso do livro
  (laço interno relido) é o BNL do P4, onde o P1 já previu MRU (D-P1-08).
- **Preço.** O laço em blocos do overflow (D-P5-09) relê a sondagem. Com
  partições de sondagem maiores que a área, MRU evitaria *sequential flooding*.
  No teste a sondagem tinha um bloco, por isso não apareceu.
- **Pergunta provável.** *"Qual política vocês usaram nos joins e por quê?"*
  Medimos as duas; a diferença ficou abaixo de 2%, porque, fora do laço de
  overflow, nossos algoritmos leem cada bloco uma vez por passada. A política
  importa quando um bloco volta muitas vezes, como no nested-loop.

### D-P5-17 · Quanto custa ler uma B+ inteira (nova, 29/11)

- **Problema.** O estimador do sort-merge foi escrito antes de a B+ existir.
  Ele cobrava uma descida da raiz (`h−1 + folhas`) e, no índice secundário,
  `ponteiros × altura`. Quando a B+ do P3 entrou no `main`, ele deixou um teste
  mostrando 60 blocos medidos contra 62 estimados.
- **Livro.** Uma varredura ordenada da B+ percorre as folhas encadeadas; a
  descida só serve para achar o começo de uma faixa (SKS §14.3). Ler por índice
  secundário pode custar um acesso por registro no pior caso (SKS §15.4,
  p. 701; E&N J3, p. 669). O livro não modela o buffer; o LRU está no SKS
  §13.5.2.
- **O que a B+ real faz.** Sem limite inferior, começa pela primeira folha,
  cujo endereço está no metadado: os nós internos nunca são lidos. O RID é
  físico (bloco e slot), então `fetch` vai direto à folha, sem descida.
- **Opções** (experimento B=2048: mestre B+ com 67 folhas, detalhe em heap
  com B+ secundária, área DATA de 128 quadros):

  | Opção | Heap com 80 / 120 / 134 / 160 páginas | Medido |
  | :--- | :--- | :--- |
  | A. Original: descida + altura por ponteiro | 1.280 / 1.884 / 2.085 / 2.487 | 158 / 261 / 420 / 801 |
  | B. Só folhas + um acesso por ponteiro (teto) | 1.278 / 1.882 / 2.083 / 2.485 | |
  | C. Dois regimes: `min(N, P)` se cabe, senão teto | 158 / 202 / 2.083 / 2.485 | |
  | **D. Modelo LRU contínuo** | **158 / 202 / 315 / 708** | |

- **Escolha.** (D):
  - **B+ primária:** custa o número de folhas, exato.
  - **B+ secundária:** folhas + auxiliares + faltas de N acessos a P páginas
    com F quadros: `min(N,P) + (N − min(N,P))·(1 − F/P)` se P > F; senão
    `min(N,P)`. N = ponteiros não nulos (`references`); P = páginas que o
    fetch alcança (num arquivo B+, só as folhas); F = quadros DATA − 1.
- **Por quê.** É o modelo de referências independentes: as P primeiras leituras
  são obrigatórias, e depois a chance de a página ainda estar na memória é F/P.
  Ele coincide com os dois casos que se explicam sem conta (arquivo que cabe:
  cada página uma vez; arquivo muito maior: quase um acesso por ponteiro) e não
  tem o salto da opção C. Na escala real, inscricao tem 3.449 páginas para 127
  quadros: cerca de 481.700 faltas para 500.000 ponteiros.
- **Preço (LIMITAÇÃO).** O outro lado também lê páginas DATA, e elas expulsam
  páginas do heap. O modelo não vê isso e, perto da fronteira, fica **abaixo**
  do medido: 202 contra 261 com 120 páginas; um revisor achou 243 contra 1.141
  com dois heaps disputando a área (configuração e). Na base pequena e na escala
  quase real o efeito é zero ou de poucos blocos (+8 em 1.671).
- **Resultado.** Na matriz da bancada (base pequena, carga física, a–e), os 80
  experimentos da P5 têm estimado igual ao medido, e todas as execuções conferem
  com o SQLite.
- **Achado para o P4.** O `fetch_cost` do P4 cobra a altura por ponteiro numa
  B+, mas o fetch real lê uma folha. A P5 deixou de usá-lo; avise o colega.
- **Pergunta provável.** *"Por que o custo da B+ não inclui a altura?"* Porque,
  sem limite inferior, a leitura começa pela primeira folha, cujo endereço já
  está no metadado, e o fetch usa o endereço físico do registro. *"E o
  secundário?"* Um acesso por ponteiro, mas só vira leitura quando a página não
  está na memória: se o arquivo cabe, uma vez por página; se é muito maior,
  quase sempre.

### Decisões de implementação que valem para os dois operadores

- **Contrato.** Os operadores devolvem `r_rec + s_rec` e um dicionário `info`
  com a variante usada, sem mudar assinaturas, catálogo ou formato de página.
- **Limpeza.** Temporários e cursores são fechados em sucesso, abandono (parar
  de consumir o iterador) e exceção. Páginas sujas de um temporário apagado
  podem nunca ir ao disco; por isso medir o tamanho dos temporários superestima
  as gravações.
- **Custo e medição separados.** A função de custo nunca executa o join; o
  contador observa transferências reais por área (DATA, WORK, INDEX).

### Defeitos da IA que encontramos (nota de autoria)

| Achado | O que estava errado | Como achamos |
| :--- | :--- | :--- |
| R-P5-01 | Referência do `for` retinha um registro do lote anterior: [2,3,3] objetos com limite 2 | Teste N1 de memória |
| R-P5-03/05 | Vazio com bloco alocado: custo previa 15 ou 123 e o operador não lia nada | Revisor independente |
| R-P5-04/07 | bfr fracionário dava capacidade zero; teste não distinguia piso de teto | Revisão e M=3 |
| R-P5-09 | Contabilização dentro de `assert`, que `python -O` remove | Autorrevisão |
| R-P5-10 | Fixture procurava `__tmp*`, mas o catálogo usa `__temp` | Conferência com o catálogo |
| R-P5-12 | Exemplos com 1.962/4.588 blocos depois do novo estimador | Conferência com `base_stats.csv` (28/11) |
| R-P5-13 | Folga de 20% citada em §15.5.5.1; está em §15.5.5.3 | Leitura do SKS (28/11) |
| R-P5-14 | "Materializar sempre custa mais" em D-P5-11 | Refazendo o exemplo do SKS §15.5.4.2 (28/11) |
| R-P5-15 | D = 2.340 em vez de 3.060; economia de D-P5-07 subestimada; opção toss mal descrita | Revisor independente de números (28/11) |
| R-P5-16 | Imprecisões no roteiro do Trabalho 3 (2PL e recuperabilidade, TO, checkpoint fuzzy etc.) | Revisor independente de teoria (28/11) |
| R-P5-17 | Estimador cobrava `h−1` que a B+ não lê, e um fetch por ponteiro com o heap no buffer (1.008 × 15) | Teste do P3 (60 × 62) e matriz da bancada (29/11) |
| R-P5-18 | Dois regimes erravam −36% e +396% perto da fronteira; testes não pegavam a condição | Revisor independente de testes (29/11) |
| R-P5-19 | Fetch de B+ cobrado pela altura, mas o RID é físico; disputa da área DATA com o outro lado | Revisor independente de I/O (29/11) |

### Perguntas da P5 para responder sem consultar

1. **Como garante que a mesma chave não se perde?** A mesma função e a mesma
   seed rotulam os dois lados em cada rodada. Ao reaproveitar HASH, alinho pelo
   bucket físico (`bucket_of`), não por um hash novo.
2. **O que impede recursão infinita?** Teto de três níveis. A mesma chave nunca
   se separa, então o laço em blocos resolve o par grande dentro da memória.
3. **Quando ordenar não compensa?** Quando a entrada já vem de B+ na chave.
   Com B+ secundária, buscar cada registro por ponteiro pode sair mais caro que
   varrer e ordenar.
4. **O que a fórmula mede?** Transferências de blocos estimadas. Tempo depende
   também de CPU e seeks; cache e temporários nunca gravados mudam o real.
5. **Quando um join cabe em M=3?** Hash: uma página para o construtor e duas
   para cursores. Sort-merge com um lado já ordenado: as três páginas vão para
   o único sort. Com dois sorts simultâneos, o P4 exige M ≥ 6.
6. **Por que hash join ganha do sort-merge em aluno⋈inscricao?** Uma rodada
   GRACE custa 15.471; o sort-merge com dois heaps custa 25.565, porque ordenar
   cada lado exige duas fusões com M/2 páginas. Com materialização seletiva,
   cairia para 18.667, ainda acima do hash.
7. **Quando o sort-merge seria o melhor?** Quando as duas entradas já vêm
   ordenadas por B+ primária na chave: custo próximo de b_r + b_s, sem
   gravações e sem depender da distribuição do hash.

---

## 4. Trabalho 3: roteiro da arguição, com ligações à P5

As perguntas serão sobre transações, concorrência e recuperação. A estratégia é
responder a teoria e, sempre que puder, **ancorar num exemplo do nosso
sistema**: isso mostra que você entende os dois lados. As referências
**[P5]** abaixo são essas pontes.

### Tema I · Transações e escalonamentos

SKS cap. 17: §17.1 conceito (p. 799), §17.4 atomicidade e durabilidade (p. 805),
§17.5 isolamento (p. 807), §17.6 serializabilidade (p. 812), §17.7 isolamento e
atomicidade (p. 819), §17.8 níveis de isolamento (p. 821). E&N cap. 20: §20.1
(p. 746), §20.2 estados (p. 753), §20.3 ACID (p. 757), §20.4
recuperabilidade (p. 759), §20.5 serializabilidade (p. 763), §20.6 SQL (p. 773).

- **I.1 Transação, item de dados e ACID.** Transação é uma unidade lógica de
  trabalho: transferir R$ 100 de A para B é `read(A); A−=100; write(A);
  read(B); B+=100; write(B)`. Item de dados é a unidade que a transação lê ou
  grava; a **granularidade** pode ser um campo, um registro, um bloco, uma
  tabela ou o banco. **A**tomicidade: tudo ou nada. **C**onsistência: uma
  transação correta, **executada sozinha**, leva de um estado válido a outro
  válido (A+B constante).
  **I**solamento: o resultado concorrente equivale a alguma ordem serial.
  **D**urabilidade: depois do commit, o efeito sobrevive a falhas.
  **[P5]** No nosso sistema a granularidade natural é o **bloco**, porque é a
  unidade que o buffer pool transfere.
- **I.2 Atomicidade e durabilidade.** Se o sistema cai depois de `write(A)` e
  antes de `write(B)`, o dinheiro some: falta atomicidade. Se o commit foi
  confirmado mas o bloco de B só estava no buffer e o sistema caiu, falta
  durabilidade. Daí o subsistema de recuperação (log). Armazenamento
  **volátil**: RAM, perde tudo no crash. **Não volátil**: disco, SSD, sobrevive
  ao crash mas pode falhar. **Estável**: abstração que "nunca" perde dados,
  implementada com várias cópias não voláteis com falhas independentes (SKS
  §19.2.1). **[P5]** Os blocos lidos pelo join ficam no buffer (volátil); as
  partições temporárias são gravadas em disco, mas são descartáveis.
- **I.3 Os cinco problemas de concorrência.** (1) **Atualização perdida**: T1 e
  T2 leem X=80; T1 grava 75; T2 grava 84; a escrita de T1 some. (2) **Leitura
  suja** (atualização temporária): T2 lê o valor que T1 gravou e T1 aborta.
  (3) **Resumo incorreto**: T2 soma todas as contas enquanto T1 transfere; T2
  vê A antes e B depois do débito. (4) **Leitura não repetível**: T2 lê X duas
  vezes e T1 muda X entre as leituras. (5) **Fantasma**: T2 conta os alunos com
  CR > 9; T1 insere um aluno com CR 9,5; a segunda contagem dá outro número.
  **[P5]** Um GRACE lê aluno, grava partições e só depois lê inscricao. Sem
  controle de concorrência, uma inscrição inserida entre as duas leituras pode
  aparecer ou não, e o resultado pode não corresponder a nenhum instante: é o
  problema do resumo incorreto, numa escala maior.
- **I.4 Estados.** *Begin* → **ativa** → **parcialmente confirmada** (executou o
  último comando, mas o efeito ainda pode estar só em memória) → **confirmada**
  (registro de commit no log estável) → **terminada**. Se algo falha:
  **falha** → **abortada** (rollback concluído; pode ser reiniciada ou
  descartada) → terminada. SKS Fig. 17.1; E&N Fig. 20.4.
- **I.5 SGBDs com transações ACID.** Relacionais: PostgreSQL, Oracle,
  SQL Server, MySQL com InnoDB, IBM Db2, SQLite. NoSQL e NewSQL: MongoDB
  (transações multidocumento desde a 4.0), Neo4j, FoundationDB, CockroachDB e
  Google Spanner. Redis oferece `MULTI/EXEC`, mas sem rollback de comandos já
  executados.
- **I.6 Escalonamentos.**
  - **Schedule** é a ordem intercalada das operações de várias transações,
    preservando a ordem interna de cada uma. **Serial**: uma transação inteira
    depois da outra; sempre correto, mas sem concorrência. **Não serial**:
    intercalado; é o que se quer, desde que seja **serializável** (equivalente
    a algum serial), porque aproveita CPU enquanto outra espera disco.
  - **Recuperável**: se Tj lê algo gravado por Ti, Ti confirma antes de Tj.
    `w1(X) r2(X) c2 a1` é **irrecuperável**: T2 confirmou um valor que foi
    desfeito.
  - **Cascata**: o abort de T1 obriga a abortar T2, que leu de T1, e assim por
    diante. **Cascadeless**: só se lê valor já confirmado
    (`w1(X) c1 r2(X)`). **Estrito**: não se lê **nem se grava** item escrito
    por transação pendente. Estrito ⊂ cascadeless ⊂ recuperável.
  - **Conflito**: duas operações de transações diferentes, no mesmo item, e
    pelo menos uma é escrita (leitura-gravação ou gravação-gravação).
    **Equivalência por conflito**: uma vira a outra trocando operações
    adjacentes que não conflitam. **Serializável por conflito**: equivalente
    por conflito a um serial. Teste: grafo de precedência com aresta Ti→Tj
    quando um conflito ocorre nessa ordem; **acíclico** ⇔ serializável por
    conflito, e a ordem topológica dá o serial.
  - **Equivalência por visão**: mesmas leituras iniciais, cada leitura lê do
    mesmo escritor, mesmo escritor final de cada item. **Serializável por
    visão** inclui todos os serializáveis por conflito e mais alguns, com
    **escritas cegas** (gravar sem ler antes). Exemplo:
    `r1(Q) w2(Q) w1(Q) w3(Q)` é serializável por visão (equivale a T1,T2,T3)
    mas não por conflito. Testar visão é NP-completo; por isso os SGBDs usam
    conflito.
- **I.7 Outras equivalências.** Equivalência por **resultado** (mesmo estado
  final para aquela entrada) é fraca demais: depende dos valores. Equivalência
  baseada em **semântica das operações** (ex.: dois incrementos comutam mesmo
  sendo escritas) permite mais concorrência que conflito; é a base de locks de
  incremento e de *operation-level concurrency* (SKS §18.10). O custo é exigir
  conhecimento da operação. E&N §20.5.5, p. 773, usa exatamente o exemplo de
  transações de débito e crédito, que comutam. Equivalência por resultado: E&N
  §20.5.1.
- **I.8 Serialização no controle de concorrência.** Os protocolos não testam
  grafos depois; eles **garantem por construção** que só surgem schedules
  serializáveis (2PL, timestamps, validação). O grafo de precedência é a prova
  teórica de que funcionam (E&N §20.5.3, p. 770).
- **I.9 Níveis de isolamento SQL** (SKS §17.8, p. 821):
  - **Read Uncommitted**: permite leitura suja.
  - **Read Committed**: proíbe leitura suja; permite leitura não repetível.
  - **Repeatable Read**: proíbe também a não repetível; permite fantasma.
  - **Serializable**: proíbe tudo (o SKS observa que "normalmente" garante
    serializabilidade).

  Os quatro níveis proíbem a **escrita suja** (*dirty write*). Sintaxe DTL:
  `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;` (SKS p. 822; E&N §20.6,
  pp. 773–775). Produtos reais podem dar mais que o mínimo: o Repeatable Read
  do PostgreSQL é snapshot isolation e impede o "fantasma" **no sentido do
  padrão SQL** (reler o mesmo predicado dá o mesmo resultado). No sentido do
  SKS, o fantasma é o conflito entre um predicado lido e uma inserção, e o SI
  **não** o detecta: duas transações leem o maior número de nota e criam duas
  notas com o mesmo número (SKS p. 877, nota 5). **[P5]** Um join analítico longo
  como aluno⋈inscricao, em Read Committed, pode ver inscricao num estado mais
  novo que aluno.

### Tema II · Bloqueios e 2PL

SKS §18.1 (p. 835), §18.2 deadlock (p. 849); E&N §21.1 (p. 782).

- **II.1 Lock binário e S/X.** Binário: o item está travado ou livre; `lock(X)`
  espera se travado, `unlock(X)` libera. Simples, mas impede até dois leitores
  ao mesmo tempo. **Shared (S)** para ler: vários ao mesmo tempo. **Exclusive
  (X)** para gravar: sozinho. Compatibilidade: só S com S. **Upgrade** S→X
  (leu, decidiu gravar) e **downgrade** X→S. Granularidade grossa (tabela) =
  pouco overhead e pouca concorrência; fina (registro) = o contrário.
  **[P5]** Um join que varre aluno e inscricao inteiras faria milhares de locks
  S de registro; um lock S em cada tabela é muito mais barato.
- **II.2 Gerente de bloqueios e tabela de locks.** O gerente recebe pedidos
  lock/unlock e responde com a concessão (*lock-grant*) ou com um pedido de
  rollback (deadlock); enquanto não há resposta, a transação fica bloqueada. A tabela de locks é um
  hash indexado pelo item; cada entrada tem uma lista com a transação, o modo
  (S/X) e se foi concedido ou está esperando. Pedido novo: concedido se é
  compatível com todos os concedidos **e** não há ninguém esperando antes
  (evita starvation). No unlock, remove-se a entrada e verifica-se quem pode
  ser concedido na fila. Se a transação aborta, o gerente apaga também os
  pedidos pendentes dela (SKS §18.1.4, p. 844).
- **II.3 2PL.** Fase de **crescimento**: só adquire locks; fase de
  **encolhimento**: só libera. Garante **serializabilidade por conflito**
  (a ordem dos pontos de bloqueio, os *lock points*, é a ordem serial).
  **Não** evita deadlock e **não** garante nem schedule **recuperável** nem
  cascadeless. Exemplo: T1 grava A e solta X(A) na fase de encolhimento; T2 lê
  A e confirma; T1 aborta. O 2PL **estrito** corrige isso (SKS §18.1.3,
  pp. 841–843; E&N §21.1.2).
- **II.4 Variantes.** **Básico**: só a regra das duas fases. **Conservador
  (estático)**: adquire tudo antes de começar; não tem deadlock, mas precisa
  saber antes o que vai usar. **Estrito**: segura os X até o commit/abort;
  gera schedules estritos (logo cascadeless e recuperáveis). **Rigoroso**:
  segura S e X até o fim; a ordem serial é a ordem dos commits. Não confundir
  2PL com **two-phase commit** (protocolo distribuído).
- **II.5 Deadlock e prevenção.** T1 tem X(A) e pede B; T2 tem X(B) e pede A.
  **Wait-die** (não preemptivo): o mais velho espera o mais novo; o mais novo
  que pede algo do velho morre. **Wound-wait** (preemptivo): o velho "fere"
  (aborta) o novo; o novo espera o velho. Nos dois, a transação reiniciada
  mantém o **timestamp original**, então um dia vira a mais velha: sem
  starvation. Outras: travar tudo antes de começar; ordenar os itens e travar
  sempre nessa ordem; timeout. O E&N (§21.1.3, p. 791) cita ainda *no waiting*
  (se não conseguir o lock, aborta na hora) e *cautious waiting* (só espera se
  quem segura o lock não estiver esperando).
- **II.6 Detecção e starvation.** **Grafo de espera** (Ti→Tj se Ti espera
  Tj); ciclo = deadlock. Recuperação: escolher vítima (menor custo, menos
  trabalho feito, menos locks), rollback total ou parcial, reiniciar.
  **Starvation**: a mesma transação é sempre escolhida como vítima, ou sempre
  ultrapassada na fila. Não ocorre só em deadlock: acontece também na fila de
  locks (pedidos S sucessivos impedem um X para sempre) e em protocolos que
  reiniciam transações. Solução: contar o número de rollbacks no custo da
  vítima, ou fila FIFO.
- **II.7 Mercado.** SQL Server e Db2: bloqueio com múltipla granularidade e
  *lock escalation*, que só é 2PL estrito nos níveis Repeatable Read e
  Serializable; no nível padrão (Read Committed, *cursor stability*), o lock S
  é solto logo depois da leitura, o que não é 2PL (SKS §18.9, pp. 880–881). MySQL/InnoDB: locks de registro e de intervalo
  (*next-key locks*) para gravações, mais MVCC para leituras. Oracle e
  PostgreSQL: locks para gravação, MVCC para leitura.

### Tema III · Outros protocolos de bloqueio

SKS §18.1.5 grafos, §18.3 múltipla granularidade (p. 853), §18.4 fantasmas
(p. 857); E&N §21.5 (p. 800) e §21.6 índices (p. 805).

- **III.1 Grafos e protocolo de árvore.** Impõe-se uma ordem parcial (árvore)
  sobre os itens. No **protocolo de árvore** (só locks X): o primeiro lock pode
  ser em qualquer nó; depois, só se trava um nó se o **pai** estiver travado;
  pode-se soltar a qualquer momento; um nó solto não é travado de novo.
  Garante serializabilidade por conflito e **não tem deadlock**; libera locks
  cedo, o que **pode** dar mais concorrência (há schedules possíveis num e
  impossíveis no outro, nos dois sentidos; SKS p. 848). Contras: pode travar
  nós que não vai usar e exige saber antes quais itens serão acessados;
  **não** garante recuperável nem cascadeless sem regras extras (segurar X até
  o fim ou dependências de commit). É a ideia por trás do *latch crabbing* em
  B+ (SKS §18.10.2, pp. 885–887). **[P5]** A B+ do P3 seria acessada assim num SGBD real.
- **III.2 Granularidade e modos de intenção.** Hierarquia banco → tabela →
  bloco → registro. Travar a tabela em S cobre implicitamente todos os
  registros. Para não precisar varrer descendentes, quem trava um nó mais
  baixo marca intenção nos ancestrais: **IS** (vai ler embaixo), **IX** (vai
  gravar embaixo), **SIX** (lê tudo, grava parte embaixo).
  Compatibilidades: IS com tudo menos X; IX com IS e IX; S com IS e S; SIX só
  com IS; X com nada.
- **III.3 Upgrade/downgrade.** No 2PL, upgrade S→X só na fase de crescimento e
  downgrade X→S só no encolhimento. No protocolo de árvore só há X, então não
  há conversão. Em MGL, converter para um modo mais forte (ex.: IS→IX,
  S→SIX) é prática comum na literatura (Gray), mas não é uma regra dos dois
  livros.
- **III.4 Gerente de locks em MGL.** A mesma tabela de locks, com os modos de
  intenção, e cada pedido percorrendo a hierarquia de cima para baixo.
- **III.5 MGL 2PL.** Regras: respeitar a matriz; travar a raiz primeiro; para
  S/IS num nó, o pai deve estar em IS ou IX; para X/SIX/IX, o pai em IX ou SIX;
  seguir 2PL; soltar de baixo para cima. Garante serializabilidade por
  conflito; com 2PL estrito, também estrito e cascadeless. Vantagem: transação
  longa pega um lock grosso e curta pega lock fino. Desvantagem: deadlocks
  continuam possíveis. **[P5]** Um join que varre tabelas inteiras pediria
  **IS no banco e S em aluno e em inscricao**: três locks em vez de 550 mil.
  Isso também resolve o **fantasma**: com a tabela em S, ninguém insere uma
  inscrição no meio do join (SKS §18.4).
- **III.6 Mercado (bloqueio que não é 2PL).** *Crabbing* e B-link nos índices
  B+ (SKS §18.10.2); locks de intervalo (*next-key*/*key-range*) do InnoDB e
  do SQL Server para fantasmas; os locks de predicado do SSI do PostgreSQL, que
  o SKS diz não serem mantidos em duas fases (p. 879). Atenção: a MGL **é** 2PL
  (uma das regras dela é a das duas fases, SKS p. 856).

### Tema IV · Timestamps e versões

SKS §18.5 (p. 861), §18.7 (p. 869); E&N §21.2 (p. 792), §21.3 (p. 795).

- **IV.1 Timestamp ordering.** Cada transação recebe TS(Ti) ao começar; cada
  item guarda R-TS e W-TS. `read(Q)`: se TS(Ti) < W-TS(Q), Ti leria um valor
  "do futuro" → rollback. `write(Q)`: se TS(Ti) < R-TS(Q) ou TS(Ti) < W-TS(Q)
  → rollback. **Regra de Thomas**: se TS(Ti) ≥ R-TS(Q) mas TS(Ti) < W-TS(Q),
  **ignora** a escrita obsoleta em vez de abortar; aceita schedules
  serializáveis por visão que não são por conflito (E&N p. 795: não impõe
  serializabilidade por conflito). Sem deadlock (ninguém espera). A transação
  desfeita **recebe um timestamp novo** ao reiniciar (SKS p. 863; E&N p. 794),
  ao contrário do wait-die/wound-wait; por isso pode haver starvation
  (*cyclic restart*). Não é recuperável por si só. A versão
  **estrita** atrasa leituras e escritas de itens cujo escritor ainda não
  confirmou, o que a torna estrita e cascadeless.
- **IV.2 MVCC.** Cada escrita cria uma versão nova; leitores leem uma versão
  antiga compatível e **não bloqueiam escritores**. Custo: espaço e coleta das
  versões velhas. Garantias dependem do protocolo (IV.3 e IV.4).
- **IV.3 MVTO** (SKS pp. 870–871). A leitura sempre tem sucesso: lê a versão
  Qk com o maior W-TS ≤ TS(Ti). Escrita: se TS(Ti) < R-TS(Qk), rollback; se
  TS(Ti) = W-TS(Qk), sobrescreve Qk; senão, cria versão nova. Garante
  serializabilidade. Desvantagens: toda leitura atualiza o R-TS (um acesso a
  disco a mais) e conflitos se resolvem por rollback, não por espera. **Não**
  é recuperável nem cascadeless por si só: é preciso esperar o commit de quem
  escreveu a versão lida.
- **IV.4 MV2PL.** Transações de atualização usam 2PL rigoroso; as de leitura
  recebem um timestamp e leem a versão correspondente, sem pedir locks. No E&N,
  há os locks de certificação (*certify*): o escritor só promove sua versão
  quando nenhum leitor usa a antiga. Garante schedules **recuperáveis e
  cascadeless**, e a ordem serial é a dos commits (SKS p. 872). Evita aborts
  em cascata, mas pode ter deadlock (E&N p. 797).
- **IV.5 Mercado.** PostgreSQL (MVCC; SSI no SERIALIZABLE), Oracle (MVCC por
  undo; o SERIALIZABLE dele é snapshot isolation), SQL Server (opções SNAPSHOT
  e RCSI), MySQL/InnoDB (MVCC para leituras), CockroachDB (MVCC com
  timestamps), MongoDB/WiredTiger (snapshots).
  **[P5]** Num SGBD com MVCC, o nosso join analítico longo leria um snapshot de
  aluno e inscricao sem travar ninguém que estivesse inserindo inscrições.

### Tema V · Validação e snapshot isolation

SKS §18.6 (p. 866), §18.8 (p. 872); E&N §21.4 (p. 798).

- **V.1 Validação (otimista).** Três fases: **leitura** (trabalha em cópias
  locais), **validação** (testa conflitos), **escrita** (aplica). No SKS,
  TS(Ti) é o instante da validação (p. 868). Teste para Ti contra cada Tk com
  TS(Tk) < TS(Ti): ou Tk terminou antes de Ti começar,
  ou Tk terminou antes de Ti validar **e** o conjunto de escrita de Tk não
  intersecta o de leitura de Ti. O E&N (§21.4.1, p. 798) acrescenta uma
  terceira condição, com escrita × escrita, quando as fases de leitura se
  sobrepõem. Garante serializabilidade por conflito e é
  cascadeless (só grava depois de validar). Recomendado quando conflitos são
  raros (maioria de leituras). Desvantagem: trabalho desperdiçado e starvation
  de transações longas sob disputa.
- **V.2 Snapshot isolation.** A transação lê o snapshot confirmado no seu
  início (versionamento + timestamp de início) e, no commit, é **validada**: se
  outra transação concorrente já confirmou escrita no mesmo item, aborta
  (*first committer wins*; a variante *first updater wins*, usada no
  PostgreSQL, detecta na hora da escrita, SKS §18.8.2, pp. 874–875). Como só
  lê dados confirmados, é **recuperável e cascadeless**. Não há leitura suja,
  não repetível nem atualização perdida, mas há **write skew**. Exemplo do SKS
  (pp. 876–877): a regra é conta corrente + poupança ≥ 0; cada transação lê as
  duas e retira de uma conta diferente; itens diferentes, ninguém aborta, a
  soma fica negativa. Logo, **não é serializável**.
- **V.3 SSI.** Detecta a "estrutura perigosa" de duas dependências de
  leitura-escrita consecutivas entre transações concorrentes e aborta uma
  delas. Torna o SI serializável com overhead pequeno; pode abortar
  transações que seriam corretas (falso positivo). É o SERIALIZABLE do
  PostgreSQL.

### Tema VI · Recuperação e falhas (o mais próximo da P5)

SKS §13.5 buffer (p. 604), §19.1 falhas (p. 907), §19.2 armazenamento (p. 908),
§19.3 recuperação e atomicidade (p. 912), §19.4 algoritmo (p. 922), §19.5
gerência de buffer (p. 926), §19.6 perda de mídia (p. 930), §19.7 backup remoto
(p. 931), §19.9 ARIES (p. 941). E&N §22.1 (p. 814), §22.2 (p. 821), §22.3
(p. 823), §22.4 *shadow paging* (p. 826), §22.5 ARIES (p. 827), §22.7 catástrofes
(p. 832).

- **VI.1 Armazenamento e gerente de buffer.** Hierarquia: registradores →
  cache → RAM (volátil) → SSD/disco (não volátil) → fita/backup remoto. A
  unidade de transferência entre disco e memória é o **bloco**; as operações
  são `input(B)` (disco → buffer) e `output(B)` (buffer → disco); a transação
  usa `read(X)`/`write(X)` no buffer. O gerente de buffer decide quem sai
  (LRU, MRU, toss-immediate), respeita **pin** (bloco fixado não sai, SKS
  §13.5.1.2) e, por causa da recuperação, pode ser obrigado a **forçar** blocos
  ao disco ou a esperar a gravação do log (WAL). Tipos de buffer: o de dados, o
  **de log** (registros de log antes de ir ao disco estável) e o do sistema
  operacional (o SGBD costuma evitar a dupla bufferização). Entre cache e RAM
  a unidade é a linha de cache; entre RAM e disco, o bloco. O E&N (§20.2.4,
  p. 756) cita ainda estratégias próprias de SGBD: *domain separation* (uma
  área por tipo de página), *hot set* e DBMIN; e §22.1.2, p. 815, descreve
  atualização *in-place* × *shadowing*, *dirty bit* e *pin bit*.
  **[P5]** Isso é a nossa camada 4: buffer pool com áreas separadas por uso
  (CATALOG, INDEX, DATA, WORK; D-P1-07), `pin/unpin` em todo acesso, LRU e MRU
  (D-P1-08) e toss-immediate (D-P1-09). Na P5 medimos que a política quase não
  muda o custo dos joins (D-P5-16), exatamente pelo argumento do SKS §13.5.2: o
  MRU só ganha quando o mesmo bloco volta, como no laço interno do nested-loop.
- **VI.2 Tipos de falha.** **Falha de transação**: erro lógico (dado
  inválido) ou de sistema (deadlock → abort). **Crash do sistema**: queda de
  energia ou bug; perde a memória volátil, o disco fica intacto
  (*fail-stop*). **Falha de disco**: perde dados não voláteis; recupera-se de
  backup + log arquivado. O E&N (§20.1.4, pp. 752–753) lista seis tipos: falha
  do computador, erro de transação ou sistema, condição de exceção detectada
  pela transação, imposição do controle de concorrência, falha de disco e
  catástrofes físicas.
- **VI.3 Log × shadow.** **Log**: cada atualização gera um registro
  `<Ti, X, antigo, novo>`; a recuperação desfaz (undo) e refaz (redo).
  **Shadow copy/paging**: a transação escreve em cópias; o commit troca
  atomicamente o ponteiro (tabela de páginas) para a versão nova; a antiga
  continua válida até lá. **Idempotente**: aplicar redo (ou undo) uma ou várias
  vezes dá o mesmo resultado; o SKS exige isso dos dois, o que é essencial porque o sistema pode cair de novo
  durante a recuperação.
- **VI.4 Tipos de registro de log.** `<Ti start>`, `<Ti, X, V_antigo,
  V_novo>`, `<Ti commit>`, `<Ti abort>`, `<checkpoint L>` (L = transações
  ativas) e, no undo, registros de compensação (*redo-only*, CLRs no ARIES).
  O E&N inclui ainda `[read_item, T, X]`, usado para descobrir quem precisa
  de rollback em cascata (p. 755; Fig. 22.1, p. 820).
- **VI.5 WAL, steal e force.** **WAL**: o registro de log de uma atualização vai
  ao armazenamento estável **antes** do bloco de dados correspondente; e o
  `<commit>` vai antes de confirmar ao usuário. **Steal**: o buffer pode gravar
  no disco um bloco alterado por transação ainda não confirmada → precisa de
  **UNDO**. **No-steal**: não pode. **Force**: no commit, todos os blocos
  alterados vão ao disco → não precisa de **REDO**. **No-force**: não vão →
  precisa de REDO. Sistemas reais usam steal/no-force (mais flexível para o
  buffer) e pagam UNDO/REDO.
- **VI.6 Checkpoints e backup.** Checkpoint limita até onde o log precisa ser
  lido. **Normal (quiescente)**: suspende atualizações, grava o log e todos os
  blocos sujos, grava `<checkpoint L>`. **Fuzzy**: monta em memória a lista dos
  blocos sujos, grava `<checkpoint L>` e deixa as transações voltarem a rodar;
  os blocos listados são gravados depois. Até terminarem, vale o checkpoint
  **anterior**: o SKS só atualiza o ponteiro `last-checkpoint`, numa posição
  fixa do disco, depois de gravar todos os blocos (§19.5.4, p. 930); o E&N
  grava `[begin_checkpoint]` e, ao terminar, `[end_checkpoint]` (§22.1.4,
  p. 819). Periodicidade: com mais checkpoints, a recuperação
  fica mais rápida e a operação normal fica mais lenta. Backup (**dump**) é o
  equivalente para a mídia: normal (sistema parado) ou fuzzy (com o sistema
  rodando e o log cobrindo as mudanças durante a cópia).
- **VI.7 Atualização imediata.** O banco pode ser alterado antes do commit
  (steal). Com **force**: UNDO/NO-REDO. Com **no-force**: UNDO/REDO, com
  checkpoints. Crash, no procedimento do E&N (§22.3, p. 825): desfaz as
  transações ativas, de trás para frente, e depois refaz as confirmadas desde
  o checkpoint. O SKS (§19.4.2, pp. 923–925) faz diferente: uma passada de
  REDO repete **toda** a história desde o checkpoint, inclusive as
  incompletas, e monta a *undo-list*; depois, uma passada de UNDO desfaz as da
  lista. Diga de qual livro é o procedimento que você descrever. Abort de uma
  transação: percorre o log para trás restaurando `V_antigo` e grava `<abort>`.
  Cascata: quem leu valores dela também precisa ser desfeito, o que um
  escalonamento estrito evita.
- **VI.8 Atualização postergada.** Nada vai ao banco antes do commit
  (**no-steal**) e, tipicamente, o commit não força os blocos (**no-force**).
  Logo **NO-UNDO/REDO**: no crash, refaz, na ordem do log, as escritas das
  transações confirmadas desde o último checkpoint; as ativas são ignoradas e
  reenviadas (E&N §22.2, pp. 821–823). Com force também, o REDO seria
  dispensável, mas gravar vários blocos no commit não é atômico. O abort só
  descarta as mudanças locais, sem cascata, porque os locks de escrita ficam
  presos até o commit (2PL estrito). Custo: o buffer precisa
  segurar todas as páginas alteradas até o commit.
- **VI.9 Shadow paging.** **NO-UNDO/NO-REDO**: a versão confirmada nunca foi
  sobrescrita. Crash: basta usar a tabela de páginas antiga. Abort: descarta
  as páginas novas. Contras: copiar páginas, fragmentar dados, coletar lixo e
  dificuldade com transações concorrentes: com concorrência, o E&N (§22.4,
  p. 826) diz que ainda são precisos log e checkpoints. O SKS (Nota 19.1,
  p. 914) diz que o *shadow copy* é usado em editores de texto e bancos
  pequenos e que o *shadow paging* não é muito usado em SGBDs.
- **VI.10 Perda de mídia e backup remoto.** Dump periódico do banco em mídia
  estável, log arquivado; recuperação = restaurar o dump e refazer o log a
  partir dele. RAID espelha ou usa paridade (protege disco, não erro
  humano); NAS centraliza o armazenamento. **Backup remoto**: um site
  secundário recebe o log. **One-safe**: confirma quando o log está estável no
  primário; pode perder commits se o primário cair. **Two-very-safe**: só
  confirma quando o log está estável nos dois; se um cair, não confirma nada.
  **Two-safe**: igual ao anterior quando os dois estão ativos; se o remoto
  cair, passa a confirmar só no primário.

**[P5] Respostas-ponte que valem pontos:**

- *"Seu join precisa de log?"* Não para o resultado: é uma consulta só de
  leitura, que não altera tabelas. As **partições temporárias** são privadas
  da consulta e descartáveis: se o sistema cair no meio, elas são apagadas e a
  consulta roda de novo. Por isso não precisam de WAL, undo nem redo, e o
  `close` dos temporários, que testamos em abandono e exceção, faz o papel da
  "limpeza" depois de um abort.
- *"Qual a diferença entre pin e lock?"* `pin` (SKS §13.5.1.2) impede o
  **buffer** de expulsar o bloco enquanto um cursor o usa; dura o tempo de uso
  da página (no exemplo do MRU, SKS p. 609, o processamento inteiro do bloco).
  `lock` (cap. 18) impede **outra transação** de usar o item de forma
  conflitante; no 2PL estrito dura até o commit. Há ainda o *latch*, trava
  curta numa estrutura interna, solta logo após a operação (SKS §18.10.2,
  p. 886; E&N §21.7.3, p. 807). Desafixar uma página não confirma
  nada.
- *"Steal/force afeta o seu join?"* Indiretamente: com steal, páginas sujas de
  outras transações podem ser gravadas para abrir espaço para as nossas páginas
  WORK; sem WAL, isso violaria a atomicidade delas. A reserva da área WORK
  (`reserve_work`) é o equivalente de não deixar uma consulta grande expulsar
  tudo do buffer.
- *"O `eng.cold()` é um checkpoint?"* Não. Ele esvazia o buffer para medir com
  cache frio; não registra nada em log e não serve para recuperação.

Dica final: para cada pergunta, responda em três passos: a **definição**, um
**exemplo pequeno** (um escalonamento de 4 a 6 operações) e o **porquê**
(que problema aquilo evita). Quando couber, feche com a ponte para o nosso
sistema.
