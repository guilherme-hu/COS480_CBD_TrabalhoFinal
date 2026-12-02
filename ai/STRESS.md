# Testes de estresse do sistema — consolidado (issue #70)

Consolidado pela P1 (guia P1 §6) em 29/11 e atualizado em 30/11, a partir dos `ai/Px/stress.md` de cada parte
e de uma rodada nova de `pytest -m stress` no `main` (`1f5a661`, depois do #134, #136 e #137). Atende ao enunciado §7.2.3.c (bateria de testes, incluindo
estresse) e §7.2.3.d (o código refatorado supera o ingênuo gerado pela IA).

Os detalhes de cada estresse (cenário, oráculo, mutantes) ficam no `stress.md` da parte. Este arquivo só
reúne o que roda, o resultado e a comparação ingênuo × refatorado.

## 1. Rodada de 30/11

```bash
.venv/bin/python -m pytest -m stress -q -rA --durations=0
```

**67 passaram, 0 pulados, 0 falhas, em 9 min 54 s** (Linux, Python 3.11 da `.venv`). A rodada de 29/11 no
`6830d68` deu o mesmo resultado (67 passaram, em 10 min 57 s), com 1 pulado fora do estresse (`tests/test_plots.py`,
sem `matplotlib` na `.venv` antiga).

| Alvo (guia P1 §6) | Arquivo | Testes | Tempo | Cenário e oráculo |
| :--- | :--- | ---: | ---: | :--- |
| Buffer (P1) | `tests/stress/test_buffer_stress.py` | 3 | 37 s | 1 000 000 de operações em 3 frames e 10 000 blocos, LRU e MRU, contra um `dict`; 200 000 operações com 2 cursores e pins avulsos; ingênuo × refatorado |
| Heap e hash (P2) | `tests/stress/test_p2_stress.py` | 46 | 529 s | 100 000 inserts e deletes contra um `dict`; 36 combinações de organização × política × toss × B; skew total; Table com índices; ingênuo × refatorado |
| Hash na escala 1 (P2) | `tests/test_hash_file.py` | 1 | 11 s | `inscricao.dre` com o volume da base final |
| B+ (P3) | `tests/test_btree_validation.py`, `tests/test_btree_build.py` | 5 | 8 s | carga em massa de 12 000 registros em 3 perfis (UNIQUE, NOT UNIQUE com 5 000 chaves iguais, secundária), auditoria de invariantes e reabertura; bruto v2 × atual |
| Sort e BNL (P4) | `tests/stress/test_p4_stress.py` | 7 | 6 s | M = 3, tabelas de 150 blocos (50 × M), skew total, SQLite; 2 testes com a pilha física |
| Joins (P5) | `tests/integration/test_p5_joins.py` | 1 | 1 s | skew total, as duas tabelas com ≥ 50 × M blocos, SQLite por multiconjunto, 0 pins e 0 temporários órfãos |
| Orquestrador (P6) | `tests/stress/test_p6_stress.py` | 4 | < 1 s | 300 experimentos com dublês e falhas sorteadas (exceções, saídas malformadas, resultados errados, contagens não determinísticas); bruto × atual |

Todos conferem `bp.pinned() == 0` ao fim (fixture `eng` ou verificação explícita no teste).

## 2. Estresse de sistema: a rodada final (D-P1-13)

O guia P1 §6 pede um estresse com **a base completa, todas as configurações e 1 repetição**, sem exceção,
com `pinned() == 0` e resultados iguais ao SQLite. Por decisão da P1 (D-P1-13, `docs/decisoes/P1.md`),
a evidência é a **rodada final da bancada** (D-P6-17), e não um teste do `pytest`. **Ele não roda com
`pytest -m stress`.**

Comandos (de `docs/relatorio/05_resultados.md`):

```bash
python -m bench.build --scale 1 --output data/final --physical
python -m bench.run --data data/final --output results/raw/final.csv
```

| Verificação | Resultado em `results/raw/final.csv` |
| :--- | :--- |
| Base | escala 1, um único `dataset` (`674aab6dbbe4`) |
| Experimentos e medições | 237 experimentos, 879 linhas (429 seleções, 450 joins) |
| Nenhuma exceção | 0 linhas `error` |
| Resultados iguais ao SQLite | 877 linhas `ok`, todas com `valid = True` (235 experimentos) |
| Não aplicáveis | 2 `N/A`: faixa em `aluno.cr` com hash primário (`hash não fornece busca por faixa`), seletividades 1% e 50% |
| `pinned() == 0` | o `bench/run.py` levanta `PinLeak` ao fim de qualquer execução com página fixada; a rodada terminou sem `PinLeak` |

**Rodada usada:** a refeita pela P6 em 30/11 (PR #137, mesclado em `1f5a661`), no `main` `8a8666e`, depois
do #134 (P2: catálogo e heap) e do #136 (P4: seleções, INL e funções de custo). A primeira rodada (29/11,
`5ce0e7f`) tinha 891 linhas; a diferença é só o número de repetições do tempo (D-P6-16). Nas contagens de
blocos, mudaram 2 medições (`c_secondary_on_btree_sorted`, que passou a ordenar os ponteiros com o RID
físico da B+, D-P4-06: 22 661 → 1 726 leituras na faixa de 50%) e 44 estimativas, todas do #136.

