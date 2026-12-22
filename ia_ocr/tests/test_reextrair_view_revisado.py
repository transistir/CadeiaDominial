"""POST de reextração pela rota existente, com o job em ``extraido`` e em
``revisado``.

O botão "Extrair novamente" reaproveita ``extrair_campos_ocr``: nova
``ExtracaoSugerida`` vigente e redirect para a revisão. Em ``revisado`` o
job NÃO transiciona (só ``concluido``/``texto_confirmado`` viram
``extraido``) e o casamento P7 preserva os atos já salvos sem duplicata.
"""

from unittest import mock

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from dominial.models import Lancamento
from ia_ocr import estados, revisao_ato
from ia_ocr.models import OcrJob

from .payloads_extracao import TEXTO_PAGINA_1, payload_registro
from .test_revisao_formulario_reextracao_p7 import P7Base
from .test_revisao_formulario_view_base import RevisaoFormularioBase


def _confirmar_paginas(job):
    """O serviço exige toda página confirmada — o que a revisão já deixou."""
    agora = timezone.now()
    for pagina in job.paginas.all():
        pagina.texto_confirmado = pagina.texto_ocr
        pagina.confirmado_em = agora
        pagina.save(update_fields=['texto_confirmado', 'confirmado_em'])


def _ligar_backend(teste, payload, job):
    """Backend falso com o MESMO contrato dos testes de extração."""
    backend = mock.Mock(spec=['extrair'])
    backend.extrair.return_value = {
        'extracao': payload,
        'dpi': 300,
        'paginas': [
            {'pagina': pagina.numero_pagina, 'texto_corrigido': TEXTO_PAGINA_1}
            for pagina in job.paginas.all()
        ],
    }
    patcher = mock.patch(
        'ia_ocr.services.get_extracao_backend', return_value=backend,
    )
    patcher.start()
    teste.addCleanup(patcher.stop)


@override_settings(EXTRACAO_HTTP_TIMEOUT_SECONDS=30)
class ReextrairPelaRotaTest(RevisaoFormularioBase):
    """O POST cria vigente nova em ``extraido`` e em ``revisado``."""

    def setUp(self):
        super().setUp()
        _confirmar_paginas(self.job)

    def url_extrair(self):
        return reverse('extrair_campos_ocr', kwargs=self.kwargs())

    def test_post_em_extraido_cria_vigente_nova_e_vai_para_a_revisao(self):
        _ligar_backend(self, payload_registro(self.job.job_id), self.job)
        vigente = self.extracao

        resposta = self.client.post(self.url_extrair())

        self.assertRedirects(
            resposta, self.url_entrada(), fetch_redirect_response=False,
        )
        self.assertIn(
            'Extração concluída. Revise cada ato no formulário.',
            self.mensagens(resposta),
        )
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, estados.EXTRAIDO)
        nova = self.job.extracao_vigente()
        self.assertNotEqual(nova.pk, vigente.pk)
        self.assertEqual(self.job.extracoes.count(), 2)

    def test_post_em_revisado_cria_vigente_nova_sem_transicionar(self):
        _ligar_backend(self, payload_registro(self.job.job_id), self.job)
        OcrJob.objects.filter(pk=self.job.pk).update(status=estados.REVISADO)

        resposta = self.client.post(self.url_extrair())

        self.assertRedirects(
            resposta, self.url_entrada(), fetch_redirect_response=False,
        )
        self.assertIn(
            'Extração concluída. Revise cada ato no formulário.',
            self.mensagens(resposta),
        )
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, estados.REVISADO)
        self.assertFalse(self.job.transicoes.exists())
        self.assertEqual(self.job.extracoes.count(), 2)
        self.assertTrue(self.job.extracao_vigente().campos.exists())


@override_settings(EXTRACAO_HTTP_TIMEOUT_SECONDS=30)
class ReextrairPelaViewPreservaSalvosTest(P7Base):
    """P7 pelo caminho do botão: reextração em ``revisado`` via POST na rota.

    O único ato salvo (de dois) deixa o job em ``revisado`` — exatamente o
    estado do botão. A reextração lê os MESMOS atos: o salvo continua
    ``importado`` vinculado ao MESMO lançamento e nada novo é gravado.
    """

    def setUp(self):
        super().setUp()
        self.job.extracoes.all().delete()
        textos = ('construção de casa sede', 'retificação de área')
        self.extracao = self._aberta(self._payload_de_transcricao(textos))
        _confirmar_paginas(self.job)
        _ligar_backend(
            self, self._payload_de_transcricao(textos), self.job,
        )

    def url_extrair(self):
        return reverse('extrair_campos_ocr', kwargs=self.kwargs())

    def test_ato_salvo_continua_importado_sem_duplicata(self):
        self.salvar(0, numero_lancamento_simples='1')  # AV1 M237
        primeiro = self._lancamento('AV1 M237')
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, estados.REVISADO)  # estado do botão
        antes = self.contagens()

        resposta = self.client.post(self.url_extrair())

        self.assertRedirects(
            resposta, self.url_entrada(), fetch_redirect_response=False,
        )
        nova = self.job.extracao_vigente()
        self.assertNotEqual(nova.pk, self.extracao.pk)
        self.assertEqual(
            [
                (ato['estado'], ato['lancamento_id'], ato['pode_ja_salvo'])
                for ato in revisao_ato.atos_da_revisao(nova)
            ],
            [
                ('importado', primeiro.pk, False),
                ('pendente', None, False),
            ],
        )
        self.assertEqual(self.contagens(), antes)
        self.assertEqual(Lancamento.objects.count(), 1)
        self.assertTrue(
            Lancamento.objects.filter(pk=primeiro.pk).exists(),
        )
