# Estresse — P4

## Reprodução

Na raiz do repositório, execute `python -m pytest -q -s -m stress`.
No Windows, a execução desta sessão usou `PYTHONUTF8=1`, redirecionamento
da entrada padrão e um `--basetemp` novo dentro de `.pytest_cache`.

## Validação física de 26/11/2026

Base `origin/main` `3d0eb70`, com P1/P2 reais. O cenário de 150 blocos por
tabela foi recalibrado usando `RecordCodec` e `SlottedPage` reais, pois o
estimador anterior da bancada ainda refletia o layout antigo. Em 2.048
bytes, o cabeçalho real ocupa dez bytes e o slot ocupa quatro. Após o
carregamento, as duas tabelas têm 600 registros e 150 blocos físicos. O
SQLite devolveu 600 tuplas, com assinatura `(600, 11038302970453882392)`.
O hash de referência também mudou na P2 desde a rodada histórica.

| Cenário | Trabalho lógico observado | Estimado, leituras/gravações | Medido a frio, leituras/gravações |
| :--- | :--- | :--- | :--- |
| Controle ingênuo, `M = 3` | 600 registros externos retidos, 300.000 bytes úteis mais slots, uma varredura interna. | 300 / 0 | 300 / 0 |
| BNL histórico, `M = 3` | Quatro cursos por lote, 2.000 bytes incluindo slots, 150 varreduras. | 22.650 / 0 | 22.650 / 0 |
| BNL revisado, `M = 3` | Quatro cursos por lote, 2.000 bytes incluindo slots, 150 varreduras. | 22.650 / 0 | 22.650 / 0 |
| Sort externo, `M = 3` | 75 runs, seis fusões, SQLite igual e zero pins ao final. | 1.050 / 900 | 1.050 / 900 |

Todos os BNLs preservaram as tuplas e a multiplicidade. Nas versões em
blocos, a única página reservada ao lote comporta 2.038 bytes antes dos
slots. O ingênuo reteve 150 vezes esse lote e ficou fora do orçamento WORK.
Com cinco frames DATA, outro BNL controlado repetiu a mesma varredura e
mediu **21 leituras com LRU e 17 com MRU**, ante 21 estimadas sem reuso.
No INL com índice hash secundário, o reuso entre duas consultas iguais
reduziu de cinco leituras previstas para três medidas. As correções do
arredondamento histórico também passaram no cenário lógico de 501 registros.

Todos os **sete testes de estresse da P4 passaram**, incluindo dois físicos.
Em uma execução diagnóstica a frio, os tempos dos três BNLs foram 0,032 s,
1,376 s e 1,408 s na ordem da tabela. As contagens são o indicador primário.
Para os casos ainda bloqueados, veja [pendências externas](PENDENCIAS_EXTERNAS.md).

## B+ real e matriz completa, 29/11/2026

Seleções a frio com a B+ do P3 (3.000 alunos, B=2048, área DATA de 128):

| Caso | Antes | Depois | Medido |
| :--- | ---: | ---: | ---: |
| `dre` igualdade, B+ primária | 2 | 2 | 2 |
| `dre` igualdade, B+ secundária | 3 | 4 | 4 |
| `cr` faixa 50%, heap + B+ secundária | 1.509,5 | 869,5 | 844 (262 com `sort_ptrs`) |
| `cr` faixa 50%, B+ em `dre` + B+ secundária | 3.009,5 | 869,5 | 833 (antes 833 com `sort_ptrs`; agora 261) |

Matriz `bench.run --only all --default-policy` na base `scale=0.002` com
carga física: 149 experimentos da P4 (seleções e nested-loop em a–e), 800
execuções válidas contra o SQLite. Antes de D-P4-08, 16 INL ficavam fora de
±15% (por exemplo 2.007 estimados contra 12 medidos); depois, nenhum, e nenhum
INL lê mais que o estimado. Contraexemplos do revisor para o teto do INL
(B+ NOT UNIQUE e hash de buckets desiguais, DATA de 3 a 128) estão em
`test_inl_cost_is_an_upper_bound`.

