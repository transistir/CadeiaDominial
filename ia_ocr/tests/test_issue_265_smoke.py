"""Smoke ponta a ponta #265 da IA/OCR com fixtures sintéticos.

O teste usa as views, worker, backends HTTP, revisão e importação reais. Apenas
os serviços externos são ``StubServicoOcr``/``StubServicoExtracao``; não há
GPU, rede externa, documento real ou PII real.
"""

import hashlib
from datetime import date

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from dominial.managers import ESCOPO_GLOBAL
from dominial.models import (
    Cartorios,
    Documento,
    DocumentoTipo,
    Imovel,
    Lancamento,
    LancamentoTipo,
    Pessoas,
    TIs,
)
from dominial.services.hierarquia_arvore_service import HierarquiaArvoreService
from dominial.tests.segregacao_fixtures import atribuir_tis
from ia_ocr import estados, services
from ia_ocr.models import ImportacaoIA, OcrJob
from ia_ocr.tests.payloads_extracao import TEXTO_PAGINA_1, payload_registro
from ia_ocr.tests.stub_servico import StubServicoOcr
from ia_ocr.tests.stub_servico_extracao import StubServicoExtracao
from ia_ocr.tests.test_backend_ocr_servico_base import OcrServiceBackendBase
from ia_ocr.tests.test_revisao_formulario_view_base import post_do_html


