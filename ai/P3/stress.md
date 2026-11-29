# P3 — Evidências parciais de estresse e revisão

## Estado atual — evidências de #57, 29/11/2026

Critérios atualizados por Gabriel: estresse bulk-only e comparação reproduzível
de corretude. Os registros históricos abaixo preservam a evolução; pendências
antigas de consultas/stats já foram resolvidas.

### Reprodução

Na raiz do repositório, Python3.11/UTF-8:

```powershell
python -X utf8 -m pytest -q -s tests/test_btree_validation.py -m stress
```

Rodada de29/11: **4 passaram** (11 não selecionados),12,12s. Após acrescentar
faixas inclusivas/exclusivas ao estresse, validation+reads+partial: **39 passaram**
em17,53s. Tempos são duração dos testes, não desempenho comparado das árvores.

Rodada final P3+monitor+proteçãoP2 incluindo estes estresses: **136 passaram** em
35,38s. Suíte sem stress: **948 passaram,1 ignorado,63 desmarcados** em199,40s.
Conjuntos sobrepostos; não foi executado estresse global dos demais módulos.

### Cargas maiores nos três perfis

Seed29005157;12000 registros por perfil; CHAR200/INT/VARCHAR700, payload aleatório
0…700 B; B4096 e2 frames por área. NOT UNIQUE:5000 registros de chave0 e demais
distribuídos em2100 valores. Oráculo embaralha/ordena no teste; produto recebe
iterador ordenado. O secundário aponta para heap real.

| Perfil | Registros/RIDs | Folhas | Internos | Altura |
| --- | ---: | ---: | ---: | ---: |
| Primária UNIQUE | 12000 | 1785 | 91 | 4 |
| Primária NOT UNIQUE | 12000 | 1805 | 97 | 4 |
| Secundária NOT UNIQUE | 12000 RIDs | 111 | 7 | 3 |

Verificações antes/depois de reabrir: registros completos, ordem, multiplicidades,
RID/fetch, buscas presentes/ausentes, faixas abertas/fechadas e grupo de5000 RIDs
atravessando auxiliares. Auditoria descobre folhas por next e internos por filhos,
sem tomar meta.height como oráculo: profundidade uniforme, alcance único, ordem,
separadores/mínimos, ocupação D11 e páginas por nível. Pins finais0. As estruturas
de oráculo não pertencem ao operador nem constituem medição da memória dele.

### Código bruto v2 × atual — abertura compartilhada

Mesmo esquema INT/VARCHAR100 e3000 registros, B4096/2frames por área. Até100 ciclos:
abertura com perfil incompatível, verificação do objeto válido, scan, fechamento
e reabertura correta. Teste carrega node/core/filev2 isoladamente, restaura módulos
e confere hashes dos snapshots; nenhum raw é alterado.

| Versão | Ciclos completos de100 | Resultado | Pins finais |
| --- | ---: | --- | ---: |
| rawv2 | 0 | Primeira abertura incompatível fecha fid do objeto válido | 0 |
| Atual | 100 | Objeto preservado;3000 registros íntegros em cada ciclo | 0 |

`test_raw_v2_vs_current_rejected_open_stress` exige explicitamente ambos os
resultados. Demonstra melhoria de corretude/robustez; não ganho de tempo, altura
ou ocupação. O defeito/correção já estavam registrados em review.md.

### Limites

- Não é rodada final da bancada nem estresse global dos demais módulos.
- Sem inserts/deletes posteriores, fusão ou manutenção dinâmica.
- Não prova crash recovery/concorrência arbitrária; não injeta falha em cada fase
  de publicação. Testes existentes de falha/limpeza permanecem.
- #63 ainda precisa consolidar o post-mortem a partir destas evidências.

## Histórico de28/11/2026

Não é fechamento final da parte nem comparação de remoções/fusões: a implementação é bulk-only.

## Construção e grupos — versão atual

- `python -X utf8 -m pytest -q tests/test_btree_node.py tests/test_btree_partial.py tests/test_btree_build.py`: **67 passaram**, incluindo estresse.
- `test_random_bulk_variable_records_and_secondary_groups`: seed120926;12 cargas primárias, alternando UNIQUE/NOT UNIQUE, comprimentos variáveis, blocos128 B e dois frames por área. Oráculo de registros ordenados, mínimos/separadores/altura e reabertura; depois600 referências secundárias agrupadas por50 valores possíveis, árvore multinível e leitura exata de cada grupo.
- `test_deep_tree_minima_tail_repair_and_two_pins`:342 folhas em B2048, F11;32 internos no nível seguinte, depois3 e1; altura4. Cauda11/1 vira6/6. Instrumentação de todas as chamadas pin/new_page: pico2, nenhum pin final.
- Blocos pequenos são casos de teste, não variações da bancada final4096 B. Heap real e auxiliares compartilhadas/encadeadas também são testados em B4096 e B2048.

## Primeira geração v2 × correção de abertura

Os quatro arquivos rawv2 foram salvos antes de refinar e permanecem intactos. Executados isoladamente com seus nomes de módulos canônicos e P1 real, preservam o defeito detectado pelos revisores: tentar abrir um arquivo UNIQUE já aberto com contexto NOT UNIQUE fecha o fid do objeto válido.

| Versão | Objeto válido sobrevive à abertura rejeitada? | Pins finais |
| :--- | :--- | :--- |
| rawv2, antes da correção | Não — is_open=False; consulta falha por fid fechado | 0 |
| Atual, após correção | Sim — is_open=True; scan devolve os dois registros originais | 0 |

A regressão `test_rejected_open_preserves_existing_valid_tree` falhou antes e passou depois. Não há ganho de ocupação/altura alegado nessa correção: ela corrige propriedade de descritor, mantendo os mesmos bytes/árvore. A versão v1 é um conjunto anterior de componentes/esqueletos e não executa carga completa; não inventar comparação de desempenho entre árvore pronta e stub.

## Limites

- Consultas públicas, stats/altura esperada e integração B+ do monitor ainda L05.
- Suite global incluindo todo estresse não concluída nesta etapa; não afirmar verde.
- A issue #57 ainda descreve100 mil insert/delete e versão sem fusão. Esse recorte deve ser alinhado por Gabriel; evidências acima não cumprem literalmente esses critérios antigos.
