"""Banner da revisão com DOIS grupos: bloqueios × avisos (#332)."""

from copy import deepcopy
from types import SimpleNamespace

from django.test import SimpleTestCase

from ia_ocr.revisao_ato.banner import numero_divergente

from .payloads_extracao import payload_registro
from .test_revisao_formulario_view_base import RevisaoFormularioBase


def _grupo(html, classe):
    """Conteúdo do ``<ul class="classe">`` do banner (sem estilo)."""
    inicio = html.index(f'class="{classe}"')
    fim = html.index('</ul>', inicio)
    return html[inicio:fim]


def _banner(html):
    inicio = html.index('id="ia-revisao-banner"')
    fim = html.index('</section>', inicio)
    return html[inicio:fim]


class NumeroDivergenteTest(SimpleTestCase):
    def test_helper_cobre_valor_chave_e_nulos(self):
        documento = SimpleNamespace(numero='M237')
        casos = (
            (
                {'meta': {'numero_extraido': {
                    'raw': ' Nº 14905 ', 'normalized': '14905',
                }}},
                {'numero_divergente': {
                    'cadastro': 'M237', 'extraido': 'Nº 14905',
                }},
            ),
            ({'meta': {}}, {}),
            ({'meta': {'numero_extraido': {
                'raw': None, 'normalized': None,
            }}}, {}),
        )
        for payload, esperado in casos:
            with self.subTest(payload=payload):
                self.assertEqual(
                    numero_divergente(SimpleNamespace(payload=payload), documento),
                    esperado,
                )

    def test_numero_sugerido_remove_ponto_e_zero_a_esquerda(self):
        documento = SimpleNamespace(numero='M237')
        payload = {'meta': {'numero_extraido': {
            'raw': '1.234', 'normalized': '1.234',
        }}}

        self.assertEqual(
            numero_divergente(SimpleNamespace(payload=payload), documento),
            {'numero_divergente': {'cadastro': 'M237', 'extraido': '1234'}},
        )


