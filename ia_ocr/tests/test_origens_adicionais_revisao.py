"""Origens adicionais lidas do documento na revisão (fase 3.5, #456/#458).

O envelope traz ``meta.origens_por_ato`` com a lista COMPLETA de origens de
cada ato. O A3 só modela a PRIMEIRA — que o prefill já põe na linha 0 do
formulário — então a tela do ato de início de matrícula recebe, como JSON,
as origens da 2ª em diante, o JS cria as linhas pelo mecanismo do formulário
manual e o aviso manda conferir. Nada disso cria ``CampoSugerido`` nem
pendência: o salvamento é o POST normal da revisão, que já grava N
``LancamentoOrigem`` em ordem.
"""

import html
import json
import re
from copy import deepcopy

from django.test import TestCase
from django.urls import reverse

from dominial.models import Cartorios, Lancamento, LancamentoOrigem
from ia_ocr.formulario import prefill_do_ato
from ia_ocr.models import CampoSugerido, ImportacaoIA

from .payloads_extracao import payload_m237_abertura
from .test_revisao_formulario_prefill_base import PrefillBase
from .test_revisao_formulario_view_base import post_do_html

AVISO_ORIGENS = 'origens adicionais lidas do documento: confira'

ORIGENS_DO_INICIO = [
    {
        'ordem_ato': 1,
        'origens': [
            # A 1ª é a própria origem do A3 (T4321): linha 0, como hoje.
            {
                'numero': 'T4321', 'tipo': 'transcricao', 'livro': '3',
                'folha': '12', 'cartorio': '', 'evidencia_pagina': 1,
            },
            {
                'numero': '06.378', 'tipo': 'matricula', 'livro': '2',
                'folha': '', 'data': '2023-11-23',
                'cartorio': 'REGISTRO DE IMÓVEIS DE GUARANTÃ',
                'evidencia_pagina': 2,
            },
            {
                'numero': 'T5.555', 'tipo': 'transcricao', 'livro': '7',
                'folha': '44', 'cartorio': 'CRI DE OUTRA COMARCA',
                'evidencia_pagina': 3,
            },
        ],
    },
]


