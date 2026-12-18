"""Testes do #419 (PR B) — criação centralizada de documentos (SQLite).

Cobre os demais caminhos ATIVOS de criação além do cadastro de imóvel (PR A):
o card da cadeia (``obter_ou_criar_documento`` com
``adotar_como_matricula_atual=False`` e a view ``criar_documento_automatico``)
e o fluxo de origem do lançamento (``LancamentoOrigemService._criar_documento_origem``).

A identidade registral (tipo + número normalizado + cartório) é GLOBAL: a
ordem de cadastro não pode mudar o resultado e nenhum caminho ativo pode
duplicar um documento existente.
"""

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoDigital,
    Imovel,
    Lancamento,
)
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.services.lancamento_origem_service import LancamentoOrigemService
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis

OBTER_OU_CRIAR = LancamentoDocumentoService.obter_ou_criar_documento


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class CardReaproveitaIdentidadeTest(Issue419Fixture, TestCase):
    """Card da cadeia: ``obter_ou_criar_documento(adotar_como_matricula_atual=False)``."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

    def documentos_200(self):
        return Documento.objects.filter(
            tipo__tipo='matricula',
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )

    def test_identidade_existente_em_outro_imovel_reaproveita_sem_mover(self):
        """Card: identidade já existe em outro imóvel acessível → reaproveita
        SEM mover ``Documento.imovel`` (compartilhamento) e sem duplicar."""
        doc = OBTER_OU_CRIAR(
            self.imovel_b, 'matricula', 'M200', self.cartorio,
            user=self.user, adotar_como_matricula_atual=False,
        )

        self.assertEqual(self.documentos_200().count(), 1)
        self.assertEqual(doc.pk, self.doc_m200.pk)
        doc.refresh_from_db()
        self.assertEqual(doc.imovel_id, self.imovel_a.pk)

    def test_identidade_inexistente_cria_exatamente_um(self):
        antes = Documento.objects.count()

        doc = OBTER_OU_CRIAR(
            self.imovel_b, 'matricula', 'M400', self.cartorio,
            user=self.user, adotar_como_matricula_atual=False,
        )

        self.assertEqual(Documento.objects.count(), antes + 1)
        doc.refresh_from_db()
        self.assertEqual(doc.imovel_id, self.imovel_b.pk)
        self.assertEqual(doc.numero_normalizado, '400')

    def test_mesmo_numero_tipos_diferentes_distintos(self):
        """M200 (matrícula) e T200 (transcrição) são identidades distintas."""
        doc_t = OBTER_OU_CRIAR(
            self.imovel_b, 'transcricao', 'T200', self.cartorio,
            user=self.user, adotar_como_matricula_atual=False,
        )

        self.assertNotEqual(doc_t.pk, self.doc_m200.pk)
        self.assertEqual(doc_t.tipo.tipo, 'transcricao')
        self.assertEqual(
            Documento.objects.filter(
                numero_normalizado='200', cartorio_id=self.cartorio.id,
            ).count(),
            2,
        )

    def test_mesmo_numero_cartorios_diferentes_distintos(self):
        cartorio_b = Cartorios.objects.create(
            nome='Cartório B 419', cns='CNS-419-B',
            cidade='Cidade 419 B', estado='MS',
        )

        doc_b = OBTER_OU_CRIAR(
            self.imovel_b, 'matricula', 'M200', cartorio_b,
            user=self.user, adotar_como_matricula_atual=False,
        )

        self.assertNotEqual(doc_b.pk, self.doc_m200.pk)
        self.assertEqual(doc_b.cartorio_id, cartorio_b.pk)


class CardForaDoEscopoTest(Issue419Fixture, TestCase):
    """Card: identidade registral existente FORA do escopo do usuário."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user_ti2 = User.objects.create_user(
            username='prb-ti2', password='senha-419',
        )
        atribuir_tis(cls.user_ti2, cls.tis2)

    def test_identidade_fora_do_escopo_bloqueia_sem_criar(self):
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()  # TI1
        imovel_b_ti2 = self.criar_imovel(self.tis2, '300', nome='Imóvel B TI2')
        antes = Documento.objects.count()

        with self.assertRaisesMessage(ValidationError, 'outro escopo'):
            OBTER_OU_CRIAR(
                imovel_b_ti2, 'matricula', 'M200', self.cartorio,
                user=self.user_ti2, adotar_como_matricula_atual=False,
            )

        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_a.pk)


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class CardViewTest(Issue419Fixture, TestCase):
    """Card via view: ``criar_documento_automatico`` reaproveita sem duplicar."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.client = Client()
        self.client.login(username='usuario419', password='senha-419')

    def _url(self, imovel, codigo_origem):
        return reverse('criar_documento_automatico', kwargs={
            'tis_id': imovel.terra_indigena_id_id,
            'imovel_id': imovel.id,
            'codigo_origem': codigo_origem,
        })

    def _imovel_b_com_cartorio_resolvivel(self):
        imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')
        doc_b = self.criar_documento_principal(imovel_b, '300')
        # Origem estruturada M200: resolve o cartório pelo leitor canônico.
        self.criar_lancamento(doc_b, numero_documento_origem='M200')
        return imovel_b

    def test_view_reaproveita_identidade_em_outro_imovel(self):
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        imovel_b = self._imovel_b_com_cartorio_resolvivel()
        antes = Documento.objects.count()

        response = self.client.get(
            self._url(imovel_b, 'M200'),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['success'])
        self.assertEqual(response.json()['documento_id'], doc_m200.pk)
        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_a.pk)

    def test_view_adota_matricula_atual_quando_matricula_sem_prefixo(self):
        """A matrícula atual sem prefixo (``200``) casa com o card ``M200``.

        Antes (#419, PR B) a view comparava ``codigo_origem == imovel.matricula``
        em texto bruto: ``'M200' != '200'`` → cartório não resolvido → 400 sem
        adoção. Agora a identidade normalizada casa, o card ADOTA (move
        ``Documento.imovel``) e nenhum documento novo é criado.
        """
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        antes = Documento.objects.count()

        response = self.client.get(
            self._url(imovel_b, 'M200'),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['success'])
        self.assertEqual(response.json()['documento_id'], doc_m200.pk)
        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_b.pk)

    def test_view_identidade_fora_do_escopo_retorna_400(self):
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()  # TI1
        imovel_b_ti2 = self.criar_imovel(self.tis2, '300', nome='Imóvel B TI2')
        doc_b = self.criar_documento_principal(imovel_b_ti2, '300')
        self.criar_lancamento(doc_b, numero_documento_origem='M200')

        user_ti2 = User.objects.create_user(username='prb-view-ti2', password='senha-419')
        atribuir_tis(user_ti2, self.tis2)
        self.client.login(username='prb-view-ti2', password='senha-419')
        antes = Documento.objects.count()

        response = self.client.get(
            self._url(imovel_b_ti2, 'M200'),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('outro escopo', response.json()['error'])
        self.assertEqual(Documento.objects.count(), antes)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_a.pk)


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class OrigemReaproveitaIdentidadeTest(Issue419Fixture, TestCase):
    """Fluxo de origem: ``_criar_documento_origem`` reaproveita sem duplicar."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.digital = self.criar_documento_digital(self.doc_m200, self.user)
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')
        self.doc_b = self.criar_documento_principal(self.imovel_b, '300')
        self.lancamento_b = self.criar_lancamento(self.doc_b)

    def test_identidade_existente_em_outro_imovel_reaproveita_sem_mover(self):
        antes_doc = Documento.objects.count()
        antes_lanc = Lancamento.objects.count()

        resultado = LancamentoOrigemService._criar_documento_origem(
            self.imovel_b, self.lancamento_b,
            {'tipo': 'matricula', 'numero': 'M200'},
            self.cartorio,
            documentos_queryset=Documento.objects.all(),
        )

        self.assertIsNone(resultado)  # reaproveitado
        self.assertEqual(Documento.objects.count(), antes_doc)
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_a.pk)  # sem mover
        self.assertEqual(Lancamento.objects.count(), antes_lanc)
        self.assertTrue(
            DocumentoDigital.objects.filter(
                pk=self.digital.pk, documento_id=self.doc_m200.pk,
            ).exists(),
        )


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class CardAdotaMatriculaAtualTest(Issue419Fixture, TestCase):
    """Card da matrícula atual: ADOTA o documento (move) e reaproveitado=False."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def test_card_da_matricula_atual_adota_em_vez_de_reaproveitar(self):
        # O ancestral M200 (imóvel A) é a matrícula atual do imóvel B
        # (matrícula 200). O card deve ADOTAR (mover ``Documento.imovel``)
        # e informar ``reaproveitado=False`` (o imóvel ganhou seu principal).
        imovel_a, _, doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        imovel_b = Imovel.objects.get(pk=imovel_b.pk)  # matricula_normalizada (campo gerado)

        documento, reaproveitado = LancamentoDocumentoService.obter_ou_criar_documento_card(
            imovel_b, 'matricula', 'M200', self.cartorio, self.user,
        )

        self.assertFalse(reaproveitado)
        self.assertEqual(documento.pk, doc_m200.pk)
        doc_m200.refresh_from_db()
        self.assertEqual(doc_m200.imovel_id, imovel_b.pk)
        self.assertEqual(
            Documento.objects.filter(
                tipo__tipo='matricula', numero_normalizado='200',
                cartorio_id=self.cartorio.id,
            ).count(),
            1,
        )


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class DocumentoAdminGuardaIdentidadeTest(Issue419Fixture, TestCase):
    """Admin: criar uma cópia da mesma identidade registral é barrado (P2, #419).

    ``DocumentoAdmin.save_model`` salvava direto e permitia M200 em dois
    imóveis. A guarda vive agora em ``Documento.clean()``, que o ``ModelForm``
    do admin executa via ``full_clean()`` — o erro aparece no formulário e
    nenhum documento novo é gravado. Edições de documento existente seguem
    funcionando (a guarda só vale na criação, ``self._state.adding``).
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = User.objects.create_superuser(
            username='admin-419', password='senha-419',
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.admin)
        self.imovel_a, _, self.doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

    def _dados(self, imovel, numero='M200'):
        return {
            'imovel': imovel.pk,
            'tipo': self.doc_m200.tipo_id,
            'numero': numero,
            'data': timezone.localdate().isoformat(),
            'cartorio': self.cartorio.pk,
            'livro': '12',
            'folha': '345',
            'origem': '',
            'observacoes': '',
        }

    def test_criar_copia_em_outro_imovel_e_recusado_no_formulario(self):
        antes = Documento.objects.count()

        response = self.client.post(
            reverse('admin:dominial_documento_add'),
            self._dados(self.imovel_b),
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Documento.objects.count(), antes)
        self.assertContains(response, 'identidade registral')
        self.assertIn(
            'identidade registral',
            ' '.join(response.context['adminform'].form.non_field_errors()),
        )

    def test_criar_identidade_inexistente_em_outro_imovel_funciona(self):
        antes = Documento.objects.count()

        response = self.client.post(
            reverse('admin:dominial_documento_add'),
            self._dados(self.imovel_b, numero='M700'),
        )

        self.assertEqual(response.status_code, 302, response.content)
        self.assertEqual(Documento.objects.count(), antes + 1)

    def test_editar_documento_existente_continua_funcionando(self):
        dados = self._dados(self.imovel_a)
        dados['livro'] = '99'  # muda campo que não compõe a identidade

        response = self.client.post(
            reverse('admin:dominial_documento_change', args=[self.doc_m200.pk]),
            dados,
        )

        self.assertEqual(response.status_code, 302, response.content)
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.livro, '99')
