"""Regressão #265 dos fluxos de documento com fixtures sintéticos.

Cobre upload, validações de arquivo, listagem/serviço autenticado e a edição
do documento detalhado sem usar documentos reais nem PII.
"""

import tempfile
from datetime import date
from unittest.mock import patch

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
    Lancamento,
    LancamentoTipo,
    Pessoas,
    TIs,
)
from dominial.tests.segregacao_fixtures import atribuir_tis
from dominial.views.documento_digital_views import TAMANHO_MAXIMO


class RegressaoDocumento265Test(TestCase):
    """Os fluxos de documento anteriores à IA continuam íntegros."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(username='regressao-265-doc')
        cls.ti = TIs.objects.create(nome='TI Sintética 265', codigo='TI-265')
        cls.cartorio = Cartorios.objects.create(
            nome='CRI Sintético 265', cns='CNS-265', estado='SP'
        )
        cls.pessoa = Pessoas.objects.create(nome='Pessoa Sintética 265')
        cls.tipo_documento = DocumentoTipo.objects.create(tipo='matricula')
        cls.imovel = Imovel.objects.create(
            nome='Imóvel Sintético 265', matricula='M265',
            terra_indigena_id=cls.ti, proprietario=cls.pessoa,
            cartorio=cls.cartorio,
        )
        cls.documento = Documento.objects.create(
            imovel=cls.imovel, tipo=cls.tipo_documento, numero='M265',
            data=date(2026, 1, 2), cartorio=cls.cartorio,
            livro='2-A', folha='', observacoes='Documento sintético.',
        )
        cls.lancamento = Lancamento.objects.create(
            documento=cls.documento,
            tipo=LancamentoTipo.objects.create(tipo='averbacao'),
            numero_lancamento='AV1 M265', data=date(2026, 1, 3),
            descricao='Ato sintético associado.',
        )
        atribuir_tis(cls.usuario, cls.ti)

    def setUp(self):
        self.midia = tempfile.TemporaryDirectory()
        self.addCleanup(self.midia.cleanup)
        configuracao = self.settings(MEDIA_ROOT=self.midia.name)
        configuracao.enable()
        self.addCleanup(configuracao.disable)
        self.client.force_login(self.usuario)

    def _kwargs_documento(self):
        return {
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk,
        }

    def _url_upload(self):
        return reverse('upload_documento_digital', kwargs=self._kwargs_documento())

    def _enviar(self, nome, conteudo, content_type):
        arquivo = SimpleUploadedFile(nome, conteudo, content_type=content_type)
        return self.client.post(self._url_upload(), {'arquivo': arquivo})

    def test_upload_pdf_imagem_listagem_e_visualizacao_autenticada(self):
        pdf = self._enviar(
            'matricula-sintetica.pdf', b'%PDF-1.4\nfixture 265',
            'application/pdf',
        )
        imagem = self._enviar(
            'mapa-sintetico.png', b'\x89PNG\r\n\x1a\n' + b'0' * 20,
            'image/png',
        )

        self.assertRedirects(
            pdf, self._url_upload(), fetch_redirect_response=False,
        )
        self.assertRedirects(
            imagem,
            reverse('documento_detalhado', kwargs=self._kwargs_documento()),
            fetch_redirect_response=False,
        )
        arquivos = list(self.documento.arquivos_digitais.order_by('nome_original'))
        self.assertEqual(
            [arquivo.nome_original for arquivo in arquivos],
            ['mapa-sintetico.png', 'matricula-sintetica.pdf'],
        )
        detalhe = self.client.get(
            reverse('documento_detalhado', kwargs=self._kwargs_documento())
        )
        self.assertEqual(
            list(detalhe.context['arquivos_digitais'].order_by('nome_original')),
            arquivos,
        )
        self.assertContains(detalhe, 'matricula-sintetica.pdf')

        pdf_salvo = DocumentoDigital.objects.get(nome_original='matricula-sintetica.pdf')
        url_arquivo = reverse('servir_documento_digital', kwargs={
            **self._kwargs_documento(), 'arquivo_id': pdf_salvo.pk,
        })
        servido = self.client.get(url_arquivo)
        self.assertEqual(servido.status_code, 200)
        self.assertEqual(servido['Content-Type'], 'application/pdf')
        self.assertEqual(servido['X-Content-Type-Options'], 'nosniff')
        self.assertIn('matricula-sintetica.pdf', servido['Content-Disposition'])

        self.client.logout()
        negado = self.client.get(url_arquivo)
        self.assertEqual(negado.status_code, 302)
        self.assertIn('/accounts/login/', negado.url)

    def test_upload_rejeita_mime_magic_bytes_e_tamanho(self):
        casos = (
            ('arquivo.exe', b'MZ' + b'0' * 20, 'application/octet-stream'),
            ('falso.pdf', b'isto nao e pdf', 'application/pdf'),
        )
        for nome, conteudo, mime in casos:
            with self.subTest(nome=nome):
                resposta = self._enviar(nome, conteudo, mime)
                self.assertEqual(resposta.status_code, 302)
                self.assertFalse(
                    DocumentoDigital.objects.filter(nome_original=nome).exists()
                )

        self.assertEqual(TAMANHO_MAXIMO, 20 * 1024 * 1024)
        grande = SimpleUploadedFile(
            'grande.pdf', b'%PDF-1.4\npequeno', content_type='application/pdf'
        )
        with patch(
            'dominial.views.documento_digital_views.TAMANHO_MAXIMO', 10
        ):
            resposta = self.client.post(self._url_upload(), {'arquivo': grande})
        self.assertEqual(resposta.status_code, 302)
        self.assertFalse(
            DocumentoDigital.objects.filter(nome_original='grande.pdf').exists()
        )

    def test_detalhe_exibe_campos_e_lancamento_e_edicao_preserva_identidade(self):
        url_detalhe = reverse(
            'documento_detalhado', kwargs=self._kwargs_documento()
        )
        detalhe = self.client.get(url_detalhe)
        self.assertEqual(detalhe.status_code, 200)
        self.assertEqual(detalhe.context['documento'], self.documento)
        self.assertEqual(detalhe.context['lancamentos'], [self.lancamento])
        for texto in ('M265', '2-A', 'AV1 M265', 'Ato sintético associado.'):
            self.assertContains(detalhe, texto)

        url_editar = reverse('editar_documento', kwargs={
            'documento_id': self.documento.pk,
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
        })
        resposta = self.client.post(url_editar, {
            'tipo': 'forjado', 'numero': 'FORJADO', 'data': '1999-01-01',
            'cartorio_id': '', 'livro': '3-B', 'folha': 'forjada',
            'origem': 'forjada', 'observacoes': 'forjadas',
        })
        self.assertRedirects(resposta, url_detalhe, fetch_redirect_response=False)
        self.documento.refresh_from_db()
        self.assertEqual(self.documento.numero, 'M265')
        self.assertEqual(self.documento.data, date(2026, 1, 2))
        self.assertEqual(self.documento.cartorio, self.cartorio)
        self.assertEqual(self.documento.livro, '3-B')
        self.assertEqual(self.documento.folha, '')
        self.assertEqual(self.documento.observacoes, 'Documento sintético.')
