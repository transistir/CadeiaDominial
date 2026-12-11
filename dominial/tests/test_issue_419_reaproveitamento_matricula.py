"""Testes do #419 (parte 1) — adoção de documento pela matrícula atual.

Cenário: o imóvel A (matrícula 100) tem o documento M200 como ancestral da
sua cadeia. Ao cadastrar o imóvel B (matrícula 200) na MESMA TI,
``LancamentoDocumentoService.criar_documento_matricula_automatico`` deve
ADOTAR o documento M200 — preservando id, histórico, lançamentos, pessoas,
origens e PDFs — em vez de criar uma segunda cópia (hoje ele faz
``Documento.objects.create`` sem resolver identidade).

Cenários cobertos aqui: adoção (1), cadeia antiga (2), idempotência (3),
ambiguidade (4), bloqueio de matrícula atual de outro imóvel, cross-TI (5),
permissões via ``documentos_for_user`` (6) e identidade restrita FORA do
escopo do usuário (6b, D1/D3 do #132).
"""

from unittest import mock

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.core.cache import cache

from dominial.managers import ESCOPO_GLOBAL, documentos_for_user
from dominial.models import (
    Documento,
    DocumentoDigital,
    DocumentoImportado,
    DocumentoTipo,
    Imovel,
    Lancamento,
    LancamentoOrigem,
    LancamentoPessoa,
)
from dominial.services.documento_identidade_service import (
    DocumentoIdentidadeService,
    ResultadoResolucaoDocumento,
)
from dominial.services import lancamento_documento_service
from dominial.services.hierarquia_arvore_service import HierarquiaArvoreService
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis
from dominial.utils.documento_identidade_utils import DocumentoIdentidade


SERVICO = LancamentoDocumentoService.criar_documento_matricula_automatico