class OrigensAdicionaisBase(PrefillBase):
    """Job em ``extraido`` com o A3 da M237: abertura (início de matrícula) + 7 R/Av."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.usuario)
        self.extracao = self._aberta(payload_m237_abertura(self.job.job_id))

    def kwargs(self, **extra):
        return {
            'tis_id': self.imovel.terra_indigena_id.pk,
            'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk,
            'job_id': self.job.job_id,
            **extra,
        }

    def url_ato(self, indice):
        return reverse('revisar_ato_ocr', kwargs=self.kwargs(indice=indice))

    def _definir_origens(self, entradas):
        self.extracao.payload['meta']['origens_por_ato'] = entradas
        self.extracao.save(update_fields=['payload'])

    def _json_da_pagina(self, resposta):
        achado = re.search(
            r'<script id="ia-origens-adicionais" type="application/json">'
            r'(.*?)</script>',
            resposta.content.decode(), re.DOTALL,
        )
        return json.loads(html.unescape(achado.group(1)))

    def _dados_do_inicio_com_extras(self):
        """POST do início com as 2 linhas extras, como o navegador o levaria.

        O revisor confirma a linha do A3 (cartório obrigatório) e confirma
        cada extra no cadastro (o JS deixa o id vazio; escolher é com ele —
        a revisão recusa cartório de origem sem cadastro).
        """
        pagina = self.client.get(self.url_ato(0))
        self.assertEqual(pagina.status_code, 200)
        dados = post_do_html(pagina)
        cadastros = [
            self._cartorio('CRI DE ITAMARAJU'),
            self._cartorio('REGISTRO DE IMÓVEIS DE GUARANTÃ'),
            self._cartorio('CRI DE OUTRA COMARCA'),
        ]
        dados['cartorio_origem_nome[]'][0] = cadastros[0].nome
        dados['cartorio_origem[]'][0] = str(cadastros[0].pk)
        textos = ['M06.378', 'T5.555']
        for posicao, (cartorio, livro, folha) in enumerate((
            (cadastros[1], '2', ''),
            (cadastros[2], '7', '44'),
        ), start=1):
            dados['origem_completa[]'].append(textos[posicao - 1])
            dados['cartorio_origem_nome[]'].append(cartorio.nome)
            dados['cartorio_origem[]'].append(str(cartorio.pk))
            dados['livro_origem[]'].append(livro)
            dados['folha_origem[]'].append(folha)
            for nome in (
                'tipo_fim_cadeia[]', 'classificacao_fim_cadeia[]',
                'especificacao_fim_cadeia[]', 'sigla_patrimonio_publico[]',
                'info_adicional_fim_cadeia[]',
            ):
                dados.setdefault(nome, []).append('')
        return dados


class OrigensAdicionaisNaTelaTest(OrigensAdicionaisBase):
    def test_inicio_matricula_traz_as_extras_em_json_com_o_aviso(self):
        self._definir_origens(ORIGENS_DO_INICIO)
        antes_campos = CampoSugerido.objects.count()
        antes_importacoes = ImportacaoIA.objects.count()

        resposta = self.client.get(self.url_ato(0))
        html_pagina = resposta.content.decode()

        self.assertEqual(resposta.status_code, 200)
        extras = resposta.context['revisao_ia']['origens_adicionais']
        self.assertEqual(extras, ORIGENS_DO_INICIO[0]['origens'][1:])
        self.assertEqual(self._json_da_pagina(resposta), extras)
        self.assertIn('ia_origens_adicionais.js', html_pagina)
        self.assertIn(AVISO_ORIGENS, html_pagina)
        # A 1ª origem segue onde sempre esteve: linha 0 do formulário.
        (origem,) = resposta.context['origens_separadas']
        self.assertEqual(origem['texto'], 'T4321')
        # Extras não criam CampoSugerido nem importação pendente.
        self.assertEqual(CampoSugerido.objects.count(), antes_campos)
        self.assertEqual(ImportacaoIA.objects.count(), antes_importacoes)

    def test_aviso_nao_aparece_sem_extras_para_o_ato(self):
        # Só a 1ª origem (a do A3): nada além dela para conferir.
        self._definir_origens([
            {'ordem_ato': 1, 'origens': ORIGENS_DO_INICIO[0]['origens'][:1]},
        ])

        resposta = self.client.get(self.url_ato(0))
        html_pagina = resposta.content.decode()

        self.assertNotIn('ia-origens-adicionais', html_pagina)
        self.assertNotIn(AVISO_ORIGENS, html_pagina)

    def test_ato_que_nao_e_inicio_matricula_nao_traz_extras(self):
        self._definir_origens(ORIGENS_DO_INICIO)

        resposta = self.client.get(self.url_ato(1))  # R-1

        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn('ia-origens-adicionais', resposta.content.decode())
        self.assertNotIn(AVISO_ORIGENS, resposta.content.decode())
        self.assertEqual(
            resposta.context['revisao_ia']['origens_adicionais'], [],
        )

    def test_documento_sem_origens_por_ato_nada_muda(self):
        resposta = self.client.get(self.url_ato(0))

        self.assertEqual(resposta.status_code, 200)
        html_pagina = resposta.content.decode()
        self.assertNotIn('ia-origens-adicionais', html_pagina)
        self.assertNotIn(AVISO_ORIGENS, html_pagina)
        self.assertEqual(
            resposta.context['revisao_ia']['origens_adicionais'], [],
        )

    def test_origens_de_outro_ato_nao_vazam_para_o_atual(self):
        self._definir_origens([
            {'ordem_ato': 2, 'origens': ORIGENS_DO_INICIO[0]['origens']},
        ])

        resposta = self.client.get(self.url_ato(0))

        self.assertEqual(
            resposta.context['revisao_ia']['origens_adicionais'], [],
        )
        self.assertNotIn(AVISO_ORIGENS, resposta.content.decode())


class RascunhoComOrigensExtrasTest(OrigensAdicionaisBase):
    """POST recusado e rascunho restaurado NÃO podem injetar as extras de novo.

    Com rascunho (POST recusado no salvar ou restaurado da sessão), o estado
    do formulário já vem do POST com TODAS as linhas de origem — o template
    as renderiza, e o JSON/JS das extras recriaria o que já existe (origens
    duplicadas na tela e no próximo POST). O aviso de conferência segue,
    avaliado pelo número de linhas do rascunho.
    """

    def _afirma_sem_injecao_com_linhas(self, resposta, linhas):
        html_pagina = resposta.content.decode()
        self.assertEqual(
            len(re.findall(r'class="origem-item"', html_pagina)), linhas,
        )
        # O aviso (classe ``ia-origens-adicionais``) segue; o JSON e o script
        # que recriariam as linhas, não — nem em outra posição da página.
        self.assertNotIn('<script id="ia-origens-adicionais"', html_pagina)
        self.assertNotIn('ia_origens_adicionais.js', html_pagina)
        self.assertIn(AVISO_ORIGENS, html_pagina)

    def test_post_recusado_nao_injeta_as_extras_nem_o_script(self):
        self._definir_origens(ORIGENS_DO_INICIO)
        dados = self._dados_do_inicio_com_extras()
        dados['data'] = ['']  # abertura sem data: recusado, nada gravado

        resposta = self.client.post(self.url_ato(0), dados)

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Lancamento.objects.filter(
            documento=self.documento,
        ).exists())
        self._afirma_sem_injecao_com_linhas(resposta, 3)

    def test_rascunho_restaurado_nao_injeta_as_extras_nem_o_script(self):
        self._definir_origens(ORIGENS_DO_INICIO)
        dados = self._dados_do_inicio_com_extras()
        dados['_ir_para'] = ['0']  # navegar ao próprio ato guarda o rascunho
        self.client.post(self.url_ato(0), dados)

        resposta = self.client.get(self.url_ato(0))

        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context['revisao_ia']['restaurado'])
        self.assertEqual(
            [o['texto'] for o in resposta.context['origens_separadas']],
            ['T4321', 'M06.378', 'T5.555'],
        )
        self._afirma_sem_injecao_com_linhas(resposta, 3)


class ExtrasForaDoPrefillTest(PrefillBase):
    def test_origens_por_ato_nao_muda_o_prefill_do_ato(self):
        sem = prefill_do_ato(
            self._aberta(payload_m237_abertura(self.job.job_id)), 0,
            self.documento,
        )
        com_meta = deepcopy(payload_m237_abertura(self.job.job_id))
        com_meta['meta']['origens_por_ato'] = ORIGENS_DO_INICIO
        com = prefill_do_ato(self._aberta(com_meta), 0, self.documento)

        for chave in (
            'form_data', 'origens_separadas', 'pendencias', 'evidencias',
            'transmitentes', 'adquirentes',
        ):
            with self.subTest(chave=chave):
                self.assertEqual(com[chave], sem[chave])


class SalvarComOrigensExtrasTest(OrigensAdicionaisBase):
    """O POST da revisão com as linhas extras salva N ``LancamentoOrigem``.

    As linhas extras chegam pelos MESMOS names do formulário manual (o JS as
    cria antes do envio); aqui elas entram direto no POST, como o navegador
    levaria, e o caminho de gravação é o de sempre.
    """

    def _post_do_inicio_com_extras(self):
        return self.client.post(
            self.url_ato(0), self._dados_do_inicio_com_extras(),
        )

    def test_post_salva_as_tres_origens_em_ordem(self):
        resposta = self._post_do_inicio_com_extras()

        self.assertEqual(resposta.status_code, 302)
        mensagens = [str(m) for m in resposta.wsgi_request._messages]
        self.assertTrue(any('salvo' in mensagem for mensagem in mensagens))
        lancamento = Lancamento.objects.get(documento=self.documento)
        origens = list(
            lancamento.origens_estruturadas.order_by('indice_origem'),
        )
        self.assertEqual(
            [(o.indice_origem, o.tipo_documento, o.numero) for o in origens],
            [
                (0, 'transcricao', 'T4321'),
                (1, 'matricula', 'M06.378'),
                (2, 'transcricao', 'T5.555'),
            ],
        )
        self.assertEqual(origens[0].livro, '3')
        self.assertEqual(origens[0].folha, '12')
        self.assertEqual(
            [o.cartorio.nome for o in origens],
            ['CRI DE ITAMARAJU', 'REGISTRO DE IMÓVEIS DE GUARANTÃ',
             'CRI DE OUTRA COMARCA'],
        )
        self.assertEqual(origens[1].livro, '2')
        self.assertEqual(origens[2].livro, '7')
        self.assertEqual(origens[2].folha, '44')
        # Os cadastros já existiam: a tela (nem o JS) não inventa cadastro.
        self.assertEqual(Cartorios.objects.filter(
            nome__in=['CRI DE ITAMARAJU', 'REGISTRO DE IMÓVEIS DE GUARANTÃ',
                      'CRI DE OUTRA COMARCA'],
        ).count(), 3)
