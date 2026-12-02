# Opções de projeto

## Arquivos de blocos fixos

Adotamos blocos de 4 KiB e uma página de buffer por bloco. Em uma varredura, 2 KiB
comportariam menos registros a cada leitura. Já 8 KiB trariam mais bytes por busca pontual,
que nesta base normalmente pede um só registro. Com 4 KiB, as relações menores cabem
na área de trabalho e as maiores ultrapassam em mais de dez vezes a área de dados. Mantivemos
esse tamanho em toda a matriz para comparar as organizações e os algoritmos sobre a mesma
base física. A comparação entre 2, 4 e 8 KiB exigiria preparar três bases físicas
(D-P1-01, D-P1-06, D-P6-02).

O bloco $i$ começa no byte $iB$. Esse cálculo dispensa seguir uma cadeia de alocação ou
consultar um mapa de extensões. O bloco zero contém o descritor, com 32 bytes de campos
fixos e uma pilha de blocos livres. Enquanto o arquivo está aberto, o descritor fica
em memória. Alocar e liberar pelo topo da pilha custa tempo constante. Acima de 1.016
entradas em 4 KiB, a pilha usa também blocos de extensão, persistidos no fechamento.
Um bitmap seria mais compacto em arquivos com muitos blocos livres, mas exigiria
localizar uma posição disponível (D-P1-02, D-P1-03, D-P1-04).

O gerente de arquivos conta leituras e gravações por arquivo e no total. O acesso só
é sequencial quando chega ao bloco seguinte do mesmo arquivo. Assim, alternar entre
dois arquivos gera seeks mesmo quando as duas varreduras avançam em ordem. Um cursor
independente para cada arquivo ocultaria essa alternância. O I/O das consultas passa
pelo buffer pool e exclui a manutenção do descritor (D-P1-05).

## Buffer pool

A configuração-base reserva 264 páginas, distribuídas entre catálogo, índices,
dados e trabalho. DATA pode expulsar dados, enquanto a raiz e os níveis internos de
um índice conservam o espaço em INDEX. Compartilhar todos os quadros aproveitaria
melhor as áreas ociosas, mas deixaria a memória disponível para um tipo de página
depender das operações concorrentes. Quando comparamos algoritmos, $M$ corresponde
sempre à área WORK declarada no experimento (D-P1-06, D-P1-07).

![Áreas do buffer pool na configuração-base. Fonte: apresentação do Grupo 3.](figuras/areas-buffer.png){width=92%}

Uma página pode estar fixada por mais de um cursor, por isso cada quadro mantém um
contador e só pode ser expulso quando ele chega a zero. A marca de página suja acompanha
a alteração até a gravação. Os operadores descontam de WORK as estruturas que guardam
em memória, em vez de alocá-las fora do orçamento. O catálogo pode forçar a gravação
de uma página ainda fixada. Se só houvesse gravação na expulsão, essa página poderia
permanecer pendente até o fechamento (D-P1-10, D-P1-11).

LRU mantém páginas usadas recentemente. MRU é útil quando o algoritmo termina uma
varredura já prestes a voltar ao início do mesmo arquivo. Escolhemos comparar essas
duas políticas. FIFO segue a ordem de chegada e Clock aproxima LRU com uma segunda
chance. A decisão na bancada é por classe de operação, pela soma das leituras. Em
empate, prevalece a menor soma de seeks e, se persistir, LRU (D-P1-08, D-P6-15).

O *toss-immediate* pode devolver primeiro os quadros de uma varredura de passagem única.
O ensaio de substituição mantém o recurso desligado porque a fila de descarte antecede
a escolha da política. A leitura antecipada fica nos cursores de varredura de heap ou
hash em DATA e INDEX. O cursor mantém fixadas as páginas antecipadas até consumi-las
ou fechar. Assim, a antecipação não ocupa WORK nem se estende a saltos por bucket.
Usamos uma varredura isolada como controle e um nested-loop indexado para observar o
efeito quando as leituras de dois arquivos se intercalam (D-P1-09, D-P1-12, D-P2-19,
D-P6-10).

