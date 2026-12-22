"""O aviso "origens adicionais lidas do documento": quando pode aparecer.

A presença vem da EXTRAÇÃO (``origens_por_ato`` do ato de início de
matrícula, exposta como ``avisar_origens_adicionais``), não do rascunho: um
rascunho com origens adicionadas à mão num documento 3.4 (sem o campo) não
pode anunciar que algo foi "lido do documento". Com rascunho as linhas do
POST já estão na tela — o aviso segue pela flag, sem reinjetar o JSON/JS que
recriaria as linhas. E no formulário manual (sem ``revisao_ia``) nada disso
existe.

Traz também, direto no resolvedor, os casos de placeholder (posição inválida
virou ``None`` na persistência): não deslocar as origens seguintes é o que
impede a tela de trocar qual origem é a extra (review P2 da fase 3.5).
"""

import re

from django.urls import reverse

from dominial.models import Lancamento
from ia_ocr.views.revisar_extras import origens_adicionais_do_ato

from .test_origens_adicionais_revisao import (
    AVISO_ORIGENS, ORIGENS_DO_INICIO, OrigensAdicionaisBase,
)
from .test_revisao_formulario_view_base import post_do_html


class OrigensAdicionaisDoAtoPlaceholderTest(OrigensAdicionaisBase):
    """``None`` (posição inválida) não desloca as origens seguintes.

    A 1ª posição é a que o A3 modela (linha 0): placeholder nela preserva as
    válidas seguintes — todas viram extras para conferência; no meio, só o
    que vem depois dele é extra.
    """

    def _extras_de(self, origens):
        self._definir_origens([{'ordem_ato': 1, 'origens': origens}])
        return origens_adicionais_do_ato(
            self.extracao, {'indice': 0, 'eh_inicio': True},
        )

    def test_placeholder_na_primeira_posicao_preserva_as_validas(self):
        m, t = ORIGENS_DO_INICIO[0]['origens'][1:]

        self.assertEqual(self._extras_de([None, m, t]), [m, t])

    def test_placeholder_no_meio_deixa_so_as_origens_depois_dele(self):
        m, t = ORIGENS_DO_INICIO[0]['origens'][1:]

        self.assertEqual(self._extras_de([m, None, t]), [t])

    def test_so_placeholders_nada_vira_extra(self):
        for origens in ([None], [None, None]):
            with self.subTest(origens=origens):
                self.assertEqual(self._extras_de(list(origens)), [])

    def test_envelope_3_4_sem_o_campo_nada_vira_extra(self):
        self.assertEqual(
            origens_adicionais_do_ato(
                self.extracao, {'indice': 0, 'eh_inicio': True},
            ),
            [],
        )


class AvisoDasOrigensAdicionaisTest(OrigensAdicionaisBase):
    def _get_com_extras(self):
        self._definir_origens(ORIGENS_DO_INICIO)
        return self.client.get(self.url_ato(0))

    def test_get_com_extras_expoe_a_flag_da_extracao(self):
        resposta = self._get_com_extras()

        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(
            resposta.context['revisao_ia']['avisar_origens_adicionais'],
        )
        self.assertIn(AVISO_ORIGENS, resposta.content.decode())

    def test_extras_com_placeholder_na_1a_posicao_avisa_e_entrega_todas(self):
        self._definir_origens([
            {
                'ordem_ato': 1,
                'origens': [None] + ORIGENS_DO_INICIO[0]['origens'][1:],
            },
        ])

        resposta = self.client.get(self.url_ato(0))

        self.assertEqual(
            resposta.context['revisao_ia']['origens_adicionais'],
            ORIGENS_DO_INICIO[0]['origens'][1:],
        )
        self.assertIn(AVISO_ORIGENS, resposta.content.decode())

    def test_rascunho_manual_sem_origens_no_documento_nao_avisa(self):
        # 2 origens À MÃO no POST recusado de um documento 3.4 (sem
        # ``origens_por_ato``): nada foi lido do documento — o aviso não pode
        # existir só porque há mais de uma linha na tela.
        pagina = self.client.get(self.url_ato(0))
        dados = post_do_html(pagina)
        listas = (
            'origem_completa[]', 'cartorio_origem_nome[]', 'cartorio_origem[]',
            'livro_origem[]', 'folha_origem[]', 'tipo_fim_cadeia[]',
            'classificacao_fim_cadeia[]', 'especificacao_fim_cadeia[]',
            'sigla_patrimonio_publico[]', 'info_adicional_fim_cadeia[]',
        )
        for nome in listas[:5]:
            dados[nome] = dados[nome][:1]
        dados['origem_completa[]'].append('M06.378')
        dados['cartorio_origem_nome[]'].append('CRI DE GUARANTÃ')
        dados['cartorio_origem[]'].append('')
        dados['livro_origem[]'].append('2')
        dados['folha_origem[]'].append('')
        for nome in listas[5:]:
            dados[nome].append('')
        dados['data'] = ['']  # abertura sem data: recusado, nada gravado

        resposta = self.client.post(self.url_ato(0), dados)
        html_pagina = resposta.content.decode()

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Lancamento.objects.filter(
            documento=self.documento,
        ).exists())
        self.assertEqual(
            len(re.findall(r'class="origem-item"', html_pagina)), 2,
        )
        self.assertNotIn(AVISO_ORIGENS, html_pagina)
        self.assertFalse(
            resposta.context['revisao_ia']['avisar_origens_adicionais'],
        )

    def test_formulario_manual_sem_revisao_nao_avisa(self):
        self._definir_origens(ORIGENS_DO_INICIO)
        url = reverse('novo_lancamento_documento', kwargs={
            'tis_id': self.imovel.terra_indigena_id.pk,
            'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk,
        })

        resposta = self.client.get(url)
        html_pagina = resposta.content.decode()

        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn(AVISO_ORIGENS, html_pagina)
        self.assertNotIn('ia-origens-adicionais', html_pagina)
        self.assertIsNone(resposta.context.get('revisao_ia'))
