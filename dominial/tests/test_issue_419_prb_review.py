"""Testes da revisão do PR B (#419) — correções P2/P3.

Cobre os itens da revisão do PR B:

- ``MM777`` rejeitado (normalização dupla criaria identidade errada);
- origem estruturada com prefixo contraditório (``matricula`` + ``T888``)
  falha fechado sem criar documento;
- card determina o cartório pelo leitor canônico (nunca ``icontains``);
- retry de ``IntegrityError`` com ``adotar=False`` reaproveita sem mover;
- card sem AJAX usa ``messages.info`` e redireciona para o documento.
"""

from unittest import mock

from django.contrib.messages import constants as message_constants
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from dominial.models import (
    Cartorios,
    Documento,
    Lancamento,
    LancamentoOrigem,
    LancamentoTipo,
)
from dominial.services import lancamento_documento_service
from dominial.services.documento_identidade_service import (
    DocumentoIdentidadeService,
    ResultadoResolucaoDocumento,
)
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.services.lancamento_origem_service import (
    LancamentoOrigemService,
    OrigemInvalidaError,
    OrigemRestritaError,
)
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis
from dominial.utils.documento_identidade_utils import DocumentoIdentidade

OBTER_OU_CRIAR = LancamentoDocumentoService.obter_ou_criar_documento


