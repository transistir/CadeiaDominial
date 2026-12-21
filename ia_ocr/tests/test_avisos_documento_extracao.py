"""Avisos do documento vindos do envelope do /v1/extract na revisão.

O envelope do ocr-service traz ``motivos`` e ``atos_nao_extraidos`` fora do
A3. Eles são persistidos só no ``payload`` enriquecido (nunca em
``payload_servico``) e mostrados no banner da revisão como aviso do
documento, visível em todos os atos.
"""

from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase, override_settings

from ia_ocr import estados, services
from ia_ocr.formulario import prefill_do_ato
from ia_ocr.revisao_ato.banner import avisos_do_documento, grupos_do_banner

from .test_extracao_services import CONFIG_EXTRACAO, ExtracaoFixtureMixin
from .test_revisao_formulario_view_base import RevisaoFormularioBase


def _banner(html):
    inicio = html.index('id="ia-revisao-banner"')
    fim = html.index('</section>', inicio)
    return html[inicio:fim]


class AvisosDoDocumentoHelperTest(SimpleTestCase):
    def _extracao(self, meta):
        return SimpleNamespace(payload={'meta': meta})

    def test_motivos_verbatim_e_atos_resumidos_por_motivo(self):
        extracao = self._extracao({
            'motivos': [
                'atos 21–46 não extraídos: limite de atos',
                'identificamos só 1 ato; se houver mais, coloque cada '
                'marcador no início da linha',
            ],
            'atos_nao_extraidos': [
                {'ordem': 3, 'motivo': 'ato_vazio'},
                {'ordem': 4, 'motivo': 'prazo_do_job'},
                {'ordem': 5, 'motivo': 'ato_vazio'},
                {'ordem': 6, 'motivo': 'codigo_desconhecido'},
            ],
        })

        self.assertEqual(avisos_do_documento(extracao), [
            'atos 21–46 não extraídos: limite de atos',
            'identificamos só 1 ato; se houver mais, coloque cada '
            'marcador no início da linha',
            'Atos 3, 5 não extraídos: sem campos extraídos',
            'Ato 4 não extraído: tempo esgotado',
            'Ato 6 não extraído: codigo_desconhecido',
        ])

    def test_faixas_consecutivas_viram_intervalo(self):
        extracao = self._extracao({
            'atos_nao_extraidos': [
                {'ordem': 22, 'motivo': 'limite_de_atos'},
                {'ordem': 21, 'motivo': 'limite_de_atos'},
                {'ordem': 23, 'motivo': 'limite_de_atos'},
                {'ordem': 25, 'motivo': 'limite_de_atos'},
            ],
        })

        self.assertEqual(avisos_do_documento(extracao), [
            'Atos 21–23, 25 não extraídos: limite de atos atingido',
        ])

    def test_mapeia_codigos_conhecidos_e_desconhecido(self):
        casos = {
            'ato_vazio': 'sem campos extraídos',
            'erro_provedor': 'falha na leitura automática',
            'erro_interno': 'falha na leitura automática',
            'prazo_do_job': 'tempo esgotado',
            'limite_de_atos': 'limite de atos atingido',
            'codigo_futuro': 'codigo_futuro',
        }
        for codigo, descricao in casos.items():
            with self.subTest(codigo=codigo):
                extracao = self._extracao({
                    'atos_nao_extraidos': [
                        {'ordem': 7, 'motivo': codigo},
                    ],
                })
                self.assertEqual(
                    avisos_do_documento(extracao),
                    [f'Ato 7 não extraído: {descricao}'],
                )

    def test_deduplica_mantendo_ordem_estavel(self):
        extracao = self._extracao({
            'motivos': ['repete', 'repete', 'outro'],
            'atos_nao_extraidos': [
                {'ordem': 1, 'motivo': 'ato_vazio'},
                {'ordem': 3, 'motivo': 'ato_vazio'},
            ],
        })

        self.assertEqual(avisos_do_documento(extracao), [
            'repete',
            'outro',
            'Atos 1, 3 não extraídos: sem campos extraídos',
        ])

    def test_extracao_sem_avisos_devolve_lista_vazia(self):
        for extracao in (
            SimpleNamespace(payload={}),
            SimpleNamespace(payload=None),
            SimpleNamespace(payload={'meta': {}}),
            SimpleNamespace(payload={'meta': {'motivos': [], 'atos_nao_extraidos': []}}),
        ):
            with self.subTest(extracao=extracao):
                self.assertEqual(avisos_do_documento(extracao), [])

    def test_meta_com_tipos_invalidos_e_ignorada(self):
        extracao = self._extracao({
            'motivos': 'não é lista',
            'atos_nao_extraidos': [
                {'ordem': True, 'motivo': 'ato_vazio'},
                {'ordem': '3', 'motivo': 'ato_vazio'},
                {'ordem': 3, 'motivo': '   '},
                {'ordem': 3, 'motivo': 42},
                'não é dict',
            ],
        })

        self.assertEqual(avisos_do_documento(extracao), [])