class BannerGruposTest(RevisaoFormularioBase):
    def test_numero_divergente_aparece_no_banner_sem_chave_tecnica(self):
        self.extracao.payload['meta'] = {
            'numero_extraido': {'raw': 'Nº 14905', 'normalized': '14905'},
        }
        self.extracao.save(update_fields=['payload'])

        resposta = self.client.get(self.url_ato(0))
        self.assertEqual(
            resposta.context['revisao_ia']['numero_divergente'],
            {'cadastro': 'M237', 'extraido': 'Nº 14905'},
        )
        html = resposta.content.decode()
        banner = _banner(html)

        self.assertIn(
            'O número lido do documento (Nº 14905) difere do número do cadastro (M237).',
            banner,
        )
        self.assertIn(
            'Vale o número do cadastro; confira o documento.',
            banner,
        )
        self.assertNotIn('/document/', banner)
        self.assertNotIn('numero_extraido', banner)
        self.assertNotIn('normalized', banner)

    def test_numero_divergente_faz_fallback_para_normalized(self):
        for numero in (
            {'normalized': '14905'},
            {'raw': None, 'normalized': '14905'},
        ):
            with self.subTest(numero=numero):
                self.extracao.payload['meta'] = {
                    'numero_extraido': numero,
                }
                self.extracao.save(update_fields=['payload'])

                banner = _banner(self.client.get(self.url_ato(0)).content.decode())

                self.assertIn(
                    'O número lido do documento (14905) difere do número do cadastro (M237).',
                    banner,
                )
                self.assertNotIn('numero_extraido', banner)
                self.assertNotIn('normalized', banner)

    def test_numero_divergente_nulo_nao_mostra_alerta(self):
        self.extracao.payload['meta'] = {
            'numero_extraido': {'raw': None, 'normalized': None},
        }
        self.extracao.save(update_fields=['payload'])

        resposta = self.client.get(self.url_ato(0))

        self.assertNotIn('numero_divergente', resposta.context['revisao_ia'])
        self.assertNotIn('O número lido do documento', _banner(
            resposta.content.decode(),
        ))

    def test_sem_numero_divergente_nao_mostra_alerta(self):
        resposta = self.client.get(self.url_ato(0))
        self.assertNotIn('numero_divergente', resposta.context['revisao_ia'])
        banner = _banner(resposta.content.decode())

        self.assertNotIn('O número lido do documento', banner)

    def _com_area_em_alqueires(self, *, inicio_sem_data=False):
        payload = self._payload_de_tres_atos()
        payload['acts'] = [deepcopy(payload['acts'][0])]
        ato = payload['acts'][0]
        ato['area'] = {
            **self._campo('12.50', 'área 12,50 alqueires'),
            'unidade': 'alqueires', 'raw': '12,50 alqueires',
        }
        if inicio_sem_data:
            ato['tipo_sugerido'] = self._campo('inicio_matricula', 'M237')
            ato['rotulo'] = self._campo('M-237', 'M237')
            ato['data'] = self._campo(None, None)
        self.job.extracoes.all().delete()
        self.extracao = self._aberta(payload)
        return ato

    def test_area_bloqueante_fica_so_no_grupo_de_bloqueios(self):
        self._com_area_em_alqueires()

        html = self.client.get(self.url_ato(0)).content.decode()

        bloqueios = _grupo(html, 'ia-revisao-bloqueios')
        self.assertIn('12,5 alqueires no documento', bloqueios)
        self.assertIn('ia-revisao-descarte-area', bloqueios)
        # Não há grupo de avisos (ou ele não repete a pendência da área).
        if 'ia-revisao-avisos' in html:
            self.assertNotIn('Área', _grupo(html, 'ia-revisao-avisos'))

    def test_informativos_do_prefill_ficam_no_grupo_de_avisos(self):
        html = self.client.get(self.url_ato(0)).content.decode()

        bloqueios = (
            _grupo(html, 'ia-revisao-bloqueios')
            if 'ia-revisao-bloqueios' in html else ''
        )
        avisos = _grupo(html, 'ia-revisao-avisos')
        self.assertIn('CPF/RG das partes', avisos)
        self.assertNotIn('CPF/RG das partes', bloqueios)

    def test_avisos_da_revisao_entram_no_grupo_de_avisos(self):
        self.tipo_registro.requer_forma = True
        self.tipo_registro.save(update_fields=['requer_forma'])

        html = self.client.get(self.url_ato(0)).content.decode()

        avisos = _grupo(html, 'ia-revisao-avisos')
        self.assertIn('forma', avisos)
        self.assertIn('Campo recomendado', avisos)
        self.assertNotIn('/acts/', avisos)

    def test_abertura_sem_data_aparece_no_get(self):
        self._com_area_em_alqueires(inicio_sem_data=True)

        html = self.client.get(self.url_ato(0)).content.decode()

        bloqueios = _grupo(html, 'ia-revisao-bloqueios')
        self.assertIn('Informe a data do ato de abertura', bloqueios)

    def test_reenvio_recusado_mostra_so_o_que_falta(self):
        self._com_area_em_alqueires(inicio_sem_data=True)

        resposta = self.salvar(0, area='0.012')

        self.assertEqual(resposta.status_code, 200)
        html = resposta.content.decode()
        bloqueios = _grupo(html, 'ia-revisao-bloqueios')
        self.assertNotIn('12,5 alqueires no documento', bloqueios)
        self.assertIn('Informe a data do ato de abertura', bloqueios)

    def test_reenvio_recusado_preserva_informativos_do_prefill(self):
        recusa = self.salvar(0, tipo_lancamento='')

        self.assertEqual(recusa.status_code, 200)
        avisos = _grupo(recusa.content.decode(), 'ia-revisao-avisos')
        self.assertIn('CPF/RG das partes', avisos)

    def test_area_invalida_no_reenvio_mantem_checkbox_de_descarte(self):
        self._com_area_em_alqueires()
        antes = self.contagens()

        resposta = self.salvar(0, area='1.000')

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.contagens(), antes)
        bloqueios = _grupo(resposta.content.decode(), 'ia-revisao-bloqueios')
        self.assertIn('ia-revisao-descarte-area', bloqueios)

    def test_checkbox_de_descarte_sobrevive_ao_reenvio(self):
        self._com_area_em_alqueires(inicio_sem_data=True)

        recusa = self.salvar(0, area='')
        self.assertEqual(recusa.status_code, 200)
        self.assertIn(
            'ia-revisao-descarte-area',
            _grupo(recusa.content.decode(), 'ia-revisao-bloqueios'),
        )

        descartada = self.salvar(0, area='', descartar_area='1')
        self.assertEqual(descartada.status_code, 200)
        html = descartada.content.decode()
        avisos = _grupo(html, 'ia-revisao-avisos')
        self.assertIn('descartada pelo revisor', avisos)
        self.assertIn('ia-revisao-descarte-area', avisos)
        self.assertIn('checked', avisos)
        self.assertNotIn(
            '12,5 alqueires no documento',
            _grupo(html, 'ia-revisao-bloqueios'),
        )

    def test_nenhuma_chave_tecnica_no_banner(self):
        self._com_area_em_alqueires(inicio_sem_data=True)

        html = self.client.get(self.url_ato(0)).content.decode()

        self.assertNotIn('/acts/', _banner(html))

    def test_lidos_sem_campo_nao_sao_deduplicados(self):
        html = self.client.get(self.url_ato(0)).content.decode()

        avisos = _grupo(html, 'ia-revisao-avisos')
        self.assertIn('CPF/RG das partes', avisos)
        self.assertIn('Valor da transação', avisos)

    def test_data_da_origem_convive_com_cpf_rg(self):
        payload = self._payload_de_tres_atos()
        payload['acts'][0]['origem'] = {
            'tipo_documento': self._campo('matricula', 'MATRÍCULA Nº 42.718'),
            'numero': self._campo('M42.718', '42.718'),
            'data': self._campo('2019-01-01', '1º de janeiro de 2019'),
        }
        self.job.extracoes.all().delete()
        self.extracao = self._aberta(payload)

        html = self.client.get(self.url_ato(0)).content.decode()

        avisos = _grupo(html, 'ia-revisao-avisos')
        self.assertIn('Data da origem', avisos)
        self.assertIn('CPF/RG das partes', avisos)

    def test_descarte_nao_efetivo_nao_afirma_descarte(self):
        self._com_area_em_alqueires(inicio_sem_data=True)

        resposta = self.salvar(0, area='0.012', descartar_area='1')

        self.assertEqual(resposta.status_code, 200)
        html = resposta.content.decode()
        avisos = (
            _grupo(html, 'ia-revisao-avisos')
            if 'ia-revisao-avisos' in html else ''
        )
        self.assertNotIn('descartada pelo revisor', avisos)

    def test_area_invalida_mostra_mensagem_do_parser(self):
        self._com_area_em_alqueires()

        resposta = self.salvar(0, area='1.000')

        self.assertEqual(resposta.status_code, 200)
        bloqueios = _grupo(resposta.content.decode(), 'ia-revisao-bloqueios')
        self.assertIn('Área ambígua', bloqueios)
        self.assertIn('ia-revisao-descarte-area', bloqueios)

    def test_area_vazia_mostra_texto_do_prefill(self):
        self._com_area_em_alqueires()

        resposta = self.salvar(0, area='')

        self.assertEqual(resposta.status_code, 200)
        bloqueios = _grupo(resposta.content.decode(), 'ia-revisao-bloqueios')
        self.assertIn('12,5 alqueires no documento', bloqueios)


class BannerSemRascunhoTest(RevisaoFormularioBase):
    def test_payload_limpo_nao_inventa_bloqueio(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['partes'] = []
        payload['acts'][0].pop('valor_transacao', None)
        self.job.extracoes.all().delete()
        self.extracao = self._aberta(payload)

        html = self.client.get(self.url_ato(0)).content.decode()

        self.assertNotIn('ia-revisao-bloqueios', html)
