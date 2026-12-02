# Pendências externas — P4

Atualizado em 30/11/2026 para o PR #136 sobre a main 5467024. As
dependências de implementação da P4 estão entregues. O código e a
documentação do fechamento da P4 estão reunidos no PR.

| Entrega P4 | Dependência | Situação | Evidência |
| :--- | :--- | :--- | :--- |
| #54 · Adaptador B+ | P3 #49 e #53 | Entregue | B+ real em `test_access_with_real_btree` e `test_p4_real_btree_paths_and_cursor_cleanup` |
| #58 · Ordenação consumida pela P5 | P5 #66 | Entregue | Sort-merge usa o operador e divide WORK. `test_external_sort_interleaves_two_real_work_streams` cobre os cursores e a reserva. |
| #59 · B+ real e parâmetros da bancada | P3 #49/#53 e P6 #36 | Entregue | A2/A4, faixa A5/A6, `sort_ptrs` e caminhos N/A verificados. A bancada passa `sort_ptrs` só ao operador. |
| #60 · Política e integração | P6 #16 | Entregue | A configuração da P6 escolhe MRU para BNL e seleções por índice, e LRU para INL. O INL foi verificado contra SQLite em escala 0,002 e no estresse de chave concentrada. |
| #64 · Estresse P4 | #58 e #60 | Aceite técnico conferido | Cenários com M = 3, 150 blocos por lado e skew, seed explícita, saída SQLite e zero pins. [Resultados](stress.md) e [BNL ingênuo executável](raw/nested_loop_unbounded_baseline.py). |

## Ações do grupo

| Responsável | O que falta |
| :--- | :--- |
| Revisores e mantenedores | Aprovar e integrar o PR #136 na main para concluir as issues da P4. |
| P6 | Regerar `results/raw/final.csv` e os resultados derivados com o código integrado. As estimativas de seleção e INL e as medições com `sort_ptrs` precisam corresponder à versão final. |
| P1 | Consolidar o estresse de sistema (#70) e incorporar o [post-mortem da P4](post_mortem.md) no post-mortem do grupo (#72). |

## Histórico (quadro de 26/11/2026)

Em 26/11 as pendências eram: a B+ do P3 ausente (#54, #59, #60), o
sort-merge da P5 ausente (#58), o `sort_ptrs` passado aos estimadores pela
bancada (#36) e a escolha de política na matriz (#16). As verificações que a
`main` já liberava naquela data continuam válidas e estão em
[stress.md](stress.md) e no [estado da P4](ESTADO.md).
