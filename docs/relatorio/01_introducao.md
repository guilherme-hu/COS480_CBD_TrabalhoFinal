# Introdução

## Objetivo

O Grupo 3 montou uma bancada para comparar o custo de seleções e junções sob
diferentes organizações de arquivos, índices e configurações de buffer. A unidade
de comparação é o bloco transferido entre o disco simulado e o buffer pool. Usamos
a soma das leituras e gravações físicas como medida principal. Os seeks e os
contadores de acerto do buffer ajudam a explicar por que dois planos de custo
parecido podem acessar o disco de maneiras diferentes.

Os modelos de custo de Silberschatz, Korth e Sudarshan (SKS) e de Elmasri e Navathe
(E&N) servem de referência para as estimativas. As fórmulas recebem os tamanhos
e as estatísticas das variantes carregadas. A medição registra o efeito da
implementação, da distribuição dos dados e do reuso de páginas.

## Arquitetura

A bancada (P6) gera a base, carrega as variantes físicas e chama os operadores com
o caminho de acesso escolhido para cada experimento. O monitor reúne seleções,
ordenação externa e nested-loop (P4), além de sort-merge e partition-hash (P5).
Os operadores usam registros, heap, hash e catálogo (P2) e árvores B+ (P3).
O gerente de arquivos e o buffer pool (P1) ficam na base da pilha e contabilizam
as transferências. O acesso físico passa pelo buffer pool para que todas as
operações usem o mesmo protocolo de contagem.

## Operações avaliadas

A matriz inclui heap, B+ e hash com chaves únicas ou repetidas. Os caminhos
medidos são varredura, organização primária e índice secundário. As junções
mestre-detalhe são curso com disciplina, curso com aluno e aluno com inscrição.
Sort-merge e partition-hash foram medidos em a–e. Na família nested-loop, a
configuração a usa o algoritmo em blocos e as configurações b–e usam o indexado.

A seleção pontual por DRE retorna um registro por busca. As metas de 1% e 50%
se aplicam às duas faixas de CR. Os equijoins opcionais e a faixa em atributo
único ficaram fora da carga.

## Resultados principais

A busca por DRE leu um bloco no hash primário. A B+ primária em CR leu 21 e 859
blocos nas faixas de 1% e 50%, respectivamente. Para aluno e inscrição em heap,
GRACE transferiu 15.403 blocos. Organizar ambas as entradas por B+ na chave da
junção permitiu que o sort-merge baixasse esse custo a 5.598. A substituição de
páginas teve seu maior efeito no nested-loop em blocos, quando DATA continha
quase toda a relação interna e as varreduras sucessivas disputavam os mesmos
quadros.
