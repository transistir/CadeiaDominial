"""Regressão do 500 em "novo documento" (GET com NoReverseMatch e POST
quebrado desde a issue #223).

Fixtures 100% sintéticas, usuário COMUM (não-admin) com acesso por UserTI —
mesmo perfil do cliente — seguindo o padrão de ``test_issue_265_documentos.py``.
"""

import tempfile
from datetime import date

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoDigital,
    DocumentoTipo,
    Imovel,
    Pessoas,
    TIs,
)
from dominial.tests.segregacao_fixtures import atribuir_tis


class NovoDocumento500Test(TestCase):
    """GET e POST de novo-documento funcionam sem 500 para usuário comum."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(username='novo-doc-500')
        cls.ti = TIs.objects.create(nome='TI Sintética 500', codigo='TI-500')
        cls.ti_outra = TIs.objects.create(
            nome='TI Sintética 500 B', codigo='TI-500-B'
        )
        cls.cartorio = Cartorios.objects.create(
            nome='CRI Sintético 500', cns='CNS-500', estado='SP'
        )
        cls.pessoa = Pessoas.objects.create(nome='Pessoa Sintética 500')
        cls.tipo_matricula = DocumentoTipo.objects.create(tipo='matricula')
        cls.tipo_transcricao = DocumentoTipo.objects.create(tipo='transcricao')
        cls.imovel = Imovel.objects.create(
            nome='Imóvel Sintético 500', matricula='M500',
            terra_indigena_id=cls.ti, proprietario=cls.pessoa,
            cartorio=cls.cartorio,
        )
        cls.imovel_b = Imovel.objects.create(
            nome='Imóvel Sintético 500 B', matricula='M501',
            terra_indigena_id=cls.ti, proprietario=cls.pessoa,
            cartorio=cls.cartorio,
        )
        cls.imovel_outra_ti = Imovel.objects.create(
            nome='Imóvel Sintético 500 Outra TI', matricula='M700',
            terra_indigena_id=cls.ti_outra, proprietario=cls.pessoa,
            cartorio=cls.cartorio,
        )
        atribuir_tis(cls.usuario, cls.ti)

    def setUp(self):
        self.midia = tempfile.TemporaryDirectory()
        self.addCleanup(self.midia.cleanup)
        configuracao = self.settings(MEDIA_ROOT=self.midia.name)
        configuracao.enable()
        self.addCleanup(configuracao.disable)
        self.client.force_login(self.usuario)

    def _url_novo(self, imovel=None):
        imovel = imovel or self.imovel
        return reverse('novo_documento', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': imovel.pk,
        })

    def _kwargs_documento(self, documento):
        return {
            'tis_id': self.ti.pk, 'imovel_id': documento.imovel_id,
            'documento_id': documento.pk,
        }

    def _post_valido(self, imovel=None, **substituicoes):
        dados = {
            'numero': 'M900', 'tipo': str(self.tipo_matricula.pk),
            'data': '2026-12-01', 'cartorio_id': str(self.cartorio.pk),
            'cartorio': self.cartorio.nome, 'livro': '1', 'folha': '10',
            'origem': 'Origem sintética', 'observacoes': 'Observação sintética.',
        }
        dados.update(substituicoes)
        return self.client.post(self._url_novo(imovel), dados)

    def test_get_novo_documento_renderiza_sem_noreversematch(self):
        resposta = self.client.get(self._url_novo())
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Criar Documento')
        # Cancelar volta para a seleção de lançamento, não para o detalhe
        # de um documento inexistente (fonte do NoReverseMatch original).
        self.assertContains(resposta, reverse('selecionar_documento_lancamento', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
        }))

    def test_get_edicao_mantem_cancelar_para_detalhado(self):
        documento = Documento.objects.create(
            imovel=self.imovel, tipo=self.tipo_matricula, numero='M502',
            data=date(2026, 12, 1), cartorio=self.cartorio, livro='2', folha='',
        )
        resposta = self.client.get(reverse('editar_documento', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': documento.pk,
        }))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, reverse('documento_detalhado', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': documento.pk,
        }))

    def test_post_valido_cria_matricula_sem_folha_e_redireciona(self):
        resposta = self._post_valido()
        documento = Documento.objects.get(numero='M900')
        self.assertRedirects(
            resposta,
            reverse('documento_detalhado', kwargs=self._kwargs_documento(documento)),
            fetch_redirect_response=False,
        )
        self.assertEqual(documento.tipo, self.tipo_matricula)
        self.assertEqual(documento.data, date(2026, 12, 1))
        self.assertEqual(documento.cartorio, self.cartorio)
        self.assertEqual(documento.livro, '1')
        # #138: matrícula não tem folha — o valor enviado é descartado.
        self.assertEqual(documento.folha, '')
        self.assertEqual(documento.origem, 'Origem sintética')
        self.assertEqual(documento.observacoes, 'Observação sintética.')

        detalhe = self.client.get(reverse(
            'documento_detalhado', kwargs=self._kwargs_documento(documento),
        ))
        self.assertEqual(detalhe.status_code, 200)
        self.assertContains(detalhe, 'M900')
        self.assertContains(detalhe, 'criado com sucesso')

    def test_post_valido_transcricao_grava_folha(self):
        resposta = self._post_valido(
            numero='T900', tipo=str(self.tipo_transcricao.pk), folha='10-B',
        )
        self.assertEqual(resposta.status_code, 302)
        documento = Documento.objects.get(numero='T900')
        self.assertEqual(documento.folha, '10-B')

    def test_post_resolve_cartorio_pelo_nome_exato_sem_id(self):
        resposta = self._post_valido(cartorio_id='', cartorio=self.cartorio.nome)
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(Documento.objects.get(numero='M900').cartorio, self.cartorio)

    def test_post_duplicado_no_escopo_sem_500_e_sem_novo_registro(self):
        self._post_valido()
        resposta = self._post_valido(imovel=self.imovel_b)
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'identidade registral')
        self.assertContains(resposta, 'M900')
        self.assertEqual(Documento.objects.filter(numero='M900').count(), 1)

    def test_post_duplicado_fora_do_escopo_nao_vaza_dados(self):
        Documento.objects.create(
            imovel=self.imovel_outra_ti, tipo=self.tipo_matricula,
            numero='M950', data=date(2026, 12, 1), cartorio=self.cartorio,
            livro='', folha='',
        )
        resposta = self._post_valido(numero='M950')
        self.assertEqual(resposta.status_code, 200)
        # D1/D3 (#132): mensagem genérica, sem números nem dados do documento
        # externo; nenhuma exceção chega ao usuário.
        self.assertContains(resposta, 'outro escopo de acesso')
        self.assertEqual(Documento.objects.filter(numero='M950').count(), 1)

    def test_post_sem_cartorio_valido_sem_500(self):
        casos = (
            {'cartorio_id': '', 'cartorio': ''},
            {'cartorio_id': '', 'cartorio': 'CRI Inexistente 500'},
            {'cartorio_id': '999999', 'cartorio': 'CRI Inexistente 500'},
        )
        for substituicoes in casos:
            with self.subTest(**substituicoes):
                resposta = self._post_valido(**substituicoes)
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, 'CRI')
                self.assertFalse(
                    Documento.objects.filter(numero='M900').exists()
                )

    def test_post_sem_data_ou_invalida_sem_500(self):
        casos = (('', 'Informe a data'), ('31/12/2026', 'Data inválida'))
        for data, mensagem in casos:
            with self.subTest(data=data):
                resposta = self._post_valido(data=data)
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, mensagem)
                self.assertFalse(Documento.objects.filter(numero='M900').exists())

    def test_post_sem_numero_rerender_preserva_digitado(self):
        resposta = self._post_valido(numero='', livro='3-C')
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Informe o número do documento.')
        self.assertContains(resposta, '3-C')

    def test_post_numero_contradiz_tipo_sem_500(self):
        resposta = self._post_valido(numero='T200')  # prefixo T como matrícula
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Número de documento inválido')
        self.assertFalse(Documento.objects.filter(numero='T200').exists())

    def test_upload_pdf_no_documento_criado(self):
        self._post_valido()
        documento = Documento.objects.get(numero='M900')
        url_upload = reverse('upload_documento_digital', kwargs=self._kwargs_documento(documento))
        self.assertEqual(self.client.get(url_upload).status_code, 200)

        arquivo = SimpleUploadedFile(
            'matricula-novo-500.pdf', b'%PDF-1.4\nfixture 500',
            content_type='application/pdf',
        )
        resposta = self.client.post(url_upload, {'arquivo': arquivo})
        # PDF volta para o próprio upload (tela 1 do protótipo #260).
        self.assertRedirects(resposta, url_upload, fetch_redirect_response=False)
        anexo = DocumentoDigital.objects.get(documento=documento)
        self.assertEqual(anexo.nome_original, 'matricula-novo-500.pdf')
        self.assertEqual(anexo.tipo_mime, 'application/pdf')


class NovoDocumentoAutocompleteCriTest(TestCase):
    """O autocomplete de CRI no "novo documento" busca a URL gerada pelo
    Django (com o prefixo /dominial/) e o fluxo digitar → sugestão → salvar
    grava o cartório escolhido.

    Hotfix do fetch hardcoded sem prefixo, que dava 404 em todas as
    chamadas e deixava o CRI de fora de todo documento novo.
    """

    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(username='novo-doc-autocomplete')
        cls.ti = TIs.objects.create(nome='TI Sintética AC', codigo='TI-AC')
        # O nome precisa casar com o filtro de CRI da view (q_nome_cri).
        cls.cartorio = Cartorios.objects.create(
            nome='1º Registro de Imóveis Sintético AC', cns='CNS-AC', estado='MT',
        )
        cls.pessoa = Pessoas.objects.create(nome='Pessoa Sintética AC')
        cls.tipo_matricula = DocumentoTipo.objects.create(tipo='matricula')
        cls.imovel = Imovel.objects.create(
            nome='Imóvel Sintético AC', matricula='MAC1',
            terra_indigena_id=cls.ti, proprietario=cls.pessoa,
            cartorio=cls.cartorio,
        )
        atribuir_tis(cls.usuario, cls.ti)

    def setUp(self):
        self.client.force_login(self.usuario)

    def _url_novo(self):
        return reverse('novo_documento', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
        })

    def _sugestoes(self):
        return self.client.get(
            reverse('cartorio-imoveis-autocomplete'),
            {'q': 'Registro de Imóveis'},
        )

    def test_get_renderiza_url_de_autocomplete_gerada_pelo_django(self):
        resposta = self.client.get(self._url_novo())
        self.assertEqual(resposta.status_code, 200)
        conteudo = resposta.content.decode()
        # A URL vem do {% url %} (prefixo /dominial/), nunca hardcoded.
        self.assertIn(reverse('cartorio-imoveis-autocomplete'), conteudo)
        self.assertNotIn('fetch(`/cartorio-imoveis-autocomplete', conteudo)

    def test_url_de_autocomplete_do_template_sugere_o_cri(self):
        resposta = self._sugestoes()
        self.assertEqual(resposta.status_code, 200)
        sugestoes = resposta.json()
        sugerido = next(
            s for s in sugestoes if s['id'] == self.cartorio.pk
        )
        self.assertEqual(sugerido['nome'], self.cartorio.nome)

    def test_fluxo_digitar_sugestao_salvar_grava_cartorio_da_sugestao(self):
        sugestao = self._sugestoes().json()[0]
        resposta = self.client.post(self._url_novo(), {
            'numero': 'MAC9', 'tipo': str(self.tipo_matricula.pk),
            'data': '2026-12-01', 'cartorio_id': str(sugestao['id']),
            'cartorio': sugestao['nome'], 'livro': '1', 'folha': '',
            'origem': 'Origem sintética', 'observacoes': '',
        })
        documento = Documento.objects.get(numero='MAC9')
        self.assertRedirects(
            resposta,
            reverse('documento_detalhado', kwargs={
                'tis_id': self.ti.pk, 'imovel_id': documento.imovel_id,
                'documento_id': documento.pk,
            }),
            fetch_redirect_response=False,
        )
        self.assertEqual(documento.cartorio, self.cartorio)
