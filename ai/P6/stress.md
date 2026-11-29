# Verificação da preparação

- Testes automatizados: `python3 -m pytest -q`.
- Escala de integração lógica: 0.002; geração, persistência, consultas por SQL
  comparadas com joins/seleções Python, permutação, nulos, multiplicidade,
  PK composta, restrições, reprodutibilidade entre processos e carga via dublê.
- Geração final: `python3 -m bench.build --scale 1 --rows turma=100000 --force`.
  50 cursos, 1000 disciplinas, 100000 turmas, 50000 alunos,
  500000 inscrições, 50000 detalhes, além dos três subconjuntos.
- `PRAGMA integrity_check` e `PRAGMA foreign_key_check` são exigidos em toda
  preparação. Estatísticas e SHA-256 estão em `results/base_stats.csv`.
- Tabelas grandes são transmitidas por iteradores. A permutação não aloca
  listas de milhões de IDs; utiliza seis chaves Feistel e memória constante.
- Não há medições de I/O, pin/unpin, política de buffer ou desempenho dos
  operadores neste estágio, pois as implementações correspondentes não existem.

# Estresse do orquestrador: ingênuo × refatorado (#18, 29/11)

`tests/stress/test_p6_stress.py` (`python -m pytest -m stress tests/stress/test_p6_stress.py`; a
tabela sai de `python -m tests.stress.test_p6_stress`). A rodada tem 300 experimentos com dublês, e
as falhas são sorteadas com `random.Random(seed)`: 8% de exceções no operador, 4% de saídas
malformadas, 5% de NotApplicable, 5% de resultados errados (falta uma linha), 5% de contagens não
determinísticas e 1 tempo em cada 10 fora da curva (+30%). A rodada passa pela versão bruta
(`ai/P6/raw/run_v1.py`, nunca editada) e pela atual (`bench/run.py`).

| Versão | Seed | Rodada abortou? | Medidos | error | N/A | Inválidos/não det. detectados | Repetições por exp. |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| ingênuo | 1 | TypeError no experimento 9 | 8/300 | 0 | 1 | 0/37 | 1.0 |
| refatorado | 1 | não | 300/300 | 43 | 9 | 37/37 | 2.7 |
| ingênuo | 2 | RuntimeError no experimento 3 | 2/300 | 0 | 0 | 0/32 | 1.0 |
| refatorado | 2 | não | 300/300 | 40 | 15 | 32/32 | 2.71 |
| ingênuo | 3 | RuntimeError no experimento 6 | 5/300 | 0 | 0 | 0/25 | 1.0 |
| refatorado | 3 | não | 300/300 | 31 | 13 | 25/25 | 2.74 |

**Leitura.**
- **Aborto.** A versão bruta para na primeira exceção ou saída malformada, porque não tem o
  caminho `error`. Com 12% de falhas desse tipo, ela mede de 2 a 8 experimentos dos 300. A
  atual grava a linha `error` e segue.
- **Validação.** A versão bruta não compara o resultado com o SQLite nem repete as medições, então
  nenhum resultado errado ou contagem não determinística é detectado. A atual pega todos: a
  coluna `valid` pega as linhas faltantes, e a 2ª repetição pega a contagem diferente.
- **Repetições.** A média fica abaixo de 3 porque error, N/A e as linhas ruins têm 1 repetição
  só. Os experimentos bons param em 3 ou 4, mesmo com tempos fora da curva (D-P6-16). Com a
  regra antiga, sobre todas as repetições, um tempo fora da curva levava a 10.
- **Pins.** A atual termina com 0 páginas fixadas em todas as seeds, inclusive com saída
  malformada, que antes da correção da #18 virava `PinLeak`.
