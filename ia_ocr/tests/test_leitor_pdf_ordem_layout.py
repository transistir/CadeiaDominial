"""Ordem de leitura do texto embutido (spans em negrito fora de ordem).

Bug da homologação: em transcrições digitadas (PDF com camada de texto),
o ``extract_text()`` padrão do pypdf percorre o fluxo de conteúdo em vez
da geometria — um rótulo em negrito desenhado como span separado ("DO
ADQUIRENTE:") cai em linha própria ou colado ao trecho anterior
("Pedro Cuenca, JoséDO ADQUIRENTE:"), fora da ordem de leitura. O modo
``layout`` usa a posição na página e mantém o rótulo na linha certa.

O PDF sintético é gerado com reportlab: nome em fonte normal e rótulo em
Helvetica-Bold como stream separado na mesma linha (sem dado real).
"""

import io
import os
import unittest

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from ia_ocr.leitor_pdf import inspecionar_pdf

try:
    from reportlab.pdfgen import canvas

    REPORTLAB_DISPONIVEL = True
except ImportError:  # pragma: no cover - ambiente sem reportlab
    REPORTLAB_DISPONIVEL = False


def _pdf_transcricao_sintetica():
    """Uma página: nome + rótulo em negrito (stream separado) na mesma
    linha, e a linha seguinte completa. Preenche o mínimo de texto
    exigido pelo limiar de página."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(595, 842))
    linhas = [
        'Transcrição de Matrícula sintética para teste de leitura.',
        'Cartório do registro imobiliário desta comarca.',
    ]
    y = 780
    for linha in linhas:
        c.setFont('Helvetica', 10)
        c.drawString(72, y, linha)
        y -= 15

    # A linha do bug: nome e rótulo em negrito em coluna própria.
    c.setFont('Helvetica', 10)
    c.drawString(72, y, 'Pedro Cuenca, José')
    c.setFont('Helvetica-Bold', 10)
    c.drawString(200, y, 'DO ADQUIRENTE:')
    c.setFont('Helvetica', 10)
    c.drawString(72, y - 15, 'DO ADQUIRENTE: João da Silva')
    y -= 30

    # Texto de preenchimento para atingir o limiar de texto embutido.
    enchimento = (' '.join(['conteúdo de preenchimento'] * 8) + ' ') * 10
    c.setFont('Helvetica', 10)
    for pedaco in (enchimento[i:i + 90] for i in range(0, len(enchimento), 90)):
        c.drawString(72, y, pedaco.strip())
        y -= 15
    c.save()
    buffer.seek(0)
    return buffer.getvalue()


@unittest.skipUnless(REPORTLAB_DISPONIVEL, 'reportlab indisponível')
@override_settings(OCR_TEXTO_EMBUTIDO_MIN_CHARS_PAGINA=200)
class OrdemLayoutTextoEmbutidoTests(SimpleTestCase):
    def setUp(self):
        import tempfile

        fd, caminho = tempfile.mkstemp(suffix='.pdf')
        with os.fdopen(fd, 'wb') as arquivo:
            arquivo.write(_pdf_transcricao_sintetica())
        self.caminho = caminho
        self.addCleanup(os.unlink, caminho)

    def test_rotulo_negrito_fica_na_linha_do_nome(self):
        """O rótulo em negrito não pode virar linha própria nem se colar
        a outra palavra: fica na linha de que faz parte, na ordem
        visual. Comparado ao modo padrão, que o quebra."""
        inspecao = inspecionar_pdf(
            self.caminho,
            max_bytes=settings.OCR_MAX_BYTES,
            max_paginas=settings.OCR_MAX_PAGINAS,
            ler_texto=True,
        )
        self.assertTrue(inspecao.texto_por_pagina)
        texto = inspecao.texto_por_pagina[0]
        self.assertIn('Pedro Cuenca, José DO ADQUIRENTE:', texto)
        self.assertIn('DO ADQUIRENTE: João da Silva', texto)
        # A ordem de leitura preservada: o rótulo vem depois do nome,
        # nunca ANTES dele na mesma linha.
        indice_nome = texto.index('Pedro Cuenca, José')
        indice_rotulo = texto.index('DO ADQUIRENTE:')
        self.assertLess(indice_nome, indice_rotulo)

    def test_sem_linhas_vazias_artificiais(self):
        inspecao = inspecionar_pdf(
            self.caminho,
            max_bytes=settings.OCR_MAX_BYTES,
            max_paginas=settings.OCR_MAX_PAGINAS,
            ler_texto=True,
        )
        texto = inspecao.texto_por_pagina[0]
        self.assertNotIn('  ', texto)
        for linha in texto.splitlines():
            self.assertEqual(linha, linha.strip())