## Registros, páginas e heap

Os campos fixos vêm primeiro. Cada campo variável começa com um comprimento de dois
bytes. Um diretório de deslocamentos permitiria saltar até um campo variável, mas as
chaves da carga são fixas. Os comprimentos bastam para recuperar o registro completo e
ocupam menos espaço: na comparação de layouts que orientou a decisão, aluno passou
de 1.962 para 1.885 blocos. Os 1.664 blocos da carga final incluem as demais escolhas
de codificação (D-P2-01).

Valores nulos usam sentinelas reservadas por tipo. Um inteiro nulo, por exemplo, ocupa
o espaço habitual e recebe o menor inteiro representável, que o codec recusa como
valor comum. Um bitmap acrescentaria um byte às inscrições e reduziria de 145 para 140
o número de registros por bloco naquele cálculo. A posição dos campos fixos continua
a mesma se um valor nulo passa a preenchido. Em uma lista, cada item traz seu comprimento
de um byte, e o comprimento total dispensa contar os itens no cabeçalho. Guardar listas
em relações à parte exigiria uma busca adicional para reconstruir o registro. Endereço
fica em um campo textual porque nunca consultamos seus componentes. A idade é derivável,
mas o CR fica gravado e indexável, pois a base de inscrições não contém todo o histórico
acadêmico (D-P2-02, D-P2-03, D-P2-04).

Inteiros ocupam quatro bytes, suficientes para as chaves e os campos da base. Usar oito
bytes elevaria de 24 para 32 o tamanho de uma inscrição na comparação do cartão. A B+
compara bytes de largura fixa em ordem de chave, com ajuste do sinal. FLOAT usa oito
bytes e normaliza o zero negativo. Nulo e NaN ficam fora das chaves. Comparar valores
decodificados exigiria que a árvore conhecesse cada tipo; a codificação concentra esse
tratamento no codec (D-P2-05).

Cada registro fica inteiro em uma página. Como a base cabe nesse formato, blocagem
estendida acrescentaria o tratamento de partes e poderia exigir uma segunda leitura.
A camada que insere confere se o registro cabe, pois ela conhece o tamanho de página.
O codec só converte os valores. O cabeçalho da página ocupa dez bytes e cada slot
guarda posição e tamanho em quatro bytes. O RID identifica o bloco e o slot, de modo
que o registro pode se mover dentro da página sem mudar de identificador. Um formato
de slots com tamanho fixo reservaria espaço para o maior registro em todas as entradas
(D-P1-01, D-P2-06, D-P2-07).

![Cabeçalho, slots, espaço livre e registros dentro de uma página. Fonte: apresentação do Grupo 3.](figuras/slotted-page.png){width=93%}

No heap, o mapa de espaço livre evita depender só da cauda depois de uma remoção.
Com um byte por bloco, a indicação é aproximada. Em 4 KiB, ela arredonda para baixo
em menos de 16 bytes, enquanto uma entrada de dois bytes dobraria o tamanho do
mapa. A remoção libera o slot, e a inserção só compacta quando precisa de espaço
contíguo. O RID usa quatro bytes para o bloco e dois para o slot. Diminuir o endereço
do bloco reduziria o alcance já oferecido pelo gerente de arquivos. O heap reaproveita
slots em inserções comuns. A reorganização de todo o arquivo fica a cargo de um
comando porque move registros entre blocos e exige reconstruir ponteiros dependentes
(D-P2-08, D-P2-09, D-P2-10, D-P2-11).

## Catálogo e hash estático

O catálogo usa quatro heaps na área CATALOG para relações, atributos, índices e
parâmetros. Os metadados são lidos ao abrir e consultados em memória. Reaproveitamos
o codec e as páginas do sistema em lugar de manter um formato próprio em JSON ou
binário. Ao atualizar metadados, a gravação forçada põe detalhes e arquivos novos no
disco antes da linha da tabela. Adiar todas as gravações até o fechamento deixaria
uma janela maior de persistência parcial (D-P2-12, D-P2-13).

