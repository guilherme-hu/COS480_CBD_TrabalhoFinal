# Revisão do código gerado

## Ordem de carga perdida no SQLite — corrigido

- Arquivo: `bench/sqlite_ref.py`, método `create_schema`, mapeamento de INT.
- Categoria: correção/metodologia experimental.
- Defeito: a primeira versão usava `INTEGER` para a coluna numérica com PK.
  No SQLite, `INTEGER PRIMARY KEY` passa a ser alias de `rowid`. A exportação
  `ORDER BY rowid` ordenava as chaves em vez de preservar a inserção aleatória.
  Isso invalidaria o objetivo de produzir heaps sem ordenação por acaso.
- Detecção: `test_sqlite_integrity_and_subsets` falhou comparando a sequência
  exportada com a sequência do gerador. A primeira disciplina retornada tinha
  código 1, mas o primeiro registro gerado tinha código 2.
- Correção: declarar o tipo SQL como `INT`, mantendo a afinidade de inteiro
  e um `rowid` independente da PK. A base final foi regenerada após a correção.
- Regressão: comparação de todos os registros das seis tabelas em escala
  pequena; checksums e consultas verificados por uma implementação Python
  independente. A primeira versão de `sqlite_ref.py` está em `raw/`.

## Volumes de turma — decisão de preparação

- P6 sugere 10 mil turmas e exige ≥1280 blocos para tabelas grandes na
  configuração-base. Pelo layout definido, 10 mil turmas ficam muito abaixo.
- A base final usa `--rows turma=100000`, com override explícito no manifesto.
  Os volumes originais continuam sendo os padrões do gerador.
- A preparação registra estimativas separadamente de estatísticas físicas.
  `b`/`bfr` não foram preenchidos com números inventados; a carga pelo catálogo
  registra os dados reais quando as camadas P1/P2/P3 estiverem disponíveis.

## Fronteiras e validação

- Nenhum acesso a `FileManager.read/write` foi introduzido.
- A referência SQLite e sua indexação são preparação/oráculo, fora de medições.
- Gerador, leitura do SQLite e assinaturas percorrem registros em streaming.
- A memória dos subconjuntos é limitada pelo orçamento de bytes.
- Testes do adaptador usam dublê do catálogo; isso não constitui validação da
  pilha física, ainda ausente.
- Contratos e esquemas são comparados aos trechos literais da arquitetura.

## N comum dos pares bucket-join inflava o lado menor — corrigido (08/11, #5)

- Arquivo: `bench/build.py`, `physical_plan`, laço dos pares `_eq_`.
- Categoria: eficiência / metodologia experimental (afeta a contagem medida).
- Defeito: a versão gerada pela IA nesta sessão usava `N = max(N_r, N_s)`
  (limitado por V(A)) para o par hash do bucket-join. Na escala 1, B = 4096,
  `curso` passaria de ~2 para 34–50 blocos e `aluno` de ~1 962 para ~5 735
  blocos, quase todos com um bucket meio vazio. O custo do bucket-join é
  `b_r + b_s`, então esses blocos entrariam direto na medição.
- Detecção: conta de blocos feita ao escrever o cartão D-P6-01 (antes do commit),
  comparando as opções com os volumes de `results/base_stats.csv`.
- Correção: `N = min(N_r, N_s)`, limitado por V(A) do lado NOT UNIQUE. Total
  estimado no par aluno ⋈ inscricao cai de ~11 470 para ~7 360 blocos.
