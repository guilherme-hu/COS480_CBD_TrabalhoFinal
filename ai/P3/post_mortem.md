# Post-mortem — P3 (Gabriel Schmitz Corrêa Rizawinsk)

29/11/2026. Rascunho para revisão de Gabriel. Evidências até o commit 9d0223b
(PR119 ainda aberto); resultados finais da bancada não incluídos.

## O que foi construído

B+ primária UNIQUE/NOT UNIQUE e secundária NOT UNIQUE, com construção por bulk
loading, persistência, consultas e estatísticas. Reutilizamos codec/páginas de P2
e o buffer de P1. Após a carga, alterações individuais são recusadas. O recorte
foi escolhido por Gabriel para concentrar implementação e revisão em SELECT/JOIN;
não significa que bulk loading, sozinho, impeça manutenção dinâmica.

## Prompts-chave e código bruto devolvido

Pedidos resumidos; registro completo em [prompts.md](prompts.md):

1. Implementar gradualmente as decisões aprovadas, deixando lacunas explícitas:
   [core v1](raw/btree_core_v1.py) e [nós v1](raw/btree_node_v1.py).
2. Implementar persistência/construção D09–D12 usando P1/P2 reais:
   [core v2](raw/btree_core_v2.py) e [primária v2](raw/btree_file_v2.py),
   anteriores à correção de abertura compartilhada.
3. Completar as leituras após implementar stats, com testes reais:
   [core v4](raw/btree_core_v4.py), [primária v3](raw/btree_file_v3.py) e
   [secundário v3](raw/btree_index_v3.py).

Os snapshots permanecem intactos; não são módulos usados pelo produto.

## Defeitos que a IA cometeu

| Defeito | Categoria | Detecção e correção | Regressão |
| --- | --- | --- | --- |
| Uma abertura incompatível fechava o arquivo de outro objeto válido | Ciclo de vida | Dois revisores reproduziram; a tentativa passou a fechar somente um descritor que não estava previamente aberto | `test_rejected_open_preserves_existing_valid_tree`; comparação abaixo |
| Testes não exercitavam busca em internos cheios nem secundário multinível | Cobertura, sem bug funcional demonstrado | Revisores identificaram a lacuna; casos de capacidade, reabertura e custos foram acrescentados | `test_full_internal_page_and_overflow_does_not_modify`; `test_secondary_multilevel_public_ranges_reopen` |

Detalhes em [review.md](review.md). As correções de testes/documentação não são
contadas como novos bugs funcionais da árvore.

## Refatorações e por quê

- Corrigir a posse do descritor preservou árvores já abertas quando outra abertura
  é rejeitada. Evitamos acessar estruturas privadas de P1.
- Ampliar oráculos estruturais e casos de erro/reabertura reduziu a dependência de
  contagens fornecidas pela própria implementação.
- Retirar `expected_height`, que só lançava NotImplementedError e não tinha
  consumidores, eliminou uma falsa entrega pendente. A altura real continua disponível.

## Evidência: ingênuo × refatorado

Mesmo arquivo com 3.000 registros, até 100 ciclos de abertura incompatível,
varredura e reabertura correta:

| Versão | Ciclos completos | Resultado | Pins finais |
| --- | ---: | --- | ---: |
| Bruta v2 | 0 | Arquivo válido fechado na primeira tentativa incompatível | 0 |
| Corrigida | 100 | Todos os registros preservados | 0 |

Estresse adicional: 12.000 registros em cada perfil, seed 29005157, blocos de 4096 B
e dois frames por área. Alturas: 4 na primária UNIQUE, 4 na primária NOT UNIQUE e
3 na secundária. Consultas, ordenação, ocupação, RIDs e reabertura conferidos contra
oráculos. Comandos e limites em [stress.md](stress.md).
Isso demonstra corretude/robustez, não ganho de velocidade.

## Estimado × medido

Objetos abertos, cache frio; preparação e auditoria fora da janela:

| Cenário controlado | Esperado | Leituras medidas |
| --- | --- | ---: |
| Busca UNIQUE, altura 4 | 3 internos + 1 folha | 4 |
| Fetch por RID | 1 folha | 1 |
| Scan de 442 folhas | first_leaf dispensa descida | 442 |
| Secundário com 1.000 RIDs de uma chave | 1 folha + 3 auxiliares | 4 |

Uma busca NOT UNIQUE inicialmente foi estimada em 5 no teste e mediu 6: a folha
predecessora também é necessária naquele caso, além da resposta e da sucessora.
Corrigimos a expectativa com explicação, mantendo a asserção de I/O.
Estimadores dos consumidores ainda precisam refletir fetch físico e first_leaf;
não apresentamos essas fórmulas externas como já corrigidas.

## Decisões que mudaríamos hoje

Não há nova mudança de formato aprovada. Como melhoria do processo, propomos
validar o PDF atual e as interfaces antes de gerar um guia detalhado. Gabriel
questionou pressupostos antigos, escolheu bulk-only e exigiu justificativas para
as escolhas; essas intervenções reduziram o escopo e orientaram a implementação.

## Lições sobre usar IA nesta parte

- Um guia gerado pode carregar requisitos de uma versão antiga do enunciado.
- Revisores e oráculos independentes encontraram problemas que testes iniciais não cobriam.
- Testes aprovados não substituem a rodada final de desempenho. Na validação de
  9d0223b: 948 passaram/1 ignorado sem estresse global; 136 passaram no conjunto
  P3/integração com estresse próprio. Há sobreposição; não somar.

Faltam revisão de Gabriel, integração do PR119, conferência final no main e
consolidação pelo grupo. Sem promessa de crash recovery ou estresse global completo.
