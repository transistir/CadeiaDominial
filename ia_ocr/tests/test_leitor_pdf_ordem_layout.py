"""Ordem de leitura do texto embutido (rótulo em negrito antes do valor).

Bug da homologação: em transcrições digitadas (PDF com camada de texto),
o ``extract_text()`` padrão do pypdf percorre o fluxo de conteúdo em vez
da geometria — o rótulo em negrito, desenhado como span separado,
("DO ADQUIRENTE:") sai depois dos nomes (ou em linha própria), fora da
ordem de leitura. O modo ``layout`` usa a posição na página e devolve
"DO ADQUIRENTE: João da Silva, ..." — o rótulo ANTES do valor.

O PDF de teste é uma fixture versionada em
``ia_ocr/tests/fixtures/transcricao_rotulo_negrito.pdf`` (sem dado real,
gerado uma vez com reportlab: nomes em Helvetica normal desenhados antes
no fluxo de conteúdo, rótulo em Helvetica-Bold desenhado depois, à
esquerda dos nomes na geometria — a mesma estrutura do documento real da
transcrição 38.213 de Dourados).
"""

import os
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from ia_ocr.leitor_pdf import inspecionar_pdf

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'transcricao_rotulo_negrito.pdf'
TEXTO_ESPERADO = 'DO ADQUIRENTE: João da Silva, Maria Souza, José'


@override_settings(OCR_TEXTO_EMBUTIDO_MIN_CHARS_PAGINA=200)
class OrdemLayoutTextoEmbutidoTests(SimpleTestCase):
    def _texto(self):
        inspecao = inspecionar_pdf(
            str(FIXTURE),
            max_bytes=settings.OCR_MAX_BYTES,
            max_paginas=settings.OCR_MAX_PAGINAS,
            ler_texto=True,
        )
        self.assertTrue(inspecao.texto_por_pagina)
        return inspecao.texto_por_pagina[0]

    def test_rotulo_negrito_vem_antes_do_valor_na_mesma_linha(self):
        """O rótulo em negrito é span separado no fluxo de conteúdo: a
        leitura em ordem de layout o coloca ANTES do valor, na mesma linha
        (o modo padrão o joga para o fim/linha própria)."""
        texto = self._texto()

        self.assertIn(TEXTO_ESPERADO, texto)
        self.assertLess(texto.index('DO ADQUIRENTE:'), texto.index('João da Silva'))

    def test_texto_sem_linhas_vazias_artificiais(self):
        texto = self._texto()

        self.assertNotIn('  ', texto)
        for linha in texto.splitlines():
            self.assertEqual(linha, linha.strip())

    def test_fixture_existe_e_e_pequena(self):
        self.assertTrue(FIXTURE.is_file())
        self.assertLess(os.path.getsize(FIXTURE), 10_000)
