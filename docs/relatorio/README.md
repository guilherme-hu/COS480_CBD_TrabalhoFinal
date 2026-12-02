# Relatório técnico (enunciado §7.2.2)

Fonte em Markdown, montada em PDF pelo pandoc (motor `tectonic` ou `xelatex`).

```sh
python docs/relatorio/figuras.py   # figuras de dados (figuras/*.pdf), a partir de results/
python -m bench.report             # regenera gerado/ (capa, tabelas da base, matriz, resultados)
python -m bench.report --pdf       # e monta relatorio.pdf na raiz do repositório
python -m bench.report --capa      # só a folha de rosto (capa.pdf), para os demais integrantes postarem (§7.3)
```

- `0N_*.md`: capítulos escritos à mão, na ordem de `CHAPTERS` em `bench/report.py`.
- `figuras.py` → `figuras/*.pdf`: gráficos de dados (vetoriais), lidos de `results/summary.csv`,
  `compare_cost.csv`, `policy/choice.csv`, `occupancy.csv` e da base gerada. Medido e estimado
  aparecem juntos (enunciado §7.2.2.b).
- `diagramas.tex`: esquemas conceituais em TikZ (camadas, bancada, arquivo, buffer, registro,
  página, hash, B+, configurações a–e, algoritmos e recomendações), adaptados da apresentação.
  Entra no cabeçalho do pandoc; cada capítulo usa `\diagXxx` num bloco ```` ```{=latex} ````.
- `gerado/`: **não edite**. Capa (do `README.md` da raiz), índice dos cartões de decisão (de
  `docs/decisoes/`; todo cartão novo precisa ser citado no capítulo 2, senão
  `test_every_decision_card_is_justified_in_the_design_chapter` falha), tabelas da base (de
  `results/base_stats.csv`), composição da matriz e tabelas completas de resultados. O teste
  `test_generated_parts_are_up_to_date` falha se estiverem desatualizadas. No PDF entram só a
  capa e as tabelas da base; matriz, resultados e índice de cartões ficam no repositório como
  consulta, para o relatório não ter tabelas de dezenas de linhas.
- Use `$\bowtie$` para o símbolo de junção (a fonte padrão não tem o caractere ⋈).
- `relatorio.pdf` (na raiz do repositório) é versionado (entrega, #26). Gere de novo com `--pdf`
  sempre que um capítulo ou um resultado mudar. `unicode.tex` mapeia ≤, ≥, ≈, ⋈ e →, que a fonte
  padrão não tem.
