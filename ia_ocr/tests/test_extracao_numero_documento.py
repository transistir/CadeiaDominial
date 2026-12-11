"""Testes de número do documento na resposta da extração."""

from copy import deepcopy

from django.test import TestCase, override_settings

from ia_ocr import estados, services

from .test_extracao_services import CONFIG_EXTRACAO, ExtracaoFixtureMixin


V1_2 = 'umbelino-extracao-matricula-v1.2'


@override_settings(**CONFIG_EXTRACAO)
class NumeroDocumentoTest(ExtracaoFixtureMixin, TestCase):
    def test_numero_extraido_fica_so_no_payload_enriquecido(self):
        self.envelope['meta'] = {
            'numero_extraido': {'raw': 'Nº 14905', 'normalized': '14905'},
        }
        original = deepcopy(self.envelope['extracao'])

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertEqual(
            extracao.payload['meta']['numero_extraido'],
            self.envelope['meta']['numero_extraido'],
        )
        self.assertEqual(extracao.payload_servico, original)
        self.assertEqual(extracao.schema_version, V1_2)

    def test_numero_extraido_nulo_nao_persiste(self):
        self.envelope['meta'] = {
            'numero_extraido': {'raw': None, 'normalized': None},
        }
        original = deepcopy(self.envelope['extracao'])

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertNotIn('numero_extraido', extracao.payload.get('meta', {}))
        self.assertEqual(extracao.payload_servico, original)
        self.assertEqual(extracao.schema_version, V1_2)

    def test_numero_extraido_com_raw_nulo_persiste_normalized(self):
        numero_extraido = {'raw': None, 'normalized': '14905'}
        self.envelope['meta'] = {'numero_extraido': numero_extraido}

        extracao = services.solicitar_extracao(self.job, self.usuario)

        self.assertEqual(
            extracao.payload['meta']['numero_extraido'], numero_extraido,
        )

    def test_numero_extraido_vazio_nao_persiste(self):
        self.envelope['meta'] = {
            'numero_extraido': {'raw': '  ', 'normalized': ''},
        }

        extracao = services.solicitar_extracao(self.job, self.usuario)

        self.assertNotIn('numero_extraido', extracao.payload.get('meta', {}))

    def test_numero_ausente_com_revisao_persiste_resposta_v1_2(self):
        numero = self.envelope['extracao']['document']['numero']
        numero.update(
            raw=None,
            normalized=None,
            requer_revisao=True,
            evidencia={'pagina': 1, 'trecho': 'Número ausente'},
        )
        self.envelope['extracao']['meta'].pop('numero_extraido', None)

        extracao = services.solicitar_extracao(self.job, self.usuario)

        self.assertEqual(extracao.schema_version, V1_2)
        self.assertTrue(
            extracao.campos.get(chave='/document/numero').requer_revisao,
        )
        self.assertNotIn('numero_extraido', extracao.payload.get('meta', {}))
        self.assertEqual(self.job.status, estados.EXTRAIDO)
