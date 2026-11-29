# P3 — Evidências parciais de estresse e revisão

28/11/2026. Não é fechamento final da parte nem comparação de remoções/fusões: a implementação é bulk-only.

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