No hash estático, o bucket $i$ começa no bloco $2+i$, seguido por uma cadeia de
overflow quando necessário. O endereço direto elimina um diretório. Reservar vários
blocos por bucket aumentaria as leituras em buscas de chaves pouco frequentes.
Dimensionamos o arquivo com $N=\lceil n/(0{,}8\,bfr)\rceil$ para $n$ registros e
fator de blocagem $bfr$. Em NOT UNIQUE limitamos $N$ ao número de chaves distintas.
A carga de 0,8 deixa folga para colisões. Um ajuste individual de $N$ poderia reduzir
o espaço de alguns arquivos, mas exigiria calibrá-los separadamente (D-P2-15, D-P2-16).

Nas colunas inteiras usamos $(k+seed)\bmod N$, adequado às chaves densas desta
base. Na comparação do cartão, aluno.dre
passou de 210 blocos de overflow com a alternativa FNV-1a para zero com o módulo.
Os outros tipos usam `hash_value`, com FNV-1a de 64 bits, semente e mistura final.
A mesma função serve ao checksum e ao GRACE, onde apenas deslocar o módulo trocaria
o número das partições sem desfazer os grupos. A dispersão nativa do Python para
strings pode mudar entre execuções (D-P2-14).

A carga em massa agrupa registros por bucket para deixar juntas as páginas que
uma busca costuma seguir. Inserções reaproveitam espaço na cadeia, e remoções
liberam slots. Comprimentos das cadeias e fator de carga orientam a reorganização
por comando. Uma reorganização automática dentro de uma alteração acrescentaria
uma reescrita e poderia invalidar referências. O índice hash secundário UNIQUE
reutiliza a estrutura na área INDEX e guarda chave, bloco e slot. Uma busca no heap
paga o bucket do índice e o bloco do registro. Criar o índice depois da carga permite
dimensionar o número de buckets com o volume conhecido (D-P2-17, D-P2-18).

## Árvore B+

A chave de ordenação é um atributo da carga. Uma chave composta por atributos
adicionais não ajuda os predicados avaliados. Nas primárias NOT UNIQUE, um contador
de quatro bytes desempata chaves repetidas. A referência pública continua sendo
um RID físico de seis bytes, que permite consultar a folha sem percorrer a árvore.
Uma reconstrução pode mover registros e exige reconstruir os índices que apontam
para eles (D-P3-02, D-P3-03, D-P3-04, D-P3-05).

O nó interno guarda o primeiro filho e os pares de separador e filho, em posições
calculadas. Para um separador de $k$ bytes, cabem até
$F=1+\lfloor(B-6)/(k+4)\rfloor$ filhos. Com blocos de 4 KiB, separadores de 4, 8
e 12 bytes permitem 512, 341 e 256 filhos. As folhas primárias reutilizam as
páginas com slots e ficam encadeadas. As folhas do índice secundário guardam uma
entrada por chave, com quantidade e endereço inicial dos RIDs. Páginas auxiliares
compartilhadas atendem grupos grandes sem reservar uma página inteira para cada
chave de baixa frequência (D-P3-06, D-P3-07, D-P3-08, D-P3-09).

![Formato do nó interno e encadeamento das folhas da B+. Fonte: apresentação do Grupo 3.](figuras/nos-bplus.png){width=82%}

O metadado no bloco 1 permite reabrir a árvore e obter raiz, altura, primeira
folha e contagens sem recontar os níveis. Os estimadores usam a altura da árvore
construída, enquanto $\lceil\log_F(\text{folhas})\rceil+1$ serve como referência
teórica. Uma faixa sem limite inferior começa na primeira folha. Igualdade por
nulo e faixa invertida retornam vazio. Tipos inválidos e referências inexistentes
geram erros distintos (D-P3-10, D-P3-13, D-P3-14, D-P6-13).