@override_settings(**CONFIG_EXTRACAO)
class PersistenciaAvisosDocumentoTest(ExtracaoFixtureMixin, TestCase):
    def test_envelope_persiste_avisos_so_no_payload_enriquecido(self):
        self.envelope['motivos'] = [
            'atos 21–46 não extraídos: limite de atos',
            'identificamos só 1 ato; se houver mais, coloque cada '
            'marcador no início da linha',
        ]
        self.envelope['atos_nao_extraidos'] = [
            {'ordem': 3, 'motivo': 'ato_vazio'},
        ]
        self.envelope['requer_revisao'] = True

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertEqual(extracao.payload['meta']['motivos'], [
            'atos 21–46 não extraídos: limite de atos',
            'identificamos só 1 ato; se houver mais, coloque cada '
            'marcador no início da linha',
        ])
        self.assertEqual(
            extracao.payload['meta']['atos_nao_extraidos'],
            [{'ordem': 3, 'motivo': 'ato_vazio'}],
        )
        self.assertNotIn('motivos', extracao.payload_servico)
        self.assertNotIn('atos_nao_extraidos', extracao.payload_servico)
        self.assertNotIn('motivos', extracao.payload)
        self.assertNotIn('atos_nao_extraidos', extracao.payload)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, estados.EXTRAIDO)

    def test_envelope_antigo_nao_cria_chaves_no_meta(self):
        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertNotIn('motivos', extracao.payload.get('meta', {}))
        self.assertNotIn('atos_nao_extraidos', extracao.payload.get('meta', {}))

    def test_dados_invalidos_nao_sao_persistidos(self):
        self.envelope['motivos'] = 'não é lista'
        self.envelope['atos_nao_extraidos'] = [
            {'ordem': True, 'motivo': 'ato_vazio'},
            {'ordem': '3', 'motivo': 'ato_vazio'},
            {'ordem': 3, 'motivo': '   '},
            {'ordem': 3, 'motivo': 42},
            'não é dict',
        ]

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertNotIn('motivos', extracao.payload.get('meta', {}))
        self.assertNotIn('atos_nao_extraidos', extracao.payload.get('meta', {}))

    def test_itens_validos_sao_sanitizados_no_persistir(self):
        self.envelope['motivos'] = [
            '  atos 21–46 não extraídos: limite de atos  ',
            '',
            '   ',
            42,
            None,
        ]
        self.envelope['atos_nao_extraidos'] = [
            {'ordem': 3, 'motivo': ' ato_vazio ', 'extra': 'x'},
            {'ordem': False, 'motivo': 'ato_vazio'},
            {'ordem': 4, 'motivo': '   '},
            {'ordem': 5, 'motivo': 7},
            'não é dict',
        ]

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertEqual(
            extracao.payload['meta']['motivos'],
            ['atos 21–46 não extraídos: limite de atos'],
        )
        self.assertEqual(
            extracao.payload['meta']['atos_nao_extraidos'],
            [{'ordem': 3, 'motivo': 'ato_vazio'}],
        )


class AvisosDoDocumentoNaRevisaoTest(RevisaoFormularioBase):
    def _definir_meta(self, meta):
        self.extracao.payload['meta'] = meta
        self.extracao.save(update_fields=['payload'])

    def test_grupos_do_banner_inclui_avisos_documento(self):
        self._definir_meta({
            'motivos': ['atos 21–46 não extraídos: limite de atos'],
        })
        prefill = prefill_do_ato(self.extracao, 0, self.documento)
        banner = grupos_do_banner(prefill, self.extracao, 0)

        self.assertEqual(
            banner['avisos_documento'],
            ['atos 21–46 não extraídos: limite de atos'],
        )

    def test_aviso_do_documento_aparece_em_todos_os_atos(self):
        self._definir_meta({
            'motivos': ['atos 21–46 não extraídos: limite de atos'],
            'atos_nao_extraidos': [{'ordem': 3, 'motivo': 'ato_vazio'}],
        })

        for indice in (0, 1):
            with self.subTest(indice=indice):
                resposta = self.client.get(self.url_ato(indice))
                self.assertEqual(resposta.status_code, 200)
                banner = _banner(resposta.content.decode())
                self.assertIn('ia-revisao-avisos-documento', banner)
                self.assertIn('Aviso da extração:', banner)
                self.assertIn(
                    'atos 21–46 não extraídos: limite de atos', banner,
                )
                self.assertIn(
                    'Ato 3 não extraído: sem campos extraídos', banner,
                )
                self.assertNotIn('motivos', banner)
                self.assertNotIn('atos_nao_extraidos', banner)

    def test_sem_avisos_nao_renderiza_bloco(self):
        resposta = self.client.get(self.url_ato(0))
        html = resposta.content.decode()

        self.assertNotIn('ia-revisao-avisos-documento', html)
        self.assertNotIn('Aviso da extração:', html)
        self.assertEqual(
            resposta.context['revisao_ia']['avisos_documento'], [],
        )

    def test_aviso_do_documento_escapa_html(self):
        self._definir_meta({
            'motivos': ['<script>alert("xss")</script> & motivo'],
        })

        resposta = self.client.get(self.url_ato(0))
        html = resposta.content.decode()
        banner = _banner(html)

        self.assertIn(
            '&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt; &amp; motivo',
            banner,
        )
        self.assertNotIn('<script>alert("xss")</script>', banner)