class PrefixoDuplicadoTest(Issue419Fixture, TestCase):
    """``MM777`` normaliza para ``M777`` e seria renormalizado → identidade errada."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

    def test_mm777_rejeitado_sem_criar_nem_reaproveitar(self):
        antes = Documento.objects.count()

        with self.assertRaisesMessage(ValueError, 'Número de documento inválido'):
            OBTER_OU_CRIAR(
                self.imovel_b, 'matricula', 'MM777', self.cartorio,
                user=self.user, adotar_como_matricula_atual=False,
            )

        self.assertEqual(Documento.objects.count(), antes)
        self.assertFalse(
            Documento.objects.filter(
                numero_normalizado='777', cartorio_id=self.cartorio.id,
            ).exists(),
        )


class OrigemPrefixoContraditorioTest(Issue419Fixture, TestCase):
    """``tipo=matricula`` + ``numero=T888`` falha fechado (#419, PR B)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')
        self.doc_b = self.criar_documento_principal(self.imovel_b, '300')
        self.lancamento_b = self.criar_lancamento(self.doc_b)

    def test_prefixo_contraditorio_nao_cria(self):
        antes = Documento.objects.count()

        with self.assertRaisesMessage(
            OrigemInvalidaError,
            'A origem "T888" tem prefixo incompatível com o tipo matrícula.',
        ):
            LancamentoOrigemService._criar_documento_origem(
                self.imovel_b, self.lancamento_b,
                {'tipo': 'matricula', 'numero': 'T888'},
                self.cartorio,
                documentos_queryset=Documento.objects.all(),
            )

        self.assertEqual(Documento.objects.count(), antes)
        self.assertFalse(
            Documento.objects.filter(
                numero_normalizado='888', cartorio_id=self.cartorio.id,
            ).exists(),
        )

    def test_origem_mm777_rejeitado_sem_criar(self):
        """MM777 normaliza para M777 e falha fechado no fluxo de origem."""
        antes = Documento.objects.count()

        with self.assertRaises(OrigemInvalidaError):
            LancamentoOrigemService._criar_documento_origem(
                self.imovel_b, self.lancamento_b,
                {'tipo': 'matricula', 'numero': 'MM777'},
                self.cartorio,
                documentos_queryset=Documento.objects.all(),
            )

        self.assertEqual(Documento.objects.count(), antes)

    def test_origem_prefixo_contraditorio_conta_como_falha(self):
        """Contraditório contabilizado como falha, nunca como origem restrita."""
        antes = Documento.objects.count()

        LancamentoOrigemService.definir_mapeamento(
            self.lancamento_b,
            [{
                'indice': 0,
                'origem': 'T888',
                'tipo_documento': 'matricula',
                'cartorio_id': self.cartorio.pk,
                'cartorio_nome': self.cartorio.nome,
            }],
        )
        mensagem = LancamentoOrigemService.processar_origens_automaticas(
            self.lancamento_b, 'T888', self.imovel_b,
            documentos_queryset=Documento.objects.all(),
        )

        self.assertEqual(Documento.objects.count(), antes)
        self.assertIn('não puderam ser vinculadas', mensagem or '')
        self.assertNotIn('outra TI', mensagem or '')


class OrigemSemDocumentosQuerysetTest(Issue419Fixture, TestCase):
    """``_criar_documento_origem`` sem ``documentos_queryset`` falha fechado (#419, PR B)."""

    def test_sem_documentos_queryset_levanta_typeerror_e_nao_cria(self):
        imovel = self.criar_imovel(self.tis1, '300', nome='Imóvel B')
        antes = Documento.objects.count()

        with self.assertRaisesMessage(TypeError, 'exige documentos_queryset explícito'):
            LancamentoOrigemService._criar_documento_origem(
                imovel, None, {'tipo': 'matricula', 'numero': 'M888'}, self.cartorio,
                documentos_queryset=None,
            )

        self.assertEqual(Documento.objects.count(), antes)


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class CardCartorioCanonicoTest(Issue419Fixture, TestCase):
    """Card: cartório determinado pelo leitor canônico, nunca por ``icontains``."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)
        cls.cartorio_b = Cartorios.objects.create(
            nome='Cartório B 419', cns='CNS-419-B',
            cidade='Cidade 419 B', estado='MS',
        )

    def setUp(self):
        self.client = Client()
        self.client.login(username='usuario419', password='senha-419')
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')
        self.doc_b = self.criar_documento_principal(self.imovel_b, '300')

    def _url(self, codigo_origem):
        return reverse('criar_documento_automatico', kwargs={
            'tis_id': self.imovel_b.terra_indigena_id_id,
            'imovel_id': self.imovel_b.id,
            'codigo_origem': codigo_origem,
        })

    def _criar_lancamento_com_origens_estruturadas(self):
        tipo_inicio = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')[0]
        lancamento = Lancamento(
            documento=self.doc_b, tipo=tipo_inicio,
            data=timezone.localdate(), origem='M111; M250',
            cartorio_origem=self.cartorio,  # legado A
            eh_inicio_matricula=True,
        )
        Lancamento.objects.bulk_create([lancamento])
        lancamento = Lancamento.objects.get(pk=lancamento.pk)
        LancamentoOrigem.objects.create(
            lancamento=lancamento, indice_origem=0,
            tipo_documento='matricula', numero='M111', cartorio=self.cartorio,
        )
        LancamentoOrigem.objects.create(
            lancamento=lancamento, indice_origem=1,
            tipo_documento='matricula', numero='M250', cartorio=self.cartorio_b,
        )
        return lancamento

    def test_codigo_origem_apenas_prefixo_responde_400(self):
        """Código só com prefixo (M) normaliza para vazio → 400, não 500."""
        response = self.client.get(
            self._url('M'), HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('não é válido', response.json()['error'])

    def test_cartorio_da_origem_estruturada_vence_o_legado(self):
        """Origem M250 estruturada em B: cria em B, nunca em A (cartório legado)."""
        self._criar_lancamento_com_origens_estruturadas()

        response = self.client.get(
            self._url('M250'), HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['success'])
        criado = Documento.objects.get(imovel=self.imovel_b, numero_normalizado='250')
        self.assertEqual(criado.cartorio_id, self.cartorio_b.pk)
        self.assertFalse(
            Documento.objects.filter(
                imovel=self.imovel_b, numero_normalizado='250',
                cartorio_id=self.cartorio.pk,
            ).exists(),
        )

    def test_ambiguidade_de_cartorio_recusa_sem_adivinhar(self):
        """M250 em A e em B ao mesmo tempo → recusa (não determina cartório)."""
        self._criar_lancamento_com_origens_estruturadas()
        tipo_inicio = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')[0]
        lancamento = Lancamento(
            documento=self.doc_b, tipo=tipo_inicio,
            data=timezone.localdate(), origem='M250',
            cartorio_origem=self.cartorio,
        )
        Lancamento.objects.bulk_create([lancamento])
        lancamento = Lancamento.objects.get(pk=lancamento.pk)
        LancamentoOrigem.objects.create(
            lancamento=lancamento, indice_origem=0,
            tipo_documento='matricula', numero='M250', cartorio=self.cartorio,
        )
        antes = Documento.objects.count()

        response = self.client.get(
            self._url('M250'), HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn(
            'Não foi possível determinar o cartório', response.json()['error'],
        )
        self.assertEqual(Documento.objects.count(), antes)


class RetryIntegrityErrorTest(Issue419Fixture, TestCase):
    """Retry de ``IntegrityError`` com ``adotar=False`` reaproveita sem mover."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

    def test_retry_integrityerror_devolve_existente_sem_mover(self):
        identidade = DocumentoIdentidade('matricula', 'M200', self.cartorio.pk)
        nao_encontrado = ResultadoResolucaoDocumento(
            status='nao_encontrado', identidade=identidade,
        )
        encontrado = ResultadoResolucaoDocumento(
            status='encontrado', identidade=identidade,
            documento=self.doc_m200,
        )

        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver',
            side_effect=[nao_encontrado, encontrado],
        ), mock.patch.object(
            lancamento_documento_service,
            'identidade_existe_fora_do_escopo',
            return_value=False,
        ), mock.patch.object(
            LancamentoDocumentoService, '_criar_documento',
            side_effect=IntegrityError,
        ):
            documento, criado = LancamentoDocumentoService._obter_ou_criar_documento(
                self.imovel_b, 'matricula', 'M200', self.cartorio,
                user=self.user, adotar_como_matricula_atual=False,
                retornar_criado=True,
            )

        self.assertFalse(criado)
        self.assertEqual(documento.pk, self.doc_m200.pk)
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_a.pk)