A carga em massa enche as folhas em ordem e constrói os níveis internos de baixo
para cima. Reler os mínimos dos filhos limita a memória da construção da árvore,
à custa de I/O na preparação. Antes disso, o catálogo materializa a entrada para
ordená-la. O construtor ajusta o último par de páginas quando necessário. Para nós
internos e folhas secundárias fora da raiz, o mínimo é metade da capacidade fixa,
arredondada para cima. Nas folhas primárias, ele usa a capacidade garantida com o
maior registro. Deixar 10% de folga seria útil se a árvore recebesse inserções.
Neste projeto, a B+ só permite leitura após a carga. Divisão, redistribuição e
fusão em atualizações ficaram fora do escopo implementado e exigiriam outro ensaio
de manutenção (D-P3-01, D-P3-11, D-P3-12).

A B+ secundária agrupa RIDs na mesma entrada de índice, conforme a interpretação
do §4.2 usada pelo grupo. O arquivo apontado continua organizado pelo atributo
primário. Na comparação de CR sobre DRE, o agrupamento físico por CR é observado
separadamente com a B+ primária em CR (D-P6-09).

## Seleção, nested-loop e ordenação

A busca de um RID físico pede o bloco indicado, inclusive quando o arquivo é uma
B+. Em um secundário B+, o custo inclui ao menos a página auxiliar dos ponteiros
da chave. Nas faixas, ordenar RIDs por bloco permite atender vários pedidos durante
a mesma passagem pela página. O estimador aproxima o reuso com referências
independentes sob LRU em lugar de cobrar uma falta para cada ponteiro. Essa
aproximação perde precisão quando há ordem física nos acessos ou quando os dois
lados disputam a área DATA (D-P4-04, D-P4-05, D-P4-06, D-P4-07, D-P5-17).

No nested-loop em blocos, a relação com menos blocos costuma formar lotes de
até $M-2$ páginas. O operador monta cada lote pelo espaço em bytes e reserva
quadros para as entradas restantes. No indexado, o lado com busca vira o
interno. Se ambos têm busca, usamos o de menos registros como externo. Isso
dispensa estimar dois planos a cada junção. O estimador do INL calcula um teto
por área: páginas que cabem no buffer são cobradas no máximo uma vez, enquanto
áreas que não cabem podem ser estimadas pelo custo da chave mais cara
(D-P4-01, D-P4-02, D-P4-08).

A ordenação externa monta sequências ordenadas com $M-1$ páginas. Nas fusões
intermediárias, uma página fica para a saída. A fusão final pode usar $M$
entradas, pois o sort-merge consome a saída em fluxo. Se só um lado precisa
ordenar, recebe $M$ páginas. Se ambos precisam, cada um recebe
$\lfloor M/2\rfloor$. Isso evita gravar e reler as duas saídas finais, ao custo de
possíveis passadas extras. Materializar só o lado menor foi estimado em 18.667
blocos para aluno–inscrição, ante 25.565 com os dois sorts em fluxo. Mantivemos o
plano já usado na matriz. Se a entrada vem em ordem por B+, o custo é o do caminho
de leitura. Para o predicado mestre-detalhe, manter uma tupla mestre e avançar o
detalhe evita materializar grupos de chaves repetidas (D-P4-03, D-P5-11, D-P5-12,
D-P5-13, D-P5-15).

## Hash join

A menor entrada em blocos é o lado construtor. Quando ela cabe em $M-2$ páginas,
a outra entrada é lida em fluxo. Para curso–aluno sobre heap, isso custa 1.666
transferências, ante cerca de 4.998 se ambas fossem repartidas. O operador verifica
bytes e slots antes de emitir resultados. Uma tabela com páginas alocadas ainda pode
estar vazia, por isso a contagem de registros determina esse caso. Nos testes
isolados, os dublês usam um limite em registros pelo fator de blocagem, com piso de
uma posição por página. A rodada física usa o codec real (D-P5-01, D-P5-03, D-P5-05,
D-P5-06, D-P5-10).