@override_settings(
    OCR_BACKEND='ia_ocr.backends.OcrServiceBackend',
    EXTRACAO_BACKEND='ia_ocr.extracao_backends.ExtracaoServiceBackend',
    EXTRACAO_INTERNAL_TOKEN='token-extracao-sintetico',
    EXTRACAO_ACCESS_CLIENT_ID='access-id-extracao-sintetico',
    EXTRACAO_ACCESS_SECRET='access-secret-extracao-sintetico',
    EXTRACAO_HTTP_TIMEOUT_SECONDS=5,
    EXTRACAO_MAX_BYTES_REQUISICAO=2 * 1024 * 1024,
    EXTRACAO_MAX_BYTES_RESPOSTA=5 * 1024 * 1024,
)
class SmokeFluxoIA265Test(OcrServiceBackendBase, TestCase):
    """Upload → OCR → texto → extração → revisão → árvore/documento."""

    def setUp(self):
        super().setUp()
        self.usuario = User.objects.create_user(username='smoke-ia-265')
        self.ti = TIs.objects.create(nome='TI Sintética Smoke', codigo='TI-265-S')
        self.cartorio = Cartorios.objects.create(
            nome='CRI Sintético Smoke', cns='CNS-265-S',
            cidade='Cidade Sintética', estado='SP',
        )
        self.imovel = Imovel.objects.create(
            nome='Imóvel Sintético Smoke', matricula='M237',
            terra_indigena_id=self.ti,
            proprietario=Pessoas.objects.create(nome='Pessoa Sintética Smoke'),
            cartorio=self.cartorio,
        )
        self.documento = Documento.objects.create(
            imovel=self.imovel,
            tipo=DocumentoTipo.objects.create(tipo='matricula'),
            numero='M237', data=date(2026, 4, 1),
            cartorio=self.cartorio, livro='', folha='',
        )
        LancamentoTipo.objects.create(tipo='registro')
        atribuir_tis(self.usuario, self.ti)
        self.client.force_login(self.usuario)

    def _kwargs_documento(self):
        return {
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk,
        }

    def _kwargs_job(self, job):
        return {**self._kwargs_documento(), 'job_id': job.job_id}

    def _url_documento(self):
        return reverse('documento_detalhado', kwargs=self._kwargs_documento())

    def test_fluxo_ia_completo_importa_lancamento_visivel(self):
        pdf = self._pdf(textos=[None, None])
        upload = self.client.post(
            reverse('upload_documento_digital', kwargs=self._kwargs_documento()),
            {'arquivo': SimpleUploadedFile(
                'matricula-smoke-265.pdf', pdf, content_type='application/pdf'
            )},
        )
        self.assertEqual(upload.status_code, 302)
        arquivo = self.documento.arquivos_digitais.get()

        criacao = self.client.post(reverse('criar_job_ocr', kwargs={
            **self._kwargs_documento(), 'arquivo_id': arquivo.pk,
        }))
        self.assertEqual(criacao.status_code, 201)
        job = OcrJob.objects.get(job_id=criacao.json()['job_id'])
        self.assertEqual(job.status, estados.PENDENTE)

        sha256 = hashlib.sha256(pdf).hexdigest()
        stub_ocr = StubServicoOcr([
            (202, {'job_id': str(job.job_id), 'status': 'queued'}, {}),
            (200, {'job_id': str(job.job_id), 'status': 'succeeded'}, {}),
            (200, self._resultado_servico(
                job.job_id, sha256, texto=TEXTO_PAGINA_1,
            ), {}),
        ]).iniciar()
        self.addCleanup(stub_ocr.encerrar)
        with self.settings(OCR_SERVICE_URL=stub_ocr.base_url):
            call_command('process_ocr_queue', '--max-jobs', '1', verbosity=0)

        job.refresh_from_db()
        self.assertEqual(job.status, estados.CONCLUIDO)
        self.assertEqual(job.paginas.count(), 2)
        self.assertEqual(
            [registro['caminho'] for registro in stub_ocr.recebidas],
            [
                '/v1/ocr/jobs',
                f'/v1/ocr/jobs/{job.job_id}',
                f'/v1/ocr/jobs/{job.job_id}/result',
            ],
        )

        confirmacao = self.client.post(reverse(
            'confirmar_paginas_ocr', kwargs=self._kwargs_job(job)
        ))
        self.assertEqual(confirmacao.status_code, 302)
        job.refresh_from_db()
        self.assertTrue(all(
            pagina.confirmado_em is not None for pagina in job.paginas.all()
        ))
        services.confirmar_texto(job, self.usuario)
        job.refresh_from_db()
        self.assertEqual(job.status, estados.TEXTO_CONFIRMADO)

        envelope = {
            'extracao': payload_registro(job.job_id),
            'dpi': 200,
            'paginas': [
                {
                    'pagina': pagina.numero_pagina,
                    'texto_corrigido': (
                        TEXTO_PAGINA_1 if pagina.numero_pagina == 1
                        else pagina.texto_ocr
                    ),
                }
                for pagina in job.paginas.order_by('numero_pagina')
            ],
        }
        stub_extracao = StubServicoExtracao(
            modo='ok', payload=envelope
        ).iniciar()
        self.addCleanup(stub_extracao.encerrar)
        with self.settings(EXTRACAO_SERVICE_URL=stub_extracao.base_url):
            extracao = self.client.post(reverse(
                'extrair_campos_ocr', kwargs=self._kwargs_job(job)
            ))
        self.assertRedirects(
            extracao,
            reverse('revisar_job_ocr', kwargs=self._kwargs_job(job)),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            [registro['caminho'] for registro in stub_extracao.recebidas],
            ['/v1/extract'],
        )
        job.refresh_from_db()
        self.assertEqual(job.status, estados.EXTRAIDO)

        url_revisao = reverse('revisar_ato_ocr', kwargs={
            **self._kwargs_job(job), 'indice': 0,
        })
        tela_revisao = self.client.get(url_revisao)
        self.assertEqual(tela_revisao.status_code, 200)
        importacao = self.client.post(url_revisao, post_do_html(tela_revisao))
        self.assertRedirects(
            importacao, self._url_documento(), fetch_redirect_response=False,
        )

        job.refresh_from_db()
        lancamento = Lancamento.objects.get(documento=self.documento)
        self.assertEqual(job.status, estados.IMPORTADO)
        self.assertEqual(lancamento.numero_lancamento, 'R1 M237')
        self.assertTrue(ImportacaoIA.objects.filter(
            ocr_job=job, modelo='Lancamento', objeto_id=lancamento.pk,
            lancamento=lancamento, criado_por=self.usuario,
        ).exists())

        detalhe = self.client.get(self._url_documento())
        self.assertEqual(detalhe.status_code, 200)
        self.assertContains(detalhe, 'R1 M237')
        self.assertIn(lancamento, detalhe.context['lancamentos'])

        arvore = HierarquiaArvoreService.construir_arvore_cadeia_dominial(
            self.imovel, documentos_queryset=ESCOPO_GLOBAL,
        )
        no_documento = next(
            no for no in arvore['documentos'] if no['id'] == self.documento.pk
        )
        self.assertEqual(no_documento['total_lancamentos'], 1)

        organograma = self.client.get(reverse(
            'obter_arvore_cadeia_dominial',
            kwargs={'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk},
        ))
        self.assertEqual(organograma.status_code, 200)
        no_json = next(
            no for no in organograma.json()['documentos']
            if no['id'] == self.documento.pk
        )
        self.assertEqual(no_json['lancamentos_count'], 1)

    def test_novo_documento_manual_e_anexo_pdf(self):
        """Caminho #265/#439 sem IA: novo documento → anexar PDF (hotfix 500)."""
        kwargs_novo = {'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk}
        tela = self.client.get(reverse('novo_documento', kwargs=kwargs_novo))
        self.assertEqual(tela.status_code, 200)
        self.assertContains(tela, 'Criar Documento')

        resposta = self.client.post(reverse('novo_documento', kwargs=kwargs_novo), {
            'numero': 'M240',
            'tipo': str(DocumentoTipo.objects.get(tipo='matricula').pk),
            'data': '2026-04-02', 'cartorio_id': str(self.cartorio.pk),
            'cartorio': self.cartorio.nome, 'livro': '1', 'folha': '5',
            'origem': 'Origem sintética smoke',
            'observacoes': 'Documento sintético do smoke.',
        })
        self.assertEqual(resposta.status_code, 302)
        documento = Documento.objects.get(numero='M240', imovel=self.imovel)
        self.assertEqual(documento.cartorio, self.cartorio)
        self.assertEqual(documento.folha, '')  # #138: matrícula não tem folha

        url_upload = reverse('upload_documento_digital', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': documento.pk,
        })
        self.assertEqual(self.client.get(url_upload).status_code, 200)
        upload = self.client.post(url_upload, {'arquivo': SimpleUploadedFile(
            'novo-documento-smoke.pdf', self._pdf(textos=[None]),
            content_type='application/pdf',
        )})
        self.assertRedirects(upload, url_upload, fetch_redirect_response=False)
        anexo = documento.arquivos_digitais.get()
        self.assertEqual(anexo.nome_original, 'novo-documento-smoke.pdf')
        self.assertEqual(anexo.tipo_mime, 'application/pdf')