class AdocaoCartorioDiferenteTest(Issue419Fixture, TestCase):
    """Adoção com cartório diferente do imóvel: recusa com mensagem clara."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)
        cls.cartorio_b = Cartorios.objects.create(
            nome='Cartório B 419', cns='CNS-419-B',
            cidade='Cidade 419 B', estado='MS',
        )

    def test_adocao_com_cartorio_diferente_do_imovel_recusa(self):
        from dominial.models import DocumentoTipo

        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        imovel_a = self.criar_imovel(self.tis1, '100', nome='Imóvel A')
        # Documento M200 no cartório B, em outro imóvel da mesma TI.
        doc_m200 = Documento.objects.create(
            imovel=imovel_a, tipo=tipo_matricula, numero='M200',
            data=timezone.localdate(), cartorio=self.cartorio_b,
        )
        imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        antes = Documento.objects.count()

        with self.assertRaisesMessage(
            ValidationError,
            'A matrícula atual do imóvel deve usar o cartório do imóvel.',
        ):
            OBTER_OU_CRIAR(
                imovel_b, 'matricula', 'M200', self.cartorio_b,
                user=self.user, adotar_como_matricula_atual=True,
            )

        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_a.pk)


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class CardNaoAjaxTest(Issue419Fixture, TestCase):
    """Card sem AJAX: ``messages.info`` + redirect para documento reaproveitado."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.client = Client()
        self.client.login(username='usuario419', password='senha-419')

    def test_card_sem_ajax_reaproveita_e_redireciona_200(self):
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')
        doc_b = self.criar_documento_principal(imovel_b, '300')
        # Origem estruturada M200 resolve o cartório pelo leitor canônico.
        self.criar_lancamento(doc_b, numero_documento_origem='M200')

        url = reverse('criar_documento_automatico', kwargs={
            'tis_id': imovel_b.terra_indigena_id_id,
            'imovel_id': imovel_b.id,
            'codigo_origem': 'M200',
        })
        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('documento_detalhado', kwargs={
            'tis_id': imovel_b.terra_indigena_id_id,
            'imovel_id': imovel_b.id,
            'documento_id': doc_m200.pk,
        }))
        # Reaproveitado → messages.info (não success).
        mensagens = [
            m for m in get_messages(response.wsgi_request)
            if m.level == message_constants.INFO
        ]
        self.assertTrue(mensagens, 'esperada mensagem info de reaproveitamento')
        # O redirect para o documento de OUTRO imóvel continua acessível.
        self.assertEqual(self.client.get(response.url).status_code, 200)