- Regressão: `test_plan_and_catalog_adapter` confere N e seed iguais no par e
  N ≤ V(A). A confirmação física depende da carga real (#14).
- Status da decisão: provisória (D-P6-01), a rever com o integrante.

## Exceção de operador derrubava a rodada inteira — corrigido (08/11, #11)

- Arquivo: `bench/run.py`, `measure` (versão bruta em `ai/P6/raw/run_v1.py`).
- Categoria: robustez do orquestrador.
- Defeito: só `NotApplicable` era tratada; qualquer outro erro de um operador
  de P4/P5 (ex.: `IndexError` por offset fora do bloco) propagava e encerrava
  a matriz, perdendo horas da rodada final.
- Detecção: autorrevisão do protocolo contra P6 §6.4 (rodada longa que pode cair).
- Correção: grava `status=error` com o tipo e a mensagem e segue; o resultado
  parcial não é gravado como medida. Se sobrar página fixada, aborta (`PinLeak`).
- Regressão: `tests/test_run.py::test_operator_bug_is_recorded_not_fatal_unless_pins_leak`.

## Achados da revisão do P2 nos PRs #28–#35 (09/11)

Revisão feita pelo guilherme-hu (P2) com IA, comentada em cada PR. Todos os
achados abaixo foram reproduzidos antes da correção (teste que falhava).

### `base_stats.csv` versionado ainda listava os subconjuntos (#28/#5)

- Arquivo: `results/base_stats.csv`.
- Categoria: artefato desatualizado.
- Defeito: a #5 tirou `aluno_p`, `detalhes_p` e `turma_p` do código, mas o CSV
  versionado não foi regenerado e seguia com 9 linhas deles.
- Correção: regenerado com os mesmos argumentos (`--scale 1 --rows turma=100000`);
  os SHA-256 dos dados são idênticos, só saem os subconjuntos e os `V(A)` de
  colunas fora do escopo.

### Índice secundário "clustering" sobre B+ e hash sem medição (#32/#10)

- Arquivo: `bench/matrix.py`, `_select_paths`.
- Categoria: aderência ao enunciado (requisito sem medição).
- Defeito: o caminho c (SECONDARY) só existia sobre heap. O enunciado §4.2 lista
  o B+ secundário em campo NOT UNIQUE também para B+ e hash primários, e o plano
  físico já cria esse índice em `aluno.cr` sobre `aluno__bt_dre` e `aluno__hs_dre`.
- Correção: a faixa em `cr` ganha `c_secondary_on_btree` e `c_secondary_on_hash`,
  com e sem `sort_ptrs` (18 linhas de faixa em vez de 10).
- Regressão: `test_select_matrix_counts` e `test_select_values_come_from_workload`.

### Exceção no `cost_fn` derrubava a rodada (#33/#11)

- Arquivo: `bench/run.py`, `measure`.
- Categoria: robustez do orquestrador (mesma família do achado da #11 acima).
- Defeito: a correção anterior tratou exceções do operador, mas não as do
  `cost_fn`; um `KeyError` na função de custo chegava ao `main`. O mesmo valia
  para `expected[exp.query_id]` com um id ausente do `workload.json`.
- Correção: as duas viram `status=error` e a rodada segue.
- Regressão: `test_cost_fn_bug_is_recorded_like_operator_bug` e
  `test_unknown_query_id_is_an_error_row_and_run_continues`.

### `summary.csv` e `--resume` misturavam bases diferentes (#35/#13)

- Arquivo: `bench/run.py`, `summarize`, `run` e `main`.
- Categoria: metodologia experimental (resultado errado sem aviso).
- Defeito: o resumo lia todo CSV de `results/raw/`, e com o mesmo `exp_id` em
  dois arquivos vencia o de nome maior. Nenhuma coluna registrava a base:
  `2026-11-09_all.csv` (`io.reads=9999`) e `tiny_all.csv` (`io.reads=7`)
  davam `io.reads = 7` no resumo. O `--resume` com outro `--data` misturava
  repetições de bases diferentes.
- Correção: coluna `dataset` (12 primeiros hex do SHA-256 do `workload.json`)
  em toda linha; `run` recusa `previous` de outra base e `summarize` só lê a
  base pedida (ou recusa se houver mais de uma).

### Regra dos 5% aceitava contagem de I/O diferente entre repetições (#35/#13)

- Arquivo: `bench/run.py`, `stable`.
- Categoria: metodologia experimental (esconde bug de contagem).
- Defeito: `stable` aceitava até 5% de variação em `io.reads + io.writes`
  (`1000, 1020, 1040` passava), e a mediana escondia a diferença. Com cache
  frio e a mesma base a contagem é determinística (P6 §6.2): se varia, há bug
  em `cold()`, na política ou no prefetch. O guia descrevia a regra assim e o
  código seguiu o guia sem questionar.
- Correção: contadores `io.*`/`bp.*` idênticos entre repetições; os 5% valem só
  para o tempo. Divergência vira `status=nondeterministic` e bloqueia o relatório.
  Guia P6 §6.2 atualizado.

### `--resume` nunca refazia um experimento com `error` (#35/#13)

- Arquivo: `bench/run.py`, `run`.
- Categoria: correção.
- Defeito: `if reps[0]['status'] != 'ok': continue` pulava `N/A` (correto,
  é determinístico) e também `error`; depois de o dono corrigir o operador, o
  erro antigo ficava no resumo para sempre.
- Correção: só `N/A` é final. Se a última tentativa terminou em `error`,
  `nondeterministic` ou `valid=False`, o resume mede de novo do zero
  (repetições numeradas depois das existentes) e o resumo usa só a última tentativa.

### Linha truncada no CSV quebrava o `--resume` (#35/#13)

- Arquivo: `bench/run.py`, `read_rows`/`CsvLog`.
- Categoria: robustez (rodada que cai no meio da gravação).
- Defeito: com a última linha pela metade, o `DictReader` devolve `None` e
  `stable` levantava `TypeError`; o modo `'a'` ainda colaria a linha seguinte
  na metade que sobrou.
- Correção: no resume, confere o cabeçalho contra `COLUMNS` e descarta a última
  linha incompleta; `CsvLog` troca quebras de linha por espaço (uma linha do CSV
  é sempre uma linha do arquivo).

## `exp_id` de faixa com ponto quebrava a leitura das figuras (09/11, #23)

- Arquivo: `bench/plots.py`, `select_series` (bruto em `ai/P6/raw/plots_v1.py`).
- Categoria: correção (parsing).
- Defeito: o código gerado separava o `exp_id` com `split('.')`, mas o id da
  consulta de faixa tem ponto (`select.range_cr_0.01.a_scan`); o rótulo do caminho
  saía errado e a seletividade virava `0`.
- Detecção: `test_select_series_averages_the_20_dres` (KeyError em `'0.01'`).
- Correção: separa pelo último ponto (`rsplit('.', 1)`).

## Revisão independente da pilha #24/#22/#23/#6/#19/#3/#8 (12/11)

Três revisores (subagentes de contexto limpo, só leitura) com focos de
corretude, aderência ao contrato e qualidade dos testes. Cada achado abaixo foi
reproduzido pelo agente antes de ser aceito (testes do revisor em scratchpad:
8 falhando antes da correção; mutações aplicadas numa cópia: 18 de 21 sobreviviam).
Código bruto: `ai/P6/raw/compare_cost_v1.py`, `plots_v1.py`, `report_v1.py`,
`matrix_factors_v1.py`.

### Linha com resultado errado entrava no estimado × medido e nas figuras (#22/#23)
- Arquivos: `bench/compare_cost.py` (`compare`), `bench/plots.py` (`join_series`, `select_series`).
- Categoria: corretude (validação ignorada).
- Defeito: `summarize` grava a tentativa com `status='ok'` e `valid='False'`; os dois
  módulos filtravam só por `status`. Uma junção errada com `io.reads = est.reads`
  saía "dentro da tolerância" e virava barra normal no gráfico.
- Detecção: revisores de corretude e de contrato (P6 §5: `False` bloqueia o relatório).
- Correção: linha inválida não é comparada nem desenhada; vai para a lista de
  pendências com motivo "resultado inválido" e aparece como "INVÁLIDO" na figura.

### Motivo de uma métrica "explicava" a diferença da outra (#22)
- Arquivo: `bench/compare_cost.py` (`explained = within or bool(why)`).
- Categoria: corretude (regra larga demais).
- Defeito: bastava uma regra disparar para a linha inteira contar como explicada.
  Ex.: leituras 3× acima do estimado e gravações abaixo saíam como "páginas
  temporárias descartadas", fora da lista de não explicadas.
- Correção: motivos separados para leituras e gravações; a linha só é explicada se
  cada métrica fora da tolerância tiver o próprio motivo.

### Regra da faixa valia para o SCAN e a de recursão para qualquer recursão (#22)
- Arquivo: `bench/compare_cost.py` (`reasons`).
- Categoria: corretude (regra larga demais).
- Defeito: "distribuição não uniforme" explicava qualquer diferença na faixa, até no
  SCAN (custo `b_r`, que não depende da distribuição); `levels > 0` explicava toda
  recursão como skew, inclusive a esperada com WORK = 16 (o P6 §7 diz "recursão
  inesperada").
- Correção: a regra da faixa só vale em caminho por índice/organização; recursão só
  explica se o operador marcar `skew_fallback` ou `variant` com skew.

### Regra "altura da B+ ≠ esperada" lia chaves que nenhum contrato define (#22)
- Arquivo: `bench/compare_cost.py` (`info['height']`, `info['expected_height']`).
- Categoria: contrato (aderência).
- Defeito: nenhum operador de P4/P5 põe essas chaves em `info`; a regra nunca dispara.
- Correção: não corrigida aqui (depende de P3/P4). Registrada como pendência da #36.
  Enquanto isso, diferenças de B+ vão para "não explicadas" (lado conservador).

### Linha 'ok' sem `io.reads` derrubava a comparação (#22)
- Defeito: `close(None, x)` dava `TypeError`. Correção: vai para pendências como "sem medida".

### Erro de operador aparecia como "N/A" e N/A sumia nas seleções (#23)
- Arquivo: `bench/plots.py`.
- Defeito: `'N/A' if status != 'ok'` juntava `error`/`nondeterministic` com N/A
  legítimo; `select_series` descartava N/A e erro em silêncio (P6 §10).
- Correção: célula com o status (`N/A`, `ERRO`, `INVÁLIDO`) nas duas figuras.

### `areas_for_block` podia zerar áreas ou perder bytes (#6)
- Arquivo: `bench/matrix.py`. Defeito: divisão inteira; com B = 65536 CATALOG = 0.
- Correção: `ValueError` se o bloco não divide a memória da área.

### Testes que não provavam o que diziam (#19, #23, #6, #3)
- `test_each_factor_row_changes_only_its_factor` descartava a política e o teste do
  WORK usava a própria `areas_for_block` como esperado (remover o `work` passava).
- `test_one_command_writes_every_figure` só conferia que o PNG existe: barra com o
  estimado no lugar do medido passava.
- `test_size_checks_use_areas_of_each_block_size` nunca exercitava o WORK escalado.
- **Erro do agente nesta sessão (#3):** `test_signature_detects_swapped_duplicate_with_same_count`
  passava com XOR no lugar da soma, e `test_heap_order_is_not_key_order` aceitava
  uma ordem decrescente (tão agrupada quanto a crescente).
- Correção: testes reescritos com valores literais, comparação de todos os campos
  da linha e métrica de agrupamento.

### Afirmações erradas nos cartões (#3)
- **Erro do agente nesta sessão:** a D-P6-05 dizia que o XOR "não detecta duplicata".
  Com uma duplicata o XOR detecta; ele só ignora multiplicidade par. E, como o
  resultado esperado é um conjunto (PKs únicas), XOR + contagem também seria
  completo. A vantagem real da soma é valer para multiconjuntos. Cartão reescrito.
- D-P6-03 dava valores esperados da Zipf como se fossem da base (real: 6 192 e 441);
  D-P6-04 subestimava a lista (~18 GB com os ponteiros); D-P6-07 citava um teste que
  não confere o CPF. Corrigidos.

### Descartados
- "matplotlib ausente, `test_plots` pulado": falso; matplotlib 3.11 está no `.venv`
  e o teste roda (os pulados são o do Engine real e o do PDF).
- "Fronteira da faixa sem limite de magnitude": é questão de projeto, não bug.
  A regra agora só vale em caminho por índice; o limite de magnitude fica para
  debate com o integrante.

## Revisão independente do índice de cartões (#25, 19/11)

Revisor de código e testes, com contexto limpo, sobre `decision_cards`/`decisions_section`
(`bench/report.py`) e os testes novos. Versão bruta: `ai/P6/raw/report_decisoes_v1.py`.
Cada achado aceito foi reproduzido com um teste que falhou antes da correção
(8 falhas em `tests/test_report.py`).

### Cartão sumia do índice em silêncio (#25)
- **Onde:** `bench/report.py`, `_CARD` e a contagem `^### D-P\d`; glob `P*.md`.
- **Categoria:** corretude (o objetivo da função era justamente "nenhum cartão some").
- **Como foi achado:** revisor; `#### D-P3-01 — T` dava `[]` sem erro, e `p3.md` era ignorado.
- **Teste:** `test_malformed_cards_raise_instead_of_vanishing[####...]`, `test_lowercase_decision_file_is_not_ignored`.

### Status fora do vocabulário contava errado (#25)
- **Onde:** normalização do status (`re.match(r'[\w-]+', ...)`).
- **Categoria:** corretude. `_provisória_` virava o status `_provisória_` (0 provisórios),
  `provisoria` passava, `(12/11) decidida` dava `AttributeError` sem dizer o arquivo;
  "decidida; nada foi revisto" não marcava, mas "não revista" virava "(revista)".
- **Teste:** `test_decision_cards_normalize_status_and_keep_file_order` e os casos de status do parametrizado.

### ID duplicado ou de outra parte era aceito (#25)
- **Categoria:** corretude. O mesmo `D-P3-01` duas vezes gerava duas linhas; `D-P5-01` em `P3.md` passava.
- **Teste:** casos "duplicado" e "outra parte" do parametrizado.

### Citação dentro de nota contava como justificativa (#25)
- **Onde:** `decisions_section` e o teste do capítulo, que usava substring crua.
- **Categoria:** teste fraco. Um blockquote "os cartões D-P4-01 a 03 entram depois" bastava para o cartão ficar "justificado".
- **Teste:** `test_citation_in_a_note_does_not_count_as_justification`; o teste do capítulo passou a ler o índice gerado.

### Descartados
- Cartão-modelo dentro de bloco de código entraria no índice: o efeito é ruidoso (o teste exige citá-lo), não silencioso, e nenhum arquivo de decisões tem esse bloco.
- `## ` dentro de bloco de código trocaria a seção: o capítulo 2 não tem blocos de código.

## Revisão independente do capítulo 2 do relatório (#25, 19/11)

Revisor de fidelidade às fontes, com contexto limpo, sobre `docs/relatorio/02_opcoes_de_projeto.md`.
16 achados, todos conferidos contra a fonte citada e aceitos. Os que são erro de fato:

### CPF sintético "não é válido" (D-P6-07, cartão de 12/11)
- **Onde:** `docs/decisoes/P6.md` (D-P6-07) e a linha do CPF no capítulo 2.
- **Categoria:** afirmação falsa em cartão gerado por IA.
- **Como foi achado:** o revisor calculou os dígitos verificadores; conferido: `00000000191` é válido
  e 499 dos 50 mil CPFs `f"{k:011d}"` passam no teste. A escolha continua de pé (sequencial, sem
  origem em pessoa real, sem efeito em experimento); só o motivo estava errado.
- **Correção:** cartão e capítulo reescritos com o número medido.

### Justificativa dos 4 KB contradizia a D-P6-02 (capítulo 2)
- O texto rejeitava 2 e 8 KB pelo critério de tamanho com áreas fixas em páginas, mas a D-P6-02
  escala as áreas e o critério vale nos três tamanhos. Reescrito: meio-termo scan × acesso pontual,
  página do SO, e o tamanho de bloco medido como fator.

### Outros (precisão e cobertura)
- Política "escolhida por operação pela #16" atribuída à D-P1-08, que fixa LRU geral + MRU no laço interno.
- Função de hash descrita sem o finalizador splitmix64 e sem a preterida `k mod N` (enunciado §3.5.3).
- Motivo do escopo da base atribuído à D-P6-02 (vem da arquitetura §0 / #5); faltava apontar o cap. 3 para campos e chaves.
- Sort-merge sem a escolha concreta (divisão de M, pipeline); hash join sem construtor e `prepartitioned`.
- Linhas sem preterida onde o enunciado já nomeia uma (free list §3.2.1, grupo de campos §3.4.1, hash estático exigido §3.5.1, repartição por operação §2.2.2).
- Detalhes: desempate do INL e teto do BNL (D-P4-01/02), pilha de livres persistida no `close()`, contadores por arquivo, "b_r − 1 leituras", "~2 450 buckets vazios", "várias páginas por bloco" fora do D-P1-06, e "nenhum operador usa mais de M" forte demais.

## Revisão independente da revisão das provisórias (PR #86, 19/11)

Um revisor de fidelidade e consistência (contexto limpo, só leitura) leu o diff
`origin/main...p6/revisao-provisorias`. Os 5 achados foram conferidos e aceitos.

### Capítulo 2 ainda marcava 7 cartões como provisórios (alto)
- `docs/relatorio/02_opcoes_de_projeto.md` linhas 39–42, 69, 90 e 100, e a nota da linha 16.
  O índice gerado já dizia "1 provisório", enquanto a seção anterior mostrava 8 marcações.
- **Causa:** a revisão atualizou os cartões e o índice gerado, mas não procurou o status
  repetido à mão no capítulo. **Correção:** marcação removida (fica só a D-P6-09) e nota reescrita.

### Status "revista com o integrante" exagerava (médio)
- D-P6-03, 04, 06, 07 e 08 foram delegadas em bloco, sem debate. O status passou a ser
  "escolha delegada ao agente sem debate". D-P6-05 e 10 (debatidas, depois delegadas):
  "escolha delegada ao agente após o debate".

### D-P6-01: argumento contra citava só `build_s` (baixo)
- `bench/matrix.py` força `build_r`, `build_s`, `outer_r` e `outer_s`, todos só no par
  `small_large` da configuração a. A regra `auto` do P5 vem do guia; `cbd/exec/` ainda
  não está no `main`. A conclusão não muda. Texto corrigido.

### Plural "1 provisórios" no índice gerado (baixo)
- `bench/report.py`. O teste afirmava o texto errado. Corrigido no `b1a24e0`, com o teste
  conferindo singular e plural.

### Estudo dizia "8 blocos de uma vez" (baixo)
- `docs/estudo/P6.md`: com prefetch 8, um miss traz 9 blocos. Conta igual, texto corrigido.

Conferido pelo revisor, sem problema: formato dos 8 cartões, escolha igual à recomendação
e ao código, "9 páginas, 8 voltas" pelo `_prefetch`, e scans intercalados reproduzidos
(80 leituras; seeks 80 → 6–16). Ele notou que ~1 962/9 é aproximação, não piso.

## Revisão independente do cartão D-P6-11 (PR do plano físico, 19–20/11)

Um revisor de fidelidade (contexto limpo, só leitura) leu o diff `origin/main...p6/5-cartao-plano-fisico`.
Os 6 achados foram conferidos no código e no enunciado e aceitos.

### Faixa em hash descrita como "scan completo com número" (alto)
- Cartão (opção D, "Por que A") e estudo diziam que a linha `select.*.b_hash` em `cr` mostra com
  número que a faixa vira scan. Errado: o contrato do HASH levanta `NotApplicable` e `bench/run.py`
  grava `status='N/A'`, sem contagem (docstring de `select_experiments` já dizia isso).
- **Como aconteceu:** o agente escreveu de memória da teoria (SKS 14.5) sem conferir o contrato.
  O erro também foi dito ao integrante no debate. **Correção:** a linha é a resposta explícita,
  com motivo, à configuração §5.2 1.b "chave do hashing"; o argumento de D foi reescrito.

### Opção C com 19 variantes (médio)
- Sem `cr` somem só `aluno__bt_cr` e `aluno__hs_cr`: 23 − 2 = 21. Corrigido.

### "As configurações b–e exigem o detalhe pela FK" exagerava (médio)
- Pelo §5.1, b e d se cumprem com o mestre pela PK. O que a opção B perde: a e e (exigem heap) e c
  em `curso ⋈ disciplina` e `curso ⋈ aluno` (detalhe pela FK). `aluno ⋈ inscricao` teria c, porque a
  PK de `inscricao` começa por `dre`. Cartão e estudo reescritos.

### Opção C citava o §4.2 (médio)
- O que se perde sem `cr` é o §5.2 1.b e 1.c (faixa em `cr` por organização primária e por
  secundário). Referência passou a citar §5.2.

### Hash primário "evita o particionamento" (baixo)
- Guia P5 §4.3: um lado hash dispensa o particionamento só desse lado (`prepartitioned`); só o par
  `HASH_EQ` dispensa os dois. Corrigido.

### Teste citado sem nome; direção "toda variante é usada" sem teste (baixo)
- Nome: `test_plan_and_catalog_adapter`. A direção plano → matriz foi conferida só por inspeção;
  o cartão diz isso.

Não verificável: as citações de livros (`refs/` não está no repositório). E&N 16.7 trocado por
16.6 (arquivos ordenados) e 16.8 (hashing), a mesma numeração da D-P6-01.


## Revisão do PR #107 (P2, #83) — 26/11

### "allow_prefetch deixou de ser o caminho" (médio, erro do agente)
- Onde: comentário do agente na issue #83, `bench/matrix.py:212-215` e a nota de 26/11 da
  D-P6-10 (PR #104). Diziam que, depois do #97, o prefetch passava a vir só de `bp.seq_scan`
  "e não mais por `allow_prefetch`".
- Errado: `BufferPool._pin` só monta o lote quando há cursor **e**
  `_monotyped.get(fid) == ptype`, que só o `allow_prefetch` preenche. As duas são necessárias.
- **Como foi achado:** ao revisar o PR #107, que chama as duas; conferido em
  `cbd/storage/buffer_pool.py` (`allow_prefetch` e a condição do lote).
- **Como aconteceu:** o agente leu o resumo do revisor do P1 ("o prefetch só acontece dentro do
  cursor") como se o cursor substituísse a declaração, sem abrir o código.
- **Correção:** os três textos corrigidos e um comentário de correção na #83. O capítulo 2
  também passou a descrever a D-P1-12 revista (cursor dono), em vez de `pin(seq=True)`.

## Achado da P4 no PR #108 — 27/11

### `measure` passava `sort_ptrs` ao `cost_fn` (alto)
- Onde: `bench/run.py`, `measure`: `cost_fn(eng, **args)` usava o mesmo dicionário do operador.
- Errado: a arquitetura §7 dá `sort_ptrs` a `select_eq`/`select_range`, mas não a
  `select_eq_cost`/`select_range_cost`. Com os estimadores reais da P4, toda linha
  `select.*_sorted`/`_unsorted` sairia `status=error` (`TypeError`) e não teria medição.
- **Como foi achado:** pela P4 (`ai/P4/PENDENCIAS_EXTERNAS.md`, PR #108), rodando o estimador
  real. Os testes da bancada usavam dublês `cost(eng_, **kwargs)`, que aceitam qualquer
  argumento e por isso escondiam o defeito.
- **Correção:** `OPERATOR_ONLY_ARGS = {'sort_ptrs'}` é filtrado antes do `cost_fn`; teste com dublê
  de assinatura exata (`test_sort_ptrs_goes_to_the_operator_but_not_to_the_cost_function`,
  falha antes da correção). `compare_cost` ganhou o motivo "ponteiros ordenados por bloco" só
  para medido < estimado com `sort_ptrs=True`, porque o estimador assume fetch convencional
  (`test_sorted_pointers_explain_only_reading_less_than_the_estimate`).

## Achados na #114 — 29/11 (autorrevisão, ao fechar o que restava depois do #120)

### Plano físico passava `{'fill': .9}` às B+ primárias (baixo)
- Onde: `bench/build.py`, `physical_plan`: `add(..., Org.BTREE, col, {'fill': .9})`.
- Errado: a B+ da P3 ignora `fill` e faz carga densa (D-P3-11, que preteriu a folga de 90%).
  O parâmetro ficava gravado no `physical_plan_<B>.json` e no catálogo, sugerindo uma
  ocupação de 90% que não existe; o critério 4 da #114 pede para não apresentar o fill 90%
  como implementado. Nenhuma contagem mudava.
- **Como foi achado:** `grep` por `fill` na bancada, ao conferir os critérios da #114.
- **Correção:** as B+ do plano saem sem parâmetro de ocupação, com comentário D-P3-11.

### `load_physical` aceitava `bulk = False` em variante com B+ (médio)
- Onde: `bench/build.py`, `load_physical`.
- Errado: um plano com `bulk = False` numa variante com B+ (primária ou índice) ia a
  `Table.insert` e parava com `NotApplicable` no meio da carga, depois de já ter criado as
  variantes anteriores do plano. O #120 só garantia que o plano gerado não tem esse caso.
- **Como foi achado:** critério 3 da #114; teste escrito antes da correção
  (`test_load_physical_refuses_incremental_btree_before_creating_anything`) falhou com
  `NotApplicable: aluno__bt_dre: tabela com B+ é só leitura depois da carga`.
- **Correção:** o plano inteiro é conferido antes de criar qualquer arquivo; `ValueError`.

## Contagem da suíte inflada no PR #124 — 29/11 (autorrevisão)

### Número de testes relatado com arquivos não versionados (baixo)
- Onde: descrição do PR #124 e `ESTADO.md`/`prompts.md` da #114: "1 158 passaram".
- Errado: a suíte rodou no diretório local, que tem 6 cópias não versionadas de testes da P4
  (`tests/test_access 2.py` etc., duplicatas do Finder). O pytest coletou essas cópias. Na
  árvore versionada são 1 036.
- **Como foi achado:** a mesma suíte numa worktree limpa (#15) deu 1 041 com 5 testes novos;
  `git status --untracked-files=all` mostrou as cópias.
- **Correção:** números corrigidos nos registros; a partir daqui a suíte roda numa worktree
  limpa. A descrição do PR #124 precisa da correção (escrita no GitHub, com o ok do integrante).

## Revisores independentes do teste de integração (#15) — 29/11

Dois revisores (qualidade dos testes; aderência à issue e ao guia), contexto limpo, só leitura.
Registrados antes da correção (AGENTS §8.3).

### "M = 8 de fato" conferia só o metadado (alto) — confirmado por mutação
- Onde: `tests/integration/test_bench_e2e.py`, `assert {r['area_work'] ...} == {'8'}`.
- Errado: `area_work` vem de `base_row(exp)`, isto é, de `exp.areas`, não do buffer aberto.
- **Como foi achado:** revisor de qualidade; mutação em `bench/run.py:buffer_config` forçando
  WORK ≥ 16: os 5 testes passaram (com aluno = 17 blocos o GRACE ainda roda com M = 16).
- **Correção:** o teste registra `bp.capacity(WORK)` do engine realmente aberto para cada
  experimento e confere 8 (16/64/256 no fator WORK).

### "Outra política" conferia só o metadado (alto) — confirmado por mutação
- Onde: `test_reopen_the_base_with_another_policy_without_regenerating`.
- Errado: `row['policy']` vem de `exp.policy`. A mutação "`buffer_config` ignora a política e
  usa LRU" passou em todos os testes; nada prova que o engine reaberto usou MRU.
- **Correção:** caso com efeito observável: BNL com a área DATA menor que a relação interna
  (flooding, P6 §4.4). LRU relê todos os blocos internos a cada bloco externo; MRU reaproveita
  parte deles. O teste cobra `io.reads` de MRU < LRU, os dois `valid`.

### Determinismo comparava só `workload.json` (médio) — confirmado por mutação
- Errado: o checksum de `output_signature` cobre só a chave lógica; a mutação "nome do aluno
  com sufixo `random.random()`" passou. Também não pegaria `hash()` do Python com
  `PYTHONHASHSEED` diferente.
- **Correção:** SHA-256 de todos os registros de todas as tabelas, gerados num subprocesso com
  outro `PYTHONHASHSEED`, igual ao do processo do teste e ao conteúdo do `ref.sqlite` carregado.

### Menores (aderência)
- Tempos inconsistentes no cartão D-P6-14 (17,6 s / ~18 s / +21 s): o teste leva ~21 s, sendo
  17,6 s da matriz e o resto preparação e carga. Unificado.
- Opção B do cartão: "o sort-merge recusa M < 6" é impreciso; quem recusa é o sort-merge que
  ordena os dois lados (`M ≥ 3·ordenações`, `cbd/exec/sort_merge.py`): as 18 N/A medidas são
  todas `sort-both`.
- A #15 pedia B = 2048: superado por D-P1-01 / #115; registrado no cartão.
- README: o bloco novo separava "Para a base final" da frase que o explica; movido.
- `curso` tem 1 registro em 0,01: joins com `curso` são só fumaça; registrado no cartão.
- Descartado: "aluno tem 18 blocos, não 17" — `stats()` real dá 17 blocos de dados (o arquivo
  tem 20 páginas por causa das páginas de cabeçalho e de espaço livre).
- Descartado: assert de `block_size` ser metadado — só existe uma pasta `db_4k`, e o
  `EngineCache` abre o engine pelo `exp.block_size`, então um B diferente falharia ao abrir.

## Testes da manutenção (#17) — 29/11 (autorrevisão, primeira execução)

Três falhas na primeira execução de `tests/test_maintenance.py`, todas no teste escrito pelo
agente e nenhuma em `bench/maintenance.py`:
- **`search` devolve `(Ptr, registro)`, não o registro (baixo, erro do agente).** O teste fazia
  `r[dre]` sobre a tupla e comparava um RID com um inteiro. Correção:
  `[rec[dre] for _, rec in ...]`.
- **`inscricao__heap_mnt` não tem índice (baixo, erro do agente).** O teste exigia `index:dre`
  em todo heap de manutenção. Mas `inscricao.dre` é NOT UNIQUE, então o índice seria B+, e as
  cópias de manutenção não têm B+ (D-P6-12). O teste passou a exigir `{data, index:dre}` só em
  `aluno__heap_mnt`.
- **Seeds diferentes deram o mesmo `occupancy.csv` (médio, premissa errada do agente).** Contar
  blocos e registros não mostra *quais* registros saíram. Em escala 0,002 duas seeds deram as
  mesmas contagens. O teste agora compara os conjuntos de `dre` removidos e inseridos numa cópia
  nova da base: a mesma seed dá os mesmos conjuntos, e outra seed remove outros registros.


## Revisores independentes da manutenção (#17, #18) — 29/11

Foram quatro revisores, com contexto limpo e só leitura, um por foco: corretude, aderência, I/O
e memória, e qualidade dos testes. O revisor de testes fez 25 mutações e 13 sobreviveram. Aqui
ficam os achados de `bench/maintenance.py`; os de `run.py` e da política estão na seção da #18.

### Testes não conferiam o índice nem a intercalação (alto, qualidade dos testes)
- **Mutações que sobreviviam:** `table.delete/insert` trocado por `table.data.delete/insert`,
  com os índices sem manutenção e as linhas `index:*` do CSV erradas; `rng.shuffle` removido;
  `eng.cold()` removido; e o filtro das linhas B+ duplicadas desligado.
- **Correção:** quatro testes novos, um para cada caso. O índice hash em `dre` tem de perder as
  chaves removidas e ganhar as novas. A ordem real das chamadas tem de alternar. Com
  `fraction = 0`, a janela medida tem 0 leituras. O par (variante, estrutura) não pode repetir.
  As quatro mutações agora derrubam a suíte, conferido uma a uma.

### I/O da carga repetido em cada linha de estrutura (baixo, I/O)
- **Errado:** `io.reads`/`io.writes` da carga inteira saíam na linha `data` e na de cada índice.
  Uma soma da coluna contaria a mesma carga várias vezes.
- **Correção:** o I/O sai só na linha `data`, e o teste confere que as outras linhas vêm vazias.

### PK (dre, turma) repetida nas inscrições novas (médio, corretude)
- **Errado:** a docstring dizia que a repetição tinha "chance desprezível". Pela densidade da
  matriz aluno × turma, seriam ~50 PKs repetidas em escala 1 e metade das inserções em 0,002.
- **Correção:** a turma é sorteada até a PK não existir na base nem entre as novas, com até 100
  tentativas por aluno; se todas repetem, sorteia outro aluno. O teste usa 3 alunos e 2 turmas,
  um caso que repetia antes da correção. O `occupancy.csv` de escala 1 não mudou.

### Limitação declarada (aderência)
- A §6.1.1 pede "antes e depois" de cada estrutura auxiliar. As B+ (primárias e secundárias) só
  têm o "depois da carga", porque são só leitura (D-P3-01, #116). Isso já estava na D-P6-12 e
  agora também vai para o capítulo de resultados.

## Revisores independentes do orquestrador e da política (#18) — 29/11

Foram quatro revisores com contexto limpo e só leitura (corretude, aderência, I/O e memória,
qualidade dos testes), sobre `bench/matrix.py`, `bench/run.py`, `bench/policy.py` e
`bench/maintenance.py`. Cada achado confirmado foi reproduzido com teste antes da correção, e
cada mutação que sobrevivia foi conferida de novo depois. Os achados da manutenção estão na seção
anterior.

### Saída malformada abortava a rodada com `PinLeak` (alto, corretude)
- **Errado:** quando a exceção nasce no consumidor (`output_signature`) e não no operador, o
  gerador fica suspenso e segura os pins do `with bp.page(...)`. O `_check_pins` rodava com o
  gerador vivo e levantava `PinLeak`, em vez de gravar a linha `error`.
- **Correção:** `measure` guarda o iterador e o fecha num `finally` antes de conferir os pins.
  Teste: `test_malformed_output_becomes_error_row_not_pinleak`.

### `--resume` reaproveitava linhas medidas com outra configuração (médio, achado por 2 revisores)
- **Errado:** o `--resume` só conferia o `dataset` (hash do `workload.json`). Depois de regravar
  `policy_choice.json`, um experimento já estável ficava com as linhas LRU, e um no meio das
  repetições misturava LRU com MRU e virava `nondeterministic` sem ser bug.
- **Correção:** `config_mismatch` compara política, áreas, toss, prefetch e bloco de cada linha
  antiga com o `Experiment` atual e recusa o `--resume`. Teste:
  `test_resume_refuses_rows_measured_with_another_configuration` (4 configurações).
- **Efeito colateral:** `test_resume_retries_error_but_not_na` gravava uma linha `error` sem as
  colunas de configuração, coisa que o orquestrador real nunca faz (toda linha sai de
  `base_row`). O dublê foi corrigido para gravar como `measure` grava; a checagem não mudou.

### Matriz rodava toda em LRU sem aviso quando faltava a escolha de política (médio, 2 revisores)
- **Errado:** sem `bench/policy_choice.json`, ou com um arquivo medido em outra base, a matriz
  inteira saía em LRU, inclusive o BNL.
- **Correção:** `bench.run` recusa uma rodada da matriz sem a escolha medida na mesma base. O
  `--default-policy` existe só para bases de desenvolvimento. Teste:
  `test_run_refuses_a_matrix_without_the_policy_measured_on_this_base`.

### `--resume` sem `--output` recomeçava do zero depois da meia-noite (baixo, corretude)
- **Correção:** `--resume` exige `--output`.

### Desempate do interno no flooding oposto ao da P4 (baixo, 2 revisores)
- **Errado:** com `b_r = b_s`, o `max` escolhia `r` como interno; a P4 usa `r` como externo.
- **Correção:** o interno é `s` se `b_r <= b_s`. Teste: `test_flood_inner_follows_the_operator_on_a_tie`.

### Um tempo fora da curva prendia o experimento em 10 repetições (médio, autorrevisão)
- **Como foi achado:** no experimento de política em escala 1, 6 das 22 linhas foram a 10
  repetições com contadores idênticos. A causa foi um tempo 10% acima dos outros enquanto outro
  processo rodava. Como `max/min` sobre todas as repetições nunca volta a cair, o experimento
  ficava preso. O revisor de testes confirmou que nenhum teste fixava a janela.
- **Correção:** D-P6-16 (provisória). O tempo é conferido nas 3 últimas repetições, e os
  contadores continuam conferidos em todas. Testes: `test_stability_window_is_the_last_three_repetitions`
  e `test_spread_of_exactly_five_percent_is_not_stable`.

### Testes fracos da política e do resumo (qualidade dos testes)
- **Mutações que sobreviviam e agora morrem:**
  - soma por chave sobrescrita (`total[0] = reads`);
  - seeks decidindo antes das leituras;
  - flood somado em `totals`;
  - `FLOOD_MARGIN` comparado com a própria constante;
  - linhas de fator com a política forçada em LRU (`test_matrix.py:218` era tautológico);
  - `summarize` misturando tentativas;
  - média em vez de mediana.
- **Testes novos:** em `tests/test_policy.py` e no fim de `tests/test_run.py`.

### Pontos de aderência levados ao relatório (sem mudança de código)
- **Nested-loop nas configs b–e.** Nessas configs o nested-loop da P4 é o **indexado** (INL),
  porque um lado tem caminho de busca (D-P4-01). O enunciado lista "nested-loop em blocos".
  O BNL é medido na config a (e no flooding), e o relatório declara a substituição e o motivo.
- **Seletividade real fora do estimador.** O guia P6 §4.3 citava `info={"sel": ...}` no custo,
  mas a arquitetura §7 tira o `info` das `*_cost`. Vale a arquitetura: a faixa em `cr` usa a
  estimativa por min/max, e a diferença tem motivo no `compare_cost`.
- **Política da igualdade.** A política de `select.index` é escolhida com a faixa de 50% e
  aplicada também à igualdade UNIQUE. O relatório não diz que ela foi medida na igualdade.
- **Média das 20 igualdades.** Sai das tabelas do relatório (`bench/report.py`) e das figuras,
  não do `summary.csv`.
- **Gravações de operador.** Só as de despejo (eviction) contam. Os temporários de sort e hash
  usam `drop`, que não grava.

### Descartados
- Nenhum.

## Estimado × medido da rodada final (#21) — 29/11 (autorrevisão)

A rodada final (escala 1) deixou 31 diferenças fora da tolerância sem motivo. Nenhuma era defeito
de operador; faltavam três regras no `compare_cost`, conferidas nos contadores do buffer antes de
virarem regra:
- **INL (8 linhas, alto):** a regra de reaproveitamento olhava só os hits da área DATA. No INL os
  hits estão em INDEX (`b_s_btree`: 99 987 hits em INDEX, 1 561 em DATA): a raiz e o nível
  interno da B+ ficam no buffer, e cada busca lê só a folha. A estimativa da P4 não assume reuso
  (`1664 + 50000 × 3`). A taxa agora usa todos os pedidos (`bp.hits / bp.requests`).
- **Sort-merge e hash join sobre arquivo hash (5 linhas, médio):** a regra de "temporárias
  descartadas" explicava só as gravações. A página temporária que fica no buffer também não é
  relida. No hash join `c_hash`, a falta de leituras é igual à de gravações (1 366 = 1 366). As
  leituras ficam explicadas só quando a falta delas não passa da falta de gravações (teste
  `test_temp_pages_kept_explain_reads_only_up_to_the_writes_saved`, com o caso que não explica).
- **Igualdade UNIQUE pelo scan (20 linhas, baixo):** a estimativa é a média b/2 (o scan para no
  registro achado). Cada DRE lê até onde o registro está (45 a 1 655 blocos). A média das 20
  é 877,75 contra 832 estimados, dentro da tolerância.

Depois das três regras: 235 comparados, 0 pendências. Os testes antigos de "regra não explica
demais" continuam passando.

## Montagem do relatório (#26) — 29/11 (autorrevisão)

### Caractere de controle no capítulo 2 quebrava o PDF (médio, pré-existente)
- **Onde:** `docs/relatorio/02_opcoes_de_projeto.md`, linha da função de hash (PR #41, P2).
  Um `\bmod` escrito por uma string Python virou o byte 0x08 (backspace) seguido de `mod`.
- **Como foi achado:** o `tectonic` parou com "Text line contains an invalid character" ao
  montar o PDF.
- **Correção:** `\bmod` restaurado. Nenhum outro caractere de controle em `docs/`
  (procura por `[\x00-\x08\x0b\x0c\x0e-\x1f]`).

### Símbolos sumiam do PDF em silêncio (baixo)
- **Errado:** ≤, ≥, ≈ e ⋈ não existem na fonte Latin Modern. O LaTeX só avisa e deixa o
  espaço em branco.
- **Correção:** `docs/relatorio/unicode.tex` mapeia cada um para o símbolo do LaTeX
  (`newunicodechar`), incluído pelo `build_pdf`. A montagem termina com 0 avisos de
  caractere faltando.
- **Erro do agente no caminho:** a primeira tentativa trocou ≈ por `$\approx$` no texto. Onde
  vinha colado num número (`$\approx$1 997`), o pandoc não reconhece math e imprimiu o código.
  Voltou para ≈, que agora é mapeado.

### Gerador de resultados: empates e ordem dos níveis (baixo)
- **Errado:** em empate, só o primeiro algoritmo saía em negrito e como "vencedor". Em menor ⋈
  menor isso escolhia o nested-loop por ordem de coluna. O fator toss listava "on" antes de
  "off".
- **Correção:** todos os empatados vão em negrito e a tabela de vencedores diz "empate: …"
  (`test_tied_algorithms_are_all_marked_as_winners`); o nível-base vem primeiro.

### Afirmações do capítulo de resultados conferidas contra as tabelas
Na primeira redação, três afirmações não batiam com as tabelas:
- o BNL ficava "uma ordem de grandeza" acima do hash join, mas são ~6×;
- o bucket-join aparecia como "melhor resultado da combinação", mas o menor é o sort-merge em
  c B+–B+;
- o INL "empatava" com o sort-merge em c B+–B+, mas fica a 13 blocos.

As três foram corrigidas antes do PR.

## Revisão das decisões provisórias com o integrante — 29/11

### D-P6-17 citava "volumes do enunciado" (médio, erro do agente)
- **Errado:** o cartão, o capítulo 2, o `ESTADO.md` e o estudo diziam que a escala 1 são "os
  volumes do enunciado". A proposta (§6.4) deixa os volumes a critério do grupo. O que ela pede
  é que as tabelas pequenas caibam inteiras na área de buffer reservada e as grandes não
  (§5.1.2, §6.2).
- **Como foi achado:** o integrante pediu que a D-P6-17 seguisse "explicitamente o que é pedido
  na proposta". Ao reler a proposta para isso, o agente viu que a afirmação não tinha base.
- **Correção:** o cartão foi reescrito em torno do critério da proposta, com a correção
  registrada no próprio cartão. Capítulo 2, `ESTADO.md` e estudo também foram corrigidos, e
  nenhum número mudou.


## Revisão do PR #133 (política × teoria) — 29/11

### Nested-loop indexado explicado pela raiz da árvore (médio, erro do agente)
- **Errado:** o capítulo 5 e o estudo diziam que, no nested-loop indexado, o LRU ganha porque
  "guarda os níveis de cima da árvore", e a seção nova dizia que os dados confirmam isso. A
  coluna de hits por área, adicionada no mesmo PR, mostra hits em INDEX iguais nas duas
  políticas (99 987). A diferença está em DATA (LRU 1 561, MRU 172).
- **Como foi achado:** revisão do PR antes do merge, cruzando o texto com `results/policy/choice.csv`.
  É o mesmo argumento que o texto usa para a seleção por índice, só que aplicado ao contrário.
- **Correção:** capítulo 5, estudo e cartão D-P6-15 passam a atribuir o ganho do LRU à
  localidade temporal nos blocos de dados do interno. Nenhum número mudou.
- **Também no PR:** duas cópias duplicadas (`docs/decisoes/P4 2.md`, `docs/estudo/P4 2.md`)
  tinham entrado no commit e foram removidas.

## Conferência do relatório contra a rodada final de 30/11 — 01/12

O integrante pediu para conferir se o relatório está condizente com os dados. Os CSVs derivados
(`summary.csv`, `compare_cost.csv`), as partes geradas e as figuras saem da rodada sem diferença.
O texto escrito à mão tinha os problemas abaixo, todos do agente, achados cruzando cada frase com
`results/summary.csv`, `results/policy/choice.csv` e `results/occupancy.csv`.

### Conclusão dizia que "nas buscas por índice ganha o LRU" (médio, erro do agente)
- **Onde:** `docs/relatorio/06_conclusao.md`, item 4, e a recomendação "LRU nos índices" para
  faixas de ~1%.
- **Errado:** na seleção por índice a regra escolheu MRU (25 304 × 25 779 leituras somadas), com
  hits em INDEX iguais nas duas políticas (562). O LRU só ganha no nested-loop indexado, e pelos
  blocos de dados do interno (1 561 × 172 hits em DATA), como o próprio capítulo 5 diz desde a
  revisão do PR #133. A conclusão ficou com o argumento antigo.
- **Correção:** item 4 e recomendação reescritos; nenhum número muda.

### `c_hash` descrito como prepartitioned (baixo, erro do agente)
- **Onde:** `docs/relatorio/05_resultados.md`, maior ⋈ maior, item "Um lado em hash".
- **Errado:** o texto punha "c com hash de parâmetros diferentes" junto dos casos em que o hash
  join usa o arquivo já particionado. Em `join.large_large.c_hash.hash_join` a variante medida é
  `grace` (16 734): com N ou seed diferentes os buckets não se correspondem. Ele ainda ganha
  (sort-merge 26 767, INL 52 549).
- **Correção:** `c_hash` separado em frase própria.

### Ocupação generalizada a partir de um caso (baixo, erro do agente)
- **Onde:** `docs/relatorio/05_resultados.md`, "Ocupação e manutenção".
- **Errado:** "o heap não cresce" (o de `inscricao` foi de 3 451 para 3 452 blocos) e "o hash
  cresce em blocos de overflow" (só o de `inscricao`, 39 → 96 blocos de overflow; o de `aluno`
  por `dre` ficou em 2 085 blocos e 0 de overflow).
- **Correção:** texto diz o que acontece em cada tabela e por quê (chave UNIQUE com folga de
  ~20% nos buckets × chave NOT UNIQUE, com as ~10 inscrições de um aluno no mesmo bucket).
  O mesmo erro estava em `docs/estudo/P6.md` (que ainda dizia `inscricao` "em 3 451" depois da
  manutenção) e foi corrigido lá.

### INL em `c_hash_eq` (menor ⋈ maior) sem comentário (baixo, omissão)
- **Onde:** `docs/relatorio/05_resultados.md`, menor ⋈ maior.
- **Faltava:** o nested-loop indexado lê 27 832 blocos, 16× o hash join (1 668). É o custo que a
  D-P6-01 aceitou (o lado grande fica com o N pequeno de `curso` e cadeias longas, que não servem
  para busca pontual), mas o texto não o mostrava.
- **Correção:** frase nova citando a D-P6-01.

### PDF atrás das fontes (baixo)
- **Errado:** `relatorio.pdf` foi gerado no `94193d6`; o #138 acrescentou depois a linha da
  D-P1-13 ao capítulo 2 e ao índice de cartões.
- **Correção:** PDF regenerado com `python -m bench.report --pdf`.

### Revisão do PR #140 (P2): "o índice cabe inteiro na área INDEX" (baixo, erro do agente)
- **Onde:** `docs/relatorio/05_resultados.md` (seleção por índice), cartão D-P6-15 em
  `docs/decisoes/P6.md`, `docs/estudo/P6.md` e a evidência da linha de faixas ~1% em
  `docs/relatorio/06_conclusao.md`.
- **Errado:** na seleção por faixa de 50% o índice secundário em `cr` tem 66 leituras em INDEX
  com as duas políticas (`results/policy/summary.csv`), mais que as 64 páginas da área: não cabe
  inteiro. Os hits empatam porque a árvore é descida uma vez e as folhas e listas de RIDs são
  lidas em ordem, sem volta. No INL a frase valia (13 leituras em INDEX). A conclusão citava a
  tabela de política como evidência da faixa de 1%, mas a política foi medida só com 50%.
- **Como foi achado:** revisão do PR #140 pelo P2, cruzando `bp.INDEX.misses` com `area_index`.
- **Correção:** o motivo do empate reescrito nos três textos; a linha de 1% passa a citar só a
  faixa de 1% (4 blocos de índice lidos). Nenhum número muda.

### Revisão do PR #140 (P2), segunda rodada: sobras do texto (baixo)
- **Como foi achado:** releitura do relatório inteiro pelo P2 contra `gerado/resultados.md` da
  rodada final.
- **Introdução:** ainda tinha o aviso "A preencher (#26): resumo das conclusões". Trocado pelo
  resumo das conclusões.
- **Conclusão, item 6:** "as fórmulas acertam a ordem de grandeza" é falso para o nested-loop
  indexado: `join.small_large.b_r_btree.nl_join` mede 1 667 contra 101 665 estimados (a B+ de
  `curso` fica no buffer). Agora diz "a maioria das linhas" (170 de 235), lista o teto do INL
  (D-P4-08) e a posição do registro entre os motivos e dá o caso extremo.
- **Resultados, maior ⋈ maior:** o parêntese "b e d com o detalhe em B+" deixava de fora o
  `b_r_btree`, em que o sort-merge também vence (12 005).
- **Recomendações:** o B+–B+ (5 598, menor custo da combinação) vinha depois do bucket-join
  (6 241). Ordem invertida.
- **Entrega:** `relatorio.pdf` passa a ser gerado na raiz do repositório, onde o professor abre.