@override_settings(MEDIA_ROOT='/tmp/issue-419-media/')
class AdocaoDocumentoAncestralTest(Issue419Fixture, TestCase):
    """Cenário 1 e 3: adoção do ancestral M200 pelo imóvel B (mesma TI)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        cache.clear()  # tronco principal é cacheado por imovel_id
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.digital = self.criar_documento_digital(self.doc_m200, self.user)
        self.imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')

    def documentos_da_identidade_200(self):
        return Documento.objects.filter(
            tipo__tipo='matricula',
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )

    def test_adopta_o_ancestral_preservando_id_e_historico(self):
        """1: um único documento, mesmo ID, imóvel B e rastro A → B."""
        doc_adotado = SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(self.documentos_da_identidade_200().count(), 1)
        self.assertEqual(doc_adotado.pk, self.doc_m200.pk)

        doc_adotado.refresh_from_db()
        self.assertEqual(doc_adotado.imovel_id, self.imovel_b.pk)
        # Campos de conteúdo do documento adotado NÃO mudam.
        self.assertEqual(doc_adotado.livro, '12')
        self.assertEqual(doc_adotado.folha, '345')
        self.assertFalse(doc_adotado.data_presumida)

        # Lançamento, pessoas, origens estruturadas e PDF preservados.
        self.assertEqual(
            Lancamento.objects.filter(documento_id=self.doc_m200.pk).count(), 1,
        )
        self.assertEqual(
            LancamentoPessoa.objects.filter(
                lancamento__documento_id=self.doc_m200.pk,
            ).count(),
            1,
        )
        self.assertTrue(
            LancamentoOrigem.objects.filter(
                lancamento__documento_id=self.doc_m200.pk,
                numero_normalizado='150',
                tipo_documento='transcricao',
            ).exists(),
        )
        self.assertTrue(
            DocumentoDigital.objects.filter(
                pk=self.digital.pk, documento_id=self.doc_m200.pk,
            ).exists(),
        )

        # Rastro da reaproveitação: importação de A para B.
        self.assertTrue(
            DocumentoImportado.objects.filter(
                documento_id=self.doc_m200.pk,
                imovel_origem_id=self.imovel_a.pk,
            ).exists(),
        )

    def test_mecanismo_do_bug_sem_escopo_tambem_adopta(self):
        """Assinatura legada (sem user/escopo) também adota em vez de duplicar.

        Hoje este teste quebra com IntegrityError: o service cria a cópia e
        a constraint global ``unique_documento_identidade_canonica`` rejeita.
        """
        doc = SERVICO(self.imovel_b)

        self.assertEqual(self.documentos_da_identidade_200().count(), 1)
        self.assertEqual(doc.pk, self.doc_m200.pk)
        doc.refresh_from_db()
        self.assertEqual(doc.imovel_id, self.imovel_b.pk)

    def test_escopo_explicito_adopta(self):
        """``documentos_queryset`` explícito é respeitado na resolução."""
        doc = SERVICO(
            self.imovel_b,
            user=self.user,
            documentos_queryset=Documento.objects.all(),
        )
        self.assertEqual(doc.pk, self.doc_m200.pk)

    def test_segunda_chamada_para_o_mesmo_imovel_e_idempotente(self):
        """3: chamar o serviço duas vezes para B não muda nada."""
        primeiro = SERVICO(self.imovel_b, user=self.user)

        totais_antes = {
            'documentos': Documento.objects.count(),
            'importacoes': DocumentoImportado.objects.count(),
            'lancamentos': Lancamento.objects.count(),
        }

        segundo = SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(primeiro.pk, segundo.pk)
        self.assertEqual(segundo.pk, self.doc_m200.pk)
        self.assertEqual(Documento.objects.count(), totais_antes['documentos'])
        self.assertEqual(
            DocumentoImportado.objects.count(), totais_antes['importacoes'],
        )
        self.assertEqual(Lancamento.objects.count(), totais_antes['lancamentos'])


class CadeiaAntigaContinuaFuncionandoTest(Issue419Fixture, TestCase):
    """Cenário 2: a cadeia antiga do imóvel A segue resolvendo após a adoção."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        SERVICO(self.imovel_b, user=self.user)

    def test_identidade_do_imovel_a_continua_resolvendo(self):
        resultado = DocumentoIdentidadeService.resolver_por_dados(
            'matricula', '100', self.cartorio.id,
        )
        self.assertEqual(resultado.status, 'encontrado')
        self.assertEqual(resultado.documento.pk, self.doc_m100.pk)
        self.assertEqual(resultado.documento.imovel_id, self.imovel_a.pk)

    def test_identidade_200_resolve_para_o_documento_adotado(self):
        resultado = DocumentoIdentidadeService.resolver_por_dados(
            'matricula', '200', self.cartorio.id,
        )
        self.assertEqual(resultado.status, 'encontrado')
        self.assertEqual(resultado.documento.pk, self.doc_m200.pk)
        self.assertEqual(resultado.documento.imovel_id, self.imovel_b.pk)

    def test_documentos_for_user_continua_expondo_a_cadeia_antiga(self):
        visiveis = set(
            documentos_for_user(self.user).values_list('pk', flat=True),
        )
        self.assertIn(self.doc_m100.pk, visiveis)
        self.assertIn(self.doc_m200.pk, visiveis)

    def test_arvore_do_imovel_a_ainda_alcanca_o_ancestral_adotado(self):
        arvore = HierarquiaArvoreService.construir_arvore_cadeia_dominial(
            self.imovel_a, documentos_queryset=ESCOPO_GLOBAL,
        )
        ids = [d['id'] for d in arvore['documentos'] if d.get('id')]
        self.assertIn(self.doc_m200.pk, ids)