## Validação do fechamento em 30/11/2026

| Caso físico a frio | Estimativa de leituras | Leituras medidas | Condição |
| :--- | ---: | ---: | :--- |
| INL com B+ primária em chave concentrada | 129 antes, 253 depois | 253 | 2.999 linhas de 3.000 na chave externa, DATA de 3 e 512 |
| INL com hash secundário após mutações | Teto físico por área | 42 | Quatro buscas da chave repetida, 120 resultados por busca, DATA de 3 e catálogo defasado |
| Faixa de 50%, B+ secundária sobre heap | 869,5 | 844 LRU, 760 MRU | DATA de 128, sem ordenar RIDs |
| Faixa de 50%, B+ secundária sobre B+ primária | 869,5 | 833 LRU, 767 MRU | DATA de 128, sem ordenar RIDs |

Com DATA de 3, os quatro cenários da faixa de 50% (heap/B+ × LRU/MRU)
leram de 1.428 a 1.452 páginas DATA sem ordenar e de 249 a 250 com
`sort_ptrs`. São 1.522 registros em arquivos de 250 páginas. O teste
mede DATA à parte para distinguir fetches dos acessos ao índice.

O diagnóstico de integração com a matriz atual fez uma execução por
experimento da P4 em escala 0,002 e B = 4.096, com a configuração de
políticas da bancada. Foram 137 casos válidos contra SQLite e dois
N/A esperados de faixa por hash primário. Nenhum dos 36 INL leu mais
que o teto ou ficou fora de 15% nesse cenário. Os totais históricos de
repetições de 29/11 divergem entre os registros. A rodada de 30/11 é a
referência desta revisão. A escala completa deve ser medida pela P6.

Na base pequena, a faixa de 1% retornou 1 aluno e a de 50% retornou 50.
As leituras abaixo usam LRU na varredura e MRU nos caminhos por índice.

| Caminho da faixa em cr | 1% estimadas / medidas | 50% estimadas / medidas |
| :--- | ---: | ---: |
| Varredura heap | 4 / 4 | 4 / 4 |
| B+ primária | 2 / 2 | 4 / 2 |
| B+ secundária sobre heap, sem ordenar | 2,10 / 3 | 5,56 / 6 |
| B+ secundária sobre heap, com RIDs ordenados | 2,10 / 3 | 5,56 / 6 |
| Hash primário | N/A | N/A |

O volume de quatro blocos do heap cabe em DATA. Ordenar os RIDs
conserva a contagem nesse caso, e os ganhos com pressão de memória
aparecem no teste de 250 páginas.

Em arquivos maiores que DATA, o teto pode ficar bem acima do medido.
A revisão independente observou 250.007 estimadas e 257 medidas na
B+ primária para um heap externo de 1.000 chaves distintas sem índice
UNIQUE. Essas chaves eram distintas na carga, mas o heap permite
mutações e não garante unicidade. A P4 preserva o teto usado pelo P2.

## Registro histórico de 18/11/2026

As dimensões, assinaturas e observações desta seção são da versão anterior
à integração da P2. A rodada de 26/11 acima é a referência física.

`tests/stress/test_p4_stress.py` usa `random.Random(48064)`, `M = 3` e
blocos de 2.048 bytes (2.020 úteis antes dos slots). As duas tabelas têm
150 páginas previstas, 50 vezes `M`. São 450 cursos com PK distinta e
600 disciplinas cuja FK aponta para um único curso. O tamanho dos
registros foi montado para comportar três cursos ou quatro disciplinas
por página. O SQLite verifica as tuplas inteiras e a assinatura lógica
do join, além da sequência ordenada da disciplina.

## Ingênuo, primeira versão e versão revisada

As três versões fizeram o mesmo join `curso ⋈ disciplina` com `curso`
externo. O resultado foi **600 tuplas** e checksum **14220684193072682664**
nas três versões, com zero pins no dublê ao final.