Quando a entrada não cabe, GRACE divide os dois lados segundo a chave. O número
de partições é $\min(M-1,\max(2,\lceil1{,}2\,b_{build}/(M-2)\rceil))$. O teto
reserva um quadro para leitura. O fator de folga deixa espaço para variações de
densidade. A semente muda a cada nível, até três níveis. Se muitos registros têm a
mesma chave, trocar a semente mantém todos juntos. O código então usa laço em blocos
para concluir a junção, ao custo de reler a partição parceira. Em aluno–inscrição
sobre heap, o modelo uniforme de uma rodada estima 15.471 blocos com
$3(b_r+b_s)+4P$, onde $P$ é o número de partições por lado. O medido foi 15.403.
A avaliação inclui ensaios separados de concentração de chaves (D-P5-02, D-P5-04,
D-P5-14).

![Divisão das entradas e processamento de cada par de partições no GRACE. Fonte: apresentação do Grupo 3.](figuras/particoes-grace.png){width=93%}

Quando o construtor ultrapassa a reserva e só um lado está em hash primário pela
chave, seus $N$ buckets são reunidos em $\min(N,P)$ grupos, onde $P$ é o número
de partições calculado para GRACE. Só o outro lado é repartido. Se ambos usam o mesmo $N$ e
a mesma semente, cada bucket é combinado diretamente com seu par. Um par que
excede o orçamento pode ser processado em blocos, evitando gravar cópias dos
buckets. Escolher para o par o menor $N$ padrão, limitado pela cardinalidade,
evita buckets vazios no lado pequeno, mas pode alongar cadeias no outro arquivo.
Nesse regime, dois hashes incompatíveis disparam GRACE, como na junção grande de
16.734 blocos.
Reaproveitar só o hash de aluno ou o de inscrição custou, em experimentos separados,
12.463 e 9.378 blocos. Sort-merge e hash join aceitam ambas as políticas; o ensaio
que escolheu MRU registrou ganhos pequenos nesses algoritmos (D-P5-07, D-P5-08,
D-P5-09, D-P5-16, D-P6-01).

## Preparação e verificação da bancada

Uma semente por tabela permite variar um volume sem mudar a sequência das outras
tabelas. A base distribui aluno por curso com uma Zipf moderada e CR com normal
truncada. Uma distribuição uniforme esconderia parte da concentração que afeta
o particionamento. A ordem física usa permutação Feistel, que embaralha a carga
sem manter todas as chaves em memória. Assim, um índice secundário não recebe uma
vantagem acidental pela ordem de inserção. Os CPFs sintéticos derivam do DRE para
garantir unicidade. Na referência, chaves INT preservam a ordem de inserção, enquanto
`INTEGER PRIMARY KEY` daria a ordem da chave. Listas ficam em JSON e datas em ISO
(D-P6-03, D-P6-04, D-P6-06, D-P6-07, D-P6-08).

A bancada prepara uma variante por organização e coluna de acesso, evitando
reconstruir arquivos durante a medição. A manutenção usa quatro cópias em heap
e hash, com +10% de inserções e −10% de remoções. Recarregar uma base já modificada
perderia o espaço livre e o overflow produzidos pelas operações. As árvores B+ só
entram na medição de ocupação após a carga (D-P6-11, D-P6-12).

A referência SQLite é comparada por contagem e checksum das chaves, em memória
constante. Isso verifica os pares de chaves, com a limitação de que uma mudança em
coluna fora da assinatura pode passar. O teste integrado de escala 0,01 com $M=8$
faz o hash join particionar onde uma base menor caberia na reserva. Na rodada final,
a escala 1 mantém a diferença de tamanho entre as relações. As repetições verificam
os contadores a cada execução e encerram quando os três últimos tempos variam menos
de 5% ou quando atingem dez execuções. Um processo evita concorrência durante
a medição (D-P6-05, D-P6-14, D-P6-16, D-P6-17).

A rodada final também serve como estresse de sistema. Ela percorre a matriz com a
base completa, valida as saídas disponíveis contra o SQLite e verifica a ausência
de páginas fixadas ao fim. Um teste menor integrado ao marcador `stress` seria
mais fácil de repetir, mas cobriria menos dados. A evidência da rodada está em
`results/raw/final.csv`; a suíte de estresse e o ensaio de sistema estão descritos
separadamente em `ai/STRESS.md` (D-P1-13).