**Validade:** depois da base da rodada (`8a8666e`), o único arquivo de `cbd/` ou `bench/` que mudou é
`bench/compare_cost.py` (regra do teto do INL com interno em hash, D-P4-08), que só compara estimado com
medido depois da rodada e não toca o caminho de medição: `git log 8a8666e..1f5a661 -- cbd/ bench/` mostra
só o `94193d6`. Se `cbd/` ou o caminho de medição de `bench/` mudar, a rodada precisa ser refeita.

## 3. Ingênuo × refatorado, por parte

Cada linha compara o mesmo estresse rodado no código bruto da IA (em `ai/Px/raw/`, nunca editado) e no
código atual. Em P1, P2 e P4 a linha é a comparação principal entre outras; ver o `stress.md` da parte.

| Parte | Componente e teste | Versão ingênua ou bruta | Refatorada | O que mudou |
| :--- | :--- | :--- | :--- | :--- |
| P1 | Prefetch num scan de 20 blocos, `prefetch = 4`, LRU, DATA = 3 (`test_naive_vs_refactored_stress`) | `raw/buffer_pool_v1_ce1221b.py`: **85 leituras** (o prefetch expulsava o que acabara de trazer) | **20 leituras** | Pré-lidas fixadas pelo cursor dono (D-P1-12) |
| P1 | `mark_dirty()` + `unpin()` + expulsão, 1 000 000 de operações | `raw/buffer_pool_inicial.py`: perde **100%** dessas escritas | 100% dos blocos iguais ao oráculo | `unpin` faz OU lógico do `dirty` (D-P1-10) |
| P2 | Hash: abrir o arquivo com cache frio, 3 000 registros (`test_naive_hash_versus_refactored`) | `raw/hash_file_naive_v1.py`: **127 leituras** (scan inteiro para recontar) | **1 leitura** (a meta) | Contagens guardadas na meta (D-P2-17) |
| P2 | Hash: `stats()` | faltam `blocks`, `buckets`, `meta_blocks`, `records` (quebraria P4 e P6) | todas as chaves da arquitetura §6.3 | Contrato da arquitetura |
| P2 | Hash: estresse funcional, 20 000 operações | passa (o overflow é percorrido) | passa | Nenhuma diferença de comportamento; o ganho é de contrato e custo |
| P3 | B+: abertura incompatível seguida de reabertura, 100 ciclos, 3 000 registros (`test_raw_v2_vs_current_rejected_open_stress`) | `raw/btree_*_v2.py`: **0 de 100** ciclos (fecha o `fid` do objeto válido) | **100 de 100** | Ganho de corretude, não de I/O |
| P4 | BNL `curso ⋈ disciplina`, M = 3, 150 + 150 blocos | `raw/nested_loop_unbounded_baseline.py`: retém **450 registros** (150 × o lote; estoura a página WORK), 300 leituras | lote de 3 a 4 registros, **22 650 leituras** = 150 + 150 × 150 | Respeita M; paga o custo de livro (SKS §15.5) |
| P4 | BNL com 501 registros em 62 blocos, M = 64 (`test_p4_historical_bnl_extra_pass`) | `raw/nested_loop_v1.py`: **2 passadas** (64 leituras), teto arredondado para baixo | **1 passada** (63 leituras) | Teto inteiro por registros |
| P5 | Hash join, skew total, M = 3, ≥ 50 × M (`test_skew_50_times_work_against_sqlite`) | `raw/hash_join_ingenuo.py`: retém **400 registros** do construtor, 700 leituras | GRACE com teto de 1 registro por lote: 14 515 leituras e 1 714 gravações | Respeita M; mais I/O é o preço da memória limitada |
| P6 | Orquestrador, 300 experimentos com falhas injetadas, seeds 1–3 (`test_naive_round_aborts_and_misses_wrong_results`) | `raw/run_v1.py`: aborta no experimento 3 a 9; mede **2 a 8 de 300**; detecta 0 resultados errados | mede **300 de 300**; detecta 100% dos inválidos e não determinísticos; 0 pins | Caminho `error`, validação contra SQLite e repetições |

**Como ler as linhas de P4 e P5.** A versão ingênua faz **menos** I/O porque guarda a tabela inteira em
memória Python, fora da área WORK (regra 6 do `AGENTS.md`). O refatorado supera o ingênuo em
**corretude do modelo de custo**: o I/O medido é o que a fórmula de livro prevê para M páginas. A
ingênua "ganha" violando o orçamento de memória que o enunciado impõe.

## 4. O que este estresse não cobre

- **Estresse de sistema por `pytest`:** ver §2 e D-P1-13.
- **B+ dinâmica (P3):** a árvore só é construída por carga em massa, sem inserts e deletes depois, por
  decisão de escopo do grupo. O critério antigo do guia (100 mil inserts e deletes, versão sem merge) não
  se aplica. Ver `ai/P3/stress.md`, "Limites".
- **Memória Python:** nenhum estresse mede o pico de memória do processo. P4 e P5 medem registros retidos
  por lote (instrumentação nos testes), não bytes.
- **Tempo:** os tempos da §1 são da duração dos testes, não do desempenho comparado. O indicador do
  trabalho é a contagem de blocos.
- **Áreas pequenas fora da condição T0 do prefetch (P1):** o `BufferFullError` nesse caso é esperado e
  documentado na D-P1-12.