class BloqueiosTest(Issue419Fixture, TestCase):
    """Cenários 4 e 5: ambiguidade, matrícula atual de outro imóvel e cross-TI."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1, cls.tis2)

    def setUp(self):
        cache.clear()

    def resultado_ambiguo_falso(self):
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        identidade = DocumentoIdentidade(
            tipo='matricula',
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )
        candidatos = (
            Documento(imovel=None, tipo=tipo_matricula, numero='M200'),
            Documento(imovel=None, tipo=tipo_matricula, numero='M200'),
        )
        return ResultadoResolucaoDocumento(
            status='ambiguo', identidade=identidade, candidatos=candidatos,
        )

    def test_identidade_ambigua_bloqueia_sem_criar_terceira_copia(self):
        """4: ``ambiguo`` → ValidationError com a contagem de candidatos."""
        imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        antes = Documento.objects.count()

        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver_por_dados',
            return_value=self.resultado_ambiguo_falso(),
        ):
            with self.assertRaises(ValidationError) as contexto:
                SERVICO(imovel_b, user=self.user)

        self.assertIn('2', str(contexto.exception.messages))
        self.assertEqual(Documento.objects.count(), antes)
        self.assertEqual(imovel_b.documentos.count(), 0)

    def test_matricula_atual_de_outro_imovel_bloqueia(self):
        """Documento que é a matrícula atual de outro imóvel não é adotado."""
        imovel_x = self.criar_imovel(self.tis1, '200', nome='Imóvel X')
        doc_m200 = self.criar_documento_principal(imovel_x, '200')
        # Candidato NÃO salvo: a identidade de imóvel já pertence a X.
        candidato = Imovel(
            terra_indigena_id=self.tis1, nome='Imóvel B',
            proprietario=self.pessoa, matricula='200',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )
        antes = Documento.objects.count()

        with self.assertRaisesMessage(ValidationError, 'Já existe um imóvel'):
            SERVICO(candidato, user=self.user)

        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_x.pk)

    def test_documento_em_outra_ti_bloqueia_sem_copiar(self):
        """5: documento de A (TI1) não é adotado pelo B da TI2."""
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        imovel_b = self.criar_imovel(self.tis2, '200', nome='Imóvel B TI2')
        antes = Documento.objects.count()

        with self.assertRaisesMessage(ValidationError, 'outra TI'):
            SERVICO(imovel_b, user=self.user)

        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_a.pk)


class IdentidadeForaDoEscopoTest(Issue419Fixture, TestCase):
    """Cenário 6b: identidade registral existe FORA do escopo do usuário.

    O documento M200 vive na TI1, mas o usuário só tem a TI2: o resolvedor
    em escopo devolve ``nao_encontrado`` e, sem a proteção (D1/D3 do #132),
    o serviço criaria uma cópia cross-TI — que a constraint por-imóvel de
    produção aceita. A checagem booleana global (sem IDs/PII) bloqueia sem
    criar nada e sem revelar onde o documento está.
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis2)

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis2, '200', nome='Imóvel B TI2')

    def documentos_200(self):
        return Documento.objects.filter(
            tipo__tipo='matricula',
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )

    def test_criacao_bloqueada_sem_revelar_o_documento_restrito(self):
        """Usuário só da TI2 não cria cópia do M200 restrito à TI1."""
        antes = Documento.objects.count()

        with self.assertRaisesMessage(ValidationError, 'outro escopo'):
            SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(Documento.objects.count(), antes)
        self.assertEqual(self.documentos_200().count(), 1)
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_a.pk)
        self.assertEqual(
            self.doc_m200.imovel.terra_indigena_id_id, self.tis1.pk,
        )

    def test_colisao_restrita_no_handler_de_integrityerror_bloqueia(self):
        """Corrida: a criação colide e, no handler de ``IntegrityError``, a
        checagem global detecta a identidade fora do escopo → mensagem
        genérica em vez de criar ou vazar a origem.

        Para chegar ao handler, a checagem ANTES de criar é forçada a passar
        (1ª chamada devolve ``False``); no handler ela detecta (2ª chamada,
        ``True``). ``_criar_documento`` levanta ``IntegrityError``,
        simulando a colisão da constraint de identidade na corrida.
        """
        antes = Documento.objects.count()

        with mock.patch.object(
            lancamento_documento_service,
            'identidade_existe_fora_do_escopo',
            side_effect=[False, True],
        ), mock.patch.object(
            LancamentoDocumentoService, '_criar_documento',
            side_effect=IntegrityError,
        ):
            with self.assertRaisesMessage(ValidationError, 'outro escopo'):
                SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(Documento.objects.count(), antes)
        self.assertEqual(self.documentos_200().count(), 1)


class PermissoesEscopoTest(Issue419Fixture, TestCase):
    """Cenário 6: visibilidade antes/depois via ``documentos_for_user``."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')

    def test_usuario_da_ti_ve_o_documento_antes_e_depois(self):
        visiveis_antes = set(
            documentos_for_user(self.user).values_list('pk', flat=True),
        )
        self.assertIn(self.doc_m200.pk, visiveis_antes)

        SERVICO(self.imovel_b, user=self.user)

        visiveis_depois = set(
            documentos_for_user(self.user).values_list('pk', flat=True),
        )
        self.assertIn(self.doc_m200.pk, visiveis_depois)

    def test_usuario_sem_a_ti_nao_ve_o_documento(self):
        SERVICO(self.imovel_b, user=self.user)

        self.assertFalse(documentos_for_user(self.user_sem_acesso).exists())
        self.assertNotIn(
            self.doc_m200.pk,
            set(documentos_for_user(self.user_sem_acesso).values_list('pk', flat=True)),
        )
