"""Auditoria somente leitura da importação assistida no detalhe do lançamento."""

from datetime import date, datetime, timedelta, timezone

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from dominial.models import (
    Cartorios, Documento, DocumentoDigital, DocumentoTipo, Imovel,
    Lancamento, LancamentoTipo, Pessoas, TIs, UserImovel,
)
from ia_ocr.models import ImportacaoIA, OcrJob


@override_settings(TIME_ZONE='America/Sao_Paulo', USE_TZ=True)
class LancamentoDetailAuditoriaIATest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.leitor = User.objects.create_user(username='leitor')
        cls.autor = User.objects.create_user(username='importador')
        cls.tis = TIs.objects.create(nome='TI Auditoria')
        cls.cartorio = Cartorios.objects.create(nome='CRI Auditoria', estado='SP')
        cls.imovel = Imovel.objects.create(
            nome='Imóvel Auditoria', matricula='123', terra_indigena_id=cls.tis,
            proprietario=Pessoas.objects.create(nome='Proprietário'),
            cartorio=cls.cartorio,
        )
        UserImovel.objects.create(user=cls.leitor, imovel=cls.imovel)
        cls.documento = Documento.objects.create(
            imovel=cls.imovel, tipo=DocumentoTipo.objects.create(tipo='matricula'),
            numero='M123', data=date(2026, 12, 1), cartorio=cls.cartorio,
        )
        cls.lancamento = Lancamento.objects.create(
            documento=cls.documento,
            tipo=LancamentoTipo.objects.create(tipo='registro'),
            numero_lancamento='R1M123', data=date(2026, 12, 1),
        )
        cls.pdf = DocumentoDigital.objects.create(
            documento=cls.documento, arquivo='documentos_digitais/auditoria.pdf',
            nome_original='auditoria.pdf', tipo_mime='application/pdf',
            tamanho_bytes=100, upload_por=cls.autor,
        )
        cls.job = OcrJob.objects.create(
            documento_digital=cls.pdf, origem='ocr', criado_por=cls.leitor,
        )
        cls.data_importacao = datetime(2026, 12, 18, 15, 30, tzinfo=timezone.utc)
        cls.url = reverse('lancamento_detail', kwargs={
            'tis_id': cls.tis.pk, 'imovel_id': cls.imovel.pk,
            'lancamento_id': cls.lancamento.pk,
        })
        cls.url_pdf = reverse('servir_documento_digital', kwargs={
            'tis_id': cls.tis.pk, 'imovel_id': cls.imovel.pk,
            'documento_id': cls.documento.pk, 'arquivo_id': cls.pdf.pk,
        })

    def setUp(self):
        self.client.force_login(self.leitor)

    def importar(self, **alteracoes):
        dados = {
            'modelo': 'Lancamento', 'objeto_id': self.lancamento.pk,
            'lancamento': self.lancamento, 'ocr_job': self.job,
            'documento_digital_id': self.pdf.pk, 'pagina': 2,
            'criado_por': self.autor,
        }
        dados.update(alteracoes)
        registro = ImportacaoIA.objects.create(**dados)
        ImportacaoIA.objects.filter(pk=registro.pk).update(criado_em=self.data_importacao)
        return registro

    def test_exibe_autor_data_origem_e_link_com_pagina(self):
        self.importar()
        response = self.client.get(self.url)
        self.assertContains(response, 'Importado com IA por importador em 18/12/2026 12:30')
        self.assertContains(response, 'Origem: OCR')
        self.assertContains(response, (
            f'<a href="{self.url_pdf}#page=2" target="_blank" '
            'rel="noopener noreferrer">PDF de origem — página 2</a>'
        ), html=True)

    def test_exibe_origem_texto_embutido(self):
        self.job.origem = 'texto_embutido'
        self.job.save(update_fields=['origem'])
        self.importar()
        self.assertContains(self.client.get(self.url), 'Origem: Texto embutido')

    def test_sem_importacao_nao_exibe_bloco(self):
        response = self.client.get(self.url)
        self.assertNotContains(response, 'id="auditoria-ia"')
        self.assertNotContains(response, 'Importado com IA')

    def test_pdf_excluido_preserva_texto_sem_link(self):
        self.importar()
        self.job.delete()
        self.pdf.delete()
        response = self.client.get(self.url)
        self.assertContains(response, 'Importado com IA por importador')
        self.assertContains(response, 'PDF de origem — página 2')
        self.assertNotContains(response, f'href="{self.url_pdf}')
        self.assertContains(response, 'Origem: Indisponível')

    def test_pdf_ausente_preserva_texto_sem_link(self):
        self.importar(documento_digital_id=self.pdf.pk + 1000)
        response = self.client.get(self.url)
        self.assertContains(response, 'PDF de origem — página 2')
        self.assertNotContains(response, '/arquivo/')

    def test_pdf_de_outro_documento_nao_oferece_link(self):
        outro = Documento.objects.create(
            imovel=self.imovel, tipo=self.documento.tipo, numero='M456',
            data=date(2026, 12, 1), cartorio=self.cartorio,
        )
        self.importar()
        self.pdf.documento = outro
        self.pdf.save(update_fields=['documento'])
        response = self.client.get(self.url)
        self.assertContains(response, 'PDF de origem — página 2')
        self.assertNotContains(response, '/arquivo/')

    def test_sem_usuario_exibe_sistema(self):
        self.importar(criado_por=None)
        self.assertContains(
            self.client.get(self.url), 'Importado com IA por Sistema em 18/12/2026 12:30',
        )

    def test_sem_pagina_link_nao_tem_fragmento(self):
        self.importar(pagina=None)
        response = self.client.get(self.url)
        self.assertContains(response, f'href="{self.url_pdf}"')
        self.assertNotContains(response, '#page=')

    def test_sem_job_preserva_link_e_nao_inventa_origem(self):
        self.importar(ocr_job=None)
        response = self.client.get(self.url)
        self.assertContains(response, 'Origem: Indisponível')
        self.assertContains(response, f'href="{self.url_pdf}#page=2"')

    def test_vinculo_legado_por_modelo_e_objeto_id(self):
        self.importar(lancamento=None)
        self.assertContains(self.client.get(self.url), 'Importado com IA por importador')

    def test_importacao_de_outro_modelo_nao_exibe_bloco(self):
        self.importar(modelo='LancamentoPessoa')
        self.assertNotContains(self.client.get(self.url), 'id="auditoria-ia"')

    def test_reextracao_exibe_somente_importacao_mais_recente(self):
        antiga = self.importar()
        # modelo/objeto_id é único; a FK permite vários rastros do lançamento.
        self.importar(objeto_id=self.lancamento.pk + 1000, criado_por=None, pagina=3)
        ImportacaoIA.objects.filter(pk=antiga.pk).update(
            criado_em=self.data_importacao - timedelta(days=1),
        )
        response = self.client.get(self.url)
        self.assertContains(response, 'Importado com IA por Sistema', count=1)
        self.assertContains(response, 'id="auditoria-ia"', count=1)
        self.assertNotContains(response, 'Importado com IA por importador')
        self.assertContains(response, f'href="{self.url_pdf}#page=3"')
