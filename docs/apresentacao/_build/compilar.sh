#!/usr/bin/env bash
# Compila o deck numa pasta temporária (caminho ASCII) e copia o PDF de volta.
# Uso: bash compilar.sh [pasta_do_deck]   (padrão: pasta atual; precisa do TinyTeX)
set -e
export PATH="$APPDATA/TinyTeX/bin/windows:$PATH"
SRC="${1:-$(pwd)}"
B="${TEXBUILD:-$TEMP/slides_tex}"
mkdir -p "$B"
cp -r "$SRC"/. "$B"/
cd "$B"
pdflatex -interaction=nonstopmode -halt-on-error main.tex > /dev/null || { grep -n -A3 "^!" main.log; exit 1; }
[ -f references.bib ] && bibtex main > /dev/null || true
pdflatex -interaction=nonstopmode main.tex > /dev/null
pdflatex -interaction=nonstopmode main.tex > /dev/null
grep -E "undefined|Citation" main.log | sort -u || true
cp main.pdf "$SRC/main.pdf"
echo "ok: $SRC/main.pdf"
# cópia na raiz do repositório, onde o professor abre
ROOT="$(git -C "$SRC" rev-parse --show-toplevel)"
cp main.pdf "$ROOT/apresentacao.pdf"
echo "ok: $ROOT/apresentacao.pdf"
# PPTX que acompanha o PDF (imagem por slide + notas). Sem python-pptx, só avisa.
PYTHONUTF8=1 python "$SRC/_build/gerar_pptx.py" || echo "aviso: main.pptx não foi gerado (pip install python-pptx)"