| Versão | Pico observado de registros externos | Bytes codificados e slots | Passadas no interno | Leituras estimadas sem reuso | Medição física |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Controle ingênuo [`nested_loop_unbounded_baseline.py`](raw/nested_loop_unbounded_baseline.py) | 450 | 242.550 | 1 | 300 | Pendente |
| Primeiro BNL histórico [`nested_loop_v1.py`](raw/nested_loop_v1.py) | 3 por lote | 1.617 por lote | 150 | 22.650 | Pendente |
| BNL revisado | 3 por lote | 1.617 por lote | 150 | 22.650 | Pendente |

O controle ingênuo foi criado para reproduzir o problema pedido na #64.
A versão histórica também foi executada e já respeitava o orçamento nesse
cenário. Comparam-se os registros retidos no lote, além da linha de entrada
mantida pelo cursor. O controle ingênuo ocupou **150 vezes** o tamanho do
lote revisado e excedeu a única página WORK disponível para o externo. O
controle varre as duas tabelas uma vez ao gastar memória fora do orçamento.
O revisado lê o externo uma vez e varre o interno por lote. O modelo de SKS
§15.5 dá `150 + 150 × 150 = 22.650` leituras sob ausência de reuso.

Tempos diagnósticos de uma execução com dublê e coleta da saída em memória:
6,63 ms (controle), 12,38 ms (histórico) e 12,41 ms (revisado). As versões
em blocos incluem a instrumentação do lote. A comparação de desempenho em
disco será feita na pilha real.

Com `disciplina` externa, todas as entradas do lote têm a mesma chave.
O BNL revisado devolveu as mesmas 600 tuplas em 150 passadas, mantendo no
máximo **4 registros por lote**, ou 1.852 bytes, com os cursores fechados.

O estresse adicional `test_p4_historical_bnl_extra_pass` executou o bruto
histórico e o revisado com `M = 64`, 501 registros em 62 blocos nominais e
um bloco interno. O produto `62 × (501/62)` em ponto flutuante derrubava o
teto de 501 para 500. O histórico fez **duas passadas** e o revisado fez
**uma**. As quatro tuplas bateram com SQLite nas duas versões. Sem reuso,
as passadas observadas correspondem a 64 e 63 leituras, respectivamente.
O estimador retornou 63 para ambas. O modelo também passou a considerar
o teto inteiro por registros no caso que exigia quatro passadas onde a
fórmula clássica previa três (11 vs. 9 leituras). Ver os testes
`test_block_cost_accounts_for_rounded_record_limit` e
`test_block_limit_does_not_round_down_twice`.

## Ordenação e estimado × medido

A ordem das 600 disciplinas bateu com o SQLite pela FK concentrada e pela
PK embaralhada. Na primeira execução o teste confere a estabilidade dos
empates. A ordenação observou **75 runs iniciais**, seis fusões
(`75 → 38 → 19 → 10 → 5 → 3 → saída`), pico de três páginas WORK no dublê e
todos os temporários liberados. Durante toda a ingestão, o teste permite
no máximo nove registros consumidos e ainda sem gravação (oito no lote
e um na entrada). O primeiro registro de saída chega com os três runs
finais ativos.

O estimador de SKS §15.4, adaptado à fusão final sem saída materializada,
calcula `150 × 7 = 1.050` leituras e `150 × 6 = 900` gravações. Páginas
temporárias ainda presentes no buffer podem virar hits ou ser descartadas
antes de uma gravação. Com tamanhos variáveis, a reordenação também pode
mudar a blocagem. A medição física e a diferença numérica aguardam P1/P2.

A rodada histórica de estresse teve **5 aprovações e 2 pulados**. Na tentativa
isolada com a camada 4 do PR #2 carregada, a integração parou em
`cbd.files.catalog`. Os testes físicos preparam cache frio por execução e
comparam as mesmas tuplas com SQLite. Veja [pendências externas](PENDENCIAS_EXTERNAS.md).
