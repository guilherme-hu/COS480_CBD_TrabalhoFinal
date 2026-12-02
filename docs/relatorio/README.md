# Relatório técnico (enunciado §7.2.2)

Fonte em Markdown, montada em PDF pelo pandoc (motor `tectonic` ou `xelatex`).

```sh
python -m bench.report          # regenera gerado/ (capa, tabelas da base, matriz)
python -m bench.report --pdf    # e monta relatorio.pdf na raiz do repositório
python -m bench.report --capa   # só a folha de rosto (capa.pdf), para os demais integrantes postarem (§7.3)
```

- `0N_*.md`: capítulos escritos à mão, na ordem de `CHAPTERS` em `bench/report.py`.
- `figuras/`: esquemas de projeto extraídos da apresentação do Grupo 3
  (`docs/apresentacao/main.pdf` no commit `7c6fb3e`).
- `gerado/`: **não edite**. Capa (do `README.md` da raiz), índice dos cartões de
  decisão (de `docs/decisoes/`; todo cartão novo precisa ser citado no capítulo 2,
  senão `test_every_decision_card_is_justified_in_the_design_chapter` falha), tabelas da base (de
  `results/base_stats.csv`) e composição da matriz (de `bench/matrix.py`). O teste
  `test_generated_parts_are_up_to_date` falha se estiverem desatualizadas. O índice dos
  cartões continua disponível em Markdown. O PDF apresenta as justificativas em prosa.
- Nenhum número de resultado é digitado à mão: `gerado/resultados.md` sai de
  `results/summary.csv`, `results/policy/choice.csv`, `results/occupancy.csv` e
  `bench.compare_cost`; as figuras de `results/figs/` saem de `python -m bench.plots`.
- Use `$\bowtie$` para o símbolo de junção (a fonte padrão não tem o caractere ⋈).
- `relatorio.pdf` (na raiz do repositório) é versionado (entrega, #26). Gere de novo com `--pdf` sempre que um capítulo ou
  um resultado mudar. `unicode.tex` mapeia ≤, ≥, ≈, ⋈ e →, que a fonte padrão não tem.
