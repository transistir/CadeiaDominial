""""Extrair novamente" no banner da revisão e "Sair da revisão".

O banner do ato em revisão ganha o POST de reextração — a MESMA rota
``extrair_campos_ocr`` — quando o job está em ``extraido``/``revisado``
(estados em que o serviço aceita reextração; os demais nem renderizam o
banner, porque a entrada da revisão redireciona). O link de volta ao
documento passa a se chamar "Sair da revisão", com confirmação de atos não
salvos ligada no JS da revisão; a página do ato descartado (que não carrega
esse JS) pede a mesma confirmação inline.
"""

from copy import deepcopy

from django.test import SimpleTestCase, override_settings
from django.template.loader import render_to_string
from django.urls import reverse

from dominial.models import Lancamento
from ia_ocr import estados
from ia_ocr.models import OcrJob

from .test_revisao_formulario_view_base import (
    RevisaoFormularioBase, post_do_html,
)

MENSAGEM_REEXTRAIR = (
    'Extrair novamente? A extração atual será substituída: '
    'alterações não salvas e atos marcados como "não lançar" '
    'serão perdidos. Os atos já salvos não serão duplicados.'
)
MENSAGEM_SAIR = 'Os atos não salvos serão perdidos. Deseja sair?'


@override_settings(EXTRACAO_HTTP_TIMEOUT_SECONDS=30)
class ReextrairNoBannerTest(RevisaoFormularioBase):
    """O POST de reextração aparece no banner só no estado de revisão."""

    def url_extrair(self):
        return reverse('extrair_campos_ocr', kwargs=self.kwargs())

    def test_banner_extraido_mostra_o_form_de_reextrair(self):
        html = self.client.get(self.url_ato(0)).content.decode()

        self.assertIn('Extrair novamente', html)
        self.assertIn('id="ia-reextrair-form"', html)
        self.assertIn('method="post"', html)
        self.assertIn(f'action="{self.url_extrair()}"', html)
        self.assertIn('name="csrfmiddlewaretoken"', html)

    def test_banner_revisado_mostra_o_form_de_reextrair(self):
        OcrJob.objects.filter(pk=self.job.pk).update(status=estados.REVISADO)

        html = self.client.get(self.url_ato(0)).content.decode()

        self.assertIn('Extrair novamente', html)
        self.assertIn(f'action="{self.url_extrair()}"', html)

    def test_banner_importado_nem_renderiza_o_form(self):
        OcrJob.objects.filter(pk=self.job.pk).update(status=estados.IMPORTADO)

        resposta = self.client.get(self.url_ato(0))

        self.assertRedirects(
            resposta, self.url_documento(), fetch_redirect_response=False,
        )

    def test_banner_concluido_nem_renderiza_o_form(self):
        OcrJob.objects.filter(pk=self.job.pk).update(status=estados.CONCLUIDO)

        resposta = self.client.get(self.url_ato(0))

        self.assertRedirects(
            resposta,
            reverse('texto_job_ocr', kwargs=self.kwargs()),
            fetch_redirect_response=False,
        )


class FlagDoBannerTest(SimpleTestCase):
    """``pode_reextrair``/``url_reextrair`` controlam o form no template."""

    def _html(self, **extras):
        revisao_ia = {
            'indice': 0, 'extracao_id': 1, 'posicao': 1, 'total': 3,
            'rotulo': 'R1', 'salvos': 0, 'atos': [],
            'url_texto': '/texto/', 'url_pdf': '/pdf/',
            'url_documento': '/doc/',
        }
        revisao_ia.update(extras)
        return render_to_string(
            'ia_ocr/_revisao_banner.html', {'revisao_ia': revisao_ia},
        )

    def test_sem_pode_reextrair_o_form_nao_existe(self):
        html = self._html(pode_reextrair=False)

        self.assertNotIn('ia-reextrair-form', html)
        self.assertNotIn('Extrair novamente', html)

    def test_com_pode_reextrair_o_form_aponta_para_a_rota_da_extracao(self):
        html = self._html(
            pode_reextrair=True, url_reextrair='/dominial/ocr-job/x/extrair/',
        )

        self.assertIn('id="ia-reextrair-form"', html)
        self.assertIn('method="post"', html)
        self.assertIn(
            'action="/dominial/ocr-job/x/extrair/"', html,
        )
        self.assertIn('Extrair novamente', html)


class SairDaRevisaoNoBannerTest(RevisaoFormularioBase):
    """"Voltar ao documento" vira "Sair da revisão" com confirmação no JS."""

    def test_link_sair_da_revisao_substitui_voltar_ao_documento(self):
        html = self.client.get(self.url_ato(0)).content.decode()

        self.assertIn('id="ia-sair-revisao"', html)
        self.assertIn('Sair da revisão', html)
        self.assertNotIn('Voltar ao documento', html)

    def test_a_pagina_da_revisao_carrega_o_js_das_confirmacoes(self):
        # A confirmação do "Sair da revisão" é ligada no JS da revisão (texto
        # único com o "Cancelar" do formulário): sem o script, sem pergunta.
        html = self.client.get(self.url_ato(0)).content.decode()

        self.assertIn('ocr_revisao_formulario.js', html)


class SairDaRevisaoNoAtoDescartadoTest(RevisaoFormularioBase):
    """A página do ato descartado usa o MESMO rótulo e a MESMA pergunta.

    Ela não carrega o JS da revisão — o confirm é inline no template, com o
    texto exato da constante do JS.
    """

    def _descartar(self, indice):
        pagina = self.client.get(self.url_ato(indice))
        self.client.post(
            self.url_ato(indice), post_do_html(pagina, _descartar_ato='1'),
        )

    def test_pagina_do_descartado_pede_a_mesma_confirmacao(self):
        self._descartar(1)

        html = self.client.get(self.url_ato(1)).content.decode()

        self.assertIn('Sair da revisão', html)
        self.assertNotIn('Voltar ao documento', html)
        self.assertIn(f"confirm('{MENSAGEM_SAIR}')", html)

    def test_pagina_do_descartado_nao_e_o_formulario_do_ato(self):
        self._descartar(1)

        resposta = self.client.get(self.url_ato(1))

        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn('name="tipo_lancamento"', resposta.content.decode())
        self.assertEqual(Lancamento.objects.count(), 0)
