"""Origens por ato do envelope (fase 3.5) na persistência da extração.

O envelope do /v1/extract traz, quando há origens, ``origens_por_ato``: a
lista COMPLETA de origens de cada ato, FORA do A3 (que segue com o objeto
único ``origem`` — a primeira). Padrão do #455 (avisos do documento):
sanitizado e persistido SÓ no ``payload`` enriquecido, dentro de ``meta``,
nunca em ``payload_servico`` nem no topo do ``payload``. Envelope sem o
campo (fase 3.4) não cria a chave.
"""

from django.test import TestCase, override_settings

from ia_ocr import services

from .test_extracao_services import CONFIG_EXTRACAO, ExtracaoFixtureMixin


def _origem(**campos):
    base = {
        'numero': '06.378', 'tipo': 'matricula', 'livro': '2', 'folha': '',
        'data': '2023-11-23',
        'cartorio': 'REGISTRO DE IMÓVEIS SINTÉTICO', 'evidencia_pagina': 2,
    }
    base.update(campos)
    return base


@override_settings(**CONFIG_EXTRACAO)
class PersistenciaOrigensPorAtoTest(ExtracaoFixtureMixin, TestCase):
    def test_envelope_persiste_origens_so_no_meta_do_payload(self):
        self.envelope['origens_por_ato'] = [
            {
                'ordem_ato': 1,
                'origens': [
                    _origem(),
                    _origem(
                        tipo='transcricao', numero='T5.555', livro='7',
                        folha='44', data=None, evidencia_pagina=3,
                    ),
                ],
            },
            {
                'ordem_ato': 2,
                'origens': [_origem(numero='M12', evidencia_pagina=None)],
            },
        ]

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertEqual(extracao.payload['meta']['origens_por_ato'], [
            {
                'ordem_ato': 1,
                'origens': [
                    {
                        'numero': '06.378', 'tipo': 'matricula', 'livro': '2',
                        'data': '2023-11-23',
                        'cartorio': 'REGISTRO DE IMÓVEIS SINTÉTICO',
                        'evidencia_pagina': 2,
                    },
                    {
                        'numero': 'T5.555', 'tipo': 'transcricao', 'livro': '7',
                        'folha': '44',
                        'cartorio': 'REGISTRO DE IMÓVEIS SINTÉTICO',
                        'evidencia_pagina': 3,
                    },
                ],
            },
            {
                'ordem_ato': 2,
                'origens': [
                    {
                        'numero': 'M12', 'tipo': 'matricula', 'livro': '2',
                        'data': '2023-11-23',
                        'cartorio': 'REGISTRO DE IMÓVEIS SINTÉTICO',
                    },
                ],
            },
        ])
        self.assertNotIn('origens_por_ato', extracao.payload_servico)
        self.assertNotIn('origens_por_ato', extracao.payload)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'extraido')

    def test_envelope_sem_origens_por_ato_nao_cria_chave_no_meta(self):
        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertNotIn('origens_por_ato', extracao.payload.get('meta', {}))

    def test_origens_por_ato_malformado_nao_e_persistido(self):
        self.envelope['origens_por_ato'] = [
            'não é dict',
            {'ordem_ato': True, 'origens': [_origem()]},
            {'ordem_ato': '1', 'origens': [_origem()]},
            {'ordem_ato': None, 'origens': [_origem()]},
            {'ordem_ato': 1, 'origens': 'não é lista'},
            {'ordem_ato': 1},
            {
                'ordem_ato': 1,
                'origens': ['não é dict', {'numero': 42}, {}, None],
            },
        ]

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertNotIn('origens_por_ato', extracao.payload.get('meta', {}))

    def test_itens_validos_sao_sanitizados_ao_persistir(self):
        self.envelope['origens_por_ato'] = [
            {
                'ordem_ato': 1,
                'origens': [
                    {
                        'numero': ' 06.378 ', 'tipo': ' matricula ',
                        'livro': ' 2 ', 'folha': '   ', 'data': None,
                        'cartorio': ' REGISTRO SINTÉTICO ',
                        'evidencia_pagina': 2,
                        'extra': 'descartar',
                    },
                    {'numero': 'M12', 'evidencia_pagina': True},
                    {'numero': 'M13', 'evidencia_pagina': '2'},
                    {'numero': 'M14', 'evidencia_pagina': {'pagina': 2}},
                    {'evidencia_pagina': 2},
                ],
            },
        ]

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertEqual(extracao.payload['meta']['origens_por_ato'], [{
            'ordem_ato': 1,
            'origens': [
                {
                    'numero': '06.378', 'tipo': 'matricula', 'livro': '2',
                    'cartorio': 'REGISTRO SINTÉTICO', 'evidencia_pagina': 2,
                },
                {'numero': 'M12'},
                {'numero': 'M13'},
                {'numero': 'M14'},
                None,
            ],
        }])

    def test_item_invalido_no_meio_vira_placeholder_e_preserva_a_posicao(self):
        # A 1ª posição é a origem que o A3 modela: um item inválido não pode
        # deslocar as seguintes, senão a tela troca qual origem é "extra"
        # (review P2). O placeholder ``None`` ocupa o índice do inválido.
        self.envelope['origens_por_ato'] = [
            {
                'ordem_ato': 1,
                'origens': [
                    _origem(),
                    'não é dict',
                    {'numero': 42},
                    _origem(tipo='transcricao', numero='T5.555', livro='7',
                            folha='44', data=None, evidencia_pagina=3),
                ],
            },
        ]

        extracao = services.solicitar_extracao(self.job, self.usuario)
        extracao.refresh_from_db()

        self.assertEqual(extracao.payload['meta']['origens_por_ato'], [{
            'ordem_ato': 1,
            'origens': [
                {
                    'numero': '06.378', 'tipo': 'matricula', 'livro': '2',
                    'data': '2023-11-23',
                    'cartorio': 'REGISTRO DE IMÓVEIS SINTÉTICO',
                    'evidencia_pagina': 2,
                },
                None,
                None,
                {
                    'numero': 'T5.555', 'tipo': 'transcricao', 'livro': '7',
                    'folha': '44',
                    'cartorio': 'REGISTRO DE IMÓVEIS SINTÉTICO',
                    'evidencia_pagina': 3,
                },
            ],
        }])
