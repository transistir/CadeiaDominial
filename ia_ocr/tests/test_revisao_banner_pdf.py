"""Banner da revisão publica o PDF original (homologação).

O selo "ver a página N" do formulário passa a abrir o PDF original do job
(``servir_documento_digital``) em ``#page=N``: o banner publica a URL dele
(``data-url-pdf``) para o JS ler e ganha o link "Ver o PDF original". O
``data-url-texto`` e o link do texto lido continuam lá — são o fallback do
JS sem a URL do PDF.
"""

import re
from django.urls import reverse

from .test_revisao_formulario_view_base import RevisaoFormularioBase


class BannerPdfOriginalTest(RevisaoFormularioBase):
    def _url_pdf(self):
        return reverse('servir_documento_digital', kwargs={
            'tis_id': self.imovel.terra_indigena_id.pk,
            'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk,
            'arquivo_id': self.job.documento_digital_id,
        })

    def _banner(self):
        html = self.client.get(self.url_ato(0)).content.decode()
        inicio = html.index('id="ia-revisao-banner"')
        return html[inicio:html.index('</section>', inicio)]

    def test_banner_publica_a_url_do_pdf_do_arquivo_do_job(self):
        self.assertIn('data-url-pdf="%s"' % self._url_pdf(), self._banner())

    def test_link_ver_o_pdf_original_aponta_para_o_arquivo_do_job(self):
        correspondencia = re.search(
            r'<a href="([^"]+)" target="_blank" rel="noopener">'
            r'Ver o PDF original</a>',
            self._banner(),
        )

        self.assertIsNotNone(correspondencia)
        self.assertEqual(correspondencia.group(1), self._url_pdf())

    def test_data_url_texto_e_link_do_texto_continuam_no_banner(self):
        banner = self._banner()

        self.assertIn('data-url-texto=', banner)
        self.assertIn('Abrir o texto lido do documento', banner)
