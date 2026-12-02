"""Guarda uma versão do deck em versoes/vNN_AAAA-MM-DD_descricao/ para comparar versão a versão.

Uso (compile antes, para o main.pdf estar atualizado):
    python _build/versionar.py "descricao-curta" "o que mudou nesta versão"
    python _build/versionar.py "descricao" "resumo" --de <pasta>   # versiona outra pasta com main.tex/main.pdf

Cada versão leva main.tex, main.pdf, references.bib, figuras/ e alteracoes.diff (diferença do main.tex em
relação à versão anterior). O resumo de todas fica em versoes/HISTORICO.md.
"""
import argparse
import datetime
import difflib
import re
import shutil
from pathlib import Path

DECK = Path(__file__).resolve().parent.parent
VERSOES = DECK / "versoes"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("descricao")
    ap.add_argument("resumo")
    ap.add_argument("--de", type=Path, default=DECK, help="pasta de origem (padrão: o próprio deck)")
    ap.add_argument("--data", default=datetime.date.today().isoformat())
    a = ap.parse_args()

    VERSOES.mkdir(exist_ok=True)
    antigas = sorted(p for p in VERSOES.iterdir() if p.is_dir() and re.match(r"v\d\d_", p.name))
    n = int(antigas[-1].name[1:3]) + 1 if antigas else 1
    slug = re.sub(r"[^a-z0-9]+", "-", a.descricao.lower()).strip("-")
    dest = VERSOES / f"v{n:02d}_{a.data}_{slug}"
    dest.mkdir()

    for nome in ("main.tex", "main.pdf", "references.bib"):
        shutil.copy2(a.de / nome, dest / nome)
    shutil.copytree(a.de / "figuras", dest / "figuras")

    if antigas:
        velho = (antigas[-1] / "main.tex").read_text(encoding="utf-8").splitlines(keepends=True)
        novo = (dest / "main.tex").read_text(encoding="utf-8").splitlines(keepends=True)
        diff = difflib.unified_diff(velho, novo, f"{antigas[-1].name}/main.tex", f"{dest.name}/main.tex")
        (dest / "alteracoes.diff").write_text("".join(diff), encoding="utf-8")
        figs_velhas = {p.name: p.read_bytes() for p in (antigas[-1] / "figuras").iterdir()}
        figs_mudaram = sorted(p.name for p in (dest / "figuras").iterdir() if figs_velhas.get(p.name) != p.read_bytes())
    else:
        figs_mudaram = []

    hist = VERSOES / "HISTORICO.md"
    if not hist.exists():
        hist.write_text("# Histórico de versões do deck\n\nCada pasta `vNN_...` tem o `main.pdf` daquela versão; "
                        "`alteracoes.diff` mostra o que mudou no `main.tex` em relação à anterior.\n", encoding="utf-8")
    linha = f"\n## {dest.name}\n\n{a.resumo}\n"
    if figs_mudaram:
        linha += f"\nFiguras novas ou alteradas: {', '.join(figs_mudaram)}\n"
    with hist.open("a", encoding="utf-8") as f:
        f.write(linha)
    print(dest)


if __name__ == "__main__":
    main()
