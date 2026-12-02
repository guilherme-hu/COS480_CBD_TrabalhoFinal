"""Gera main.pptx a partir do main.pdf: um slide por página, como imagem, com as notas do apresentador.

O LaTeX é a fonte; o PPTX só acompanha. Cada slide do PPTX é a página do PDF renderizada,
então o visual é idêntico, mas o texto não é editável no PowerPoint (para mudar, edite o
main.tex e gere de novo). As notas saem de uma segunda compilação com \\def\\COMNOTAS{}
(ver o início do main.tex).

Uso: python docs/apresentacao/_build/gerar_pptx.py   (depois do compilar.sh; precisa de python-pptx)
"""
import io
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz
from pptx import Presentation
from pptx.util import Emu, Inches

DECK = Path(__file__).resolve().parents[1]
MARCA = 'NOTA§'
DPI = 300                      # página de 6,3": ~1900 px de largura, nítido num projetor Full HD


def notas_por_slide():
    """Compila com as notas ligadas numa pasta ASCII e devolve [nota do slide 1, ...]."""
    tex = Path(os.environ.get('APPDATA', '')) / 'TinyTeX/bin/windows'
    env = dict(os.environ, PATH=f'{tex}{os.pathsep}{os.environ["PATH"]}')
    with tempfile.TemporaryDirectory(prefix='slides_notas_') as tmp:
        shutil.copytree(DECK, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns('versoes', '_prototipos'))
        cmd = ['pdflatex', '-interaction=nonstopmode', '-jobname=notas', r'\def\COMNOTAS{}\input{main}']
        for _ in range(2):
            subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, check=False)
        notas = []
        with fitz.open(Path(tmp) / 'notas.pdf') as doc:      # fechar antes de apagar a pasta (Windows)
            for page in doc:
                texto = ' '.join(page.get_text().split())
                if texto.startswith(MARCA):
                    notas[-1] = texto.removeprefix(MARCA).strip()
                else:
                    notas.append('')
        return notas


def main():
    pdf = fitz.open(DECK / 'main.pdf')
    notas = notas_por_slide()
    if len(notas) != pdf.page_count:
        raise SystemExit(f'notas para {len(notas)} slides, mas o PDF tem {pdf.page_count}: recompile o deck')
    prs = Presentation()
    # tamanho widescreen padrão do PowerPoint (13,33" × 7,5"), com a proporção do PDF
    w, h = pdf[0].rect.width, pdf[0].rect.height
    prs.slide_width = Inches(13.333)
    prs.slide_height = Emu(int(prs.slide_width * h / w))
    vazio = prs.slide_layouts[6]
    for page, nota in zip(pdf, notas):
        png = io.BytesIO(page.get_pixmap(dpi=DPI).tobytes('png'))
        slide = prs.slides.add_slide(vazio)
        slide.shapes.add_picture(png, 0, 0, prs.slide_width, prs.slide_height)
        if nota:
            slide.notes_slide.notes_text_frame.text = nota
    prs.save(DECK / 'main.pptx')
    print(f'ok: {DECK / "main.pptx"} ({pdf.page_count} slides, {sum(1 for n in notas if n)} com notas)')


if __name__ == '__main__':
    main()
