"""Testes do #419 (parte 2) — exclusão protegida, formulário e view.

Cenários cobertos aqui: exclusão com referência externa (7), validação do
``ImovelForm`` diante de identidade de documento existente (8) e o fluxo
de cadastro pela view adotando o documento (9).
"""

from unittest import mock

from django.contrib.auth.models import User  # noqa: F401 (simetria com fixtures)
from django.core.cache import cache
from django.db import transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse

from dominial.models import (
    Cartorios, Documento, DocumentoImportado, Imovel, Lancamento, LancamentoOrigem,
)
from dominial.forms import ImovelForm
from dominial.services.documento_identidade_service import (
    DocumentoIdentidadeService,
    ResultadoResolucaoDocumento,
)
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis
from dominial.utils.documento_identidade_utils import DocumentoIdentidade

SERVICO = LancamentoDocumentoService.criar_documento_matricula_automatico


@override_settings(MEDIA_ROOT='/tmp/issue-419-media/')
class ExclusaoComReferenciaExternaTest(Issue419Fixture, TestCase):
    """Cenário 7: pre_delete de Documento bloqueia referência externa."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)
        cls.outro_cartorio = Cartorios.objects.create(
            nome='Cartório Outro 419', cns='CNS-419-OUTRO',
            cidade='Outra cidade', estado='MS',
        )

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )

    def _criar_referencia_externa(self):
        """Imóvel C (300) declara M200 como origem estruturada de um
        lançamento seu — sem ``documento_origem``."""
        imovel_c = self.criar_imovel(self.tis1, '300', nome='Imóvel C')
        doc_m300 = self.criar_documento_principal(imovel_c, '300')
        return self.criar_lancamento(doc_m300, numero_documento_origem='M200')

    def _criar_origem_textual_externa(self, texto, cartorio_origem_id=None, tis=None):
        """Imóvel C (300) com lançamento cuja ``origem`` textual cita
        ``texto`` — sem origem estruturada nem ``documento_origem``.
        ``update()`` não dispara o signal de origens automáticas."""
        imovel_c = self.criar_imovel(tis or self.tis1, '300', nome='Imóvel C')
        doc_m300 = self.criar_documento_principal(imovel_c, '300')
        lancamento_c = self.criar_lancamento(doc_m300)
        updates = {'origem': texto}
        if cartorio_origem_id is not None:
            updates['cartorio_origem_id'] = cartorio_origem_id
        Lancamento.objects.filter(pk=lancamento_c.pk).update(**updates)
        return lancamento_c

    def _excluir(self, objeto):
        """Exclui e devolve o pk capturado ANTES: o ``delete()`` anula o pk
        da instância e deixaria o assert seguinte sempre verde."""
        pk = objeto.pk
        objeto.delete()
        return pk

    def test_documento_com_origem_estruturada_externa_bloqueia(self):
        lancamento_c = self._criar_referencia_externa()
        self.assertEqual(
            lancamento_c.origens_estruturadas.filter(
                numero_normalizado='200',
            ).count(),
            1,  # sanity: a origem estruturada existe
        )

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.doc_m200.delete()
        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

        # O imóvel dono também fica protegido enquanto a referência existir.
        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.imovel_a.delete()
        self.assertTrue(Imovel.objects.filter(pk=self.imovel_a.pk).exists())

    def test_origem_textual_igual_ao_numero_bloqueia(self):
        """Guarda textual: origem 'M200' de OUTRA cadeia também trava a
        exclusão do documento M200."""
        self._criar_origem_textual_externa('M200')

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.doc_m200.delete()
        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

    def test_origem_textual_com_espaco_bloqueia(self):
        """Variante de apresentação: 'M 200' (espaço após o prefixo) cita o
        M200 e trava a exclusão."""
        self._criar_origem_textual_externa('M 200')

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.doc_m200.delete()
        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

    def test_origem_textual_sem_prefixo_bloqueia(self):
        """Variante de apresentação: '200' (sem o M) cita o M200 do mesmo
        cartório/TI e trava a exclusão."""
        self._criar_origem_textual_externa('200')

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.doc_m200.delete()
        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

    def test_origem_textual_sem_prefixo_nao_bloqueia_transcricao(self):
        """O número sem prefixo é MATRÍCULA para o leitor canônico: '200' cita
        o M200, não a transcrição T200 — a exclusão do T200 é permitida."""
        imovel_d = self.criar_imovel(self.tis1, '400', nome='Imóvel D')
        doc_t200 = self.criar_documento_ancestral(
            imovel_d, '200', tipo='transcricao',
        )
        self._criar_origem_textual_externa('200')

        doc_pk = doc_t200.pk
        doc_t200.delete()
        self.assertFalse(Documento.objects.filter(pk=doc_pk).exists())

    def test_origem_textual_com_numero_mais_longo_nao_bloqueia(self):
        """Falso positivo do contains: a origem 'M2000' de outro imóvel não
        cita o M200 — a checagem é por limite de token e a exclusão do
        documento M200 deve funcionar."""
        self._criar_origem_textual_externa('M2000')

        self.assertFalse(Documento.objects.filter(pk=self._excluir(self.doc_m200)).exists())

    def test_origem_textual_de_outro_cartorio_nao_bloqueia(self):
        """Homônimo de outro cartório: a origem 'M200' com cartorio_origem
        diferente do cartório do documento é outra matrícula legítima e não
        trava a exclusão."""
        self._criar_origem_textual_externa(
            'M200', cartorio_origem_id=self.outro_cartorio.pk,
        )

        self.assertFalse(Documento.objects.filter(pk=self._excluir(self.doc_m200)).exists())

    def test_origem_textual_de_outra_ti_mesmo_cartorio_bloqueia(self):
        """TI não faz parte da identidade registral: a origem 'M200' lançada
        em imóvel de OUTRA TI, no MESMO cartório, resolve para este documento
        e trava a exclusão — senão ela quebraria a cadeia da outra TI."""
        self._criar_origem_textual_externa('M200', tis=self.tis2)

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.doc_m200.delete()
        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

    def test_origem_estruturada_tem_precedencia_sobre_texto(self):
        """A estrutura manda: com ``LancamentoOrigem`` apontando para OUTRO
        cartório, o texto legado 'M200' (e o ``cartorio_origem`` local) não é
        lido — a exclusão do M200 local é permitida."""
        imovel_c = self.criar_imovel(self.tis1, '300', nome='Imóvel C')
        doc_m300 = self.criar_documento_principal(imovel_c, '300')
        lancamento_c = self.criar_lancamento(
            doc_m300, numero_documento_origem='M200',
        )
        LancamentoOrigem.objects.filter(lancamento=lancamento_c).update(
            cartorio=self.outro_cartorio,
        )
        Lancamento.objects.filter(pk=lancamento_c.pk).update(origem='M200')

        doc_pk = self.doc_m200.pk
        self.doc_m200.delete()
        self.assertFalse(Documento.objects.filter(pk=doc_pk).exists())

    def test_exclusao_funciona_apos_remover_a_referencia_externa(self):
        lancamento_c = self._criar_referencia_externa()

        lancamento_c.origens_estruturadas.all().delete()
        self.assertFalse(Documento.objects.filter(pk=self._excluir(self.doc_m200)).exists())

        self.assertFalse(Imovel.objects.filter(pk=self._excluir(self.imovel_a)).exists())

    def test_documento_sem_referencia_externa_pode_ser_excluido(self):
        self.assertFalse(Documento.objects.filter(pk=self._excluir(self.doc_m100)).exists())

    def test_documento_adotado_nao_pode_ser_excluido(self):
        """Após a adoção, o documento vira origem da cadeia de B e não pode
        ser apagado (a cadeia antiga de A e o rastro de importação ficam)."""
        imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        SERVICO(imovel_b, user=self.user)

        # A adoção moveu o documento para B; sincroniza a instância em
        # memória antes de tentar a exclusão.
        self.doc_m200.refresh_from_db()

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.doc_m200.delete()

        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())
        self.assertTrue(
            DocumentoImportado.objects.filter(
                documento_id=self.doc_m200.pk,
                imovel_origem_id=self.imovel_a.pk,
            ).exists(),
        )


class FormularioMatriculaComDocumentoExistenteTest(Issue419Fixture, TestCase):
    """Cenário 8: ``ImovelForm`` diante de identidade de documento existente."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        cache.clear()

    def dados(self, matricula, tipo='matricula'):
        return {
            'nome': 'Imóvel 419',
            'matricula': matricula,
            'tipo_documento_principal': tipo,
            'observacoes': '',
            'proprietario_nome': 'Proprietário 419',
            'proprietario': '',
            'estado': self.cartorio.estado,
            'cidade': self.cartorio.cidade,
            'cartorio': str(self.cartorio.pk),
        }

    def test_criacao_com_ancestral_valida_e_expoe_aviso(self):
        self.criar_cadeia_a_com_ancestral_m200()

        form = ImovelForm(data=self.dados('200'), user=self.user)

        self.assertTrue(form.is_valid(), form.errors.as_json())
        self.assertIn('já existe na cadeia do imóvel', form.aviso_reaproveitamento)
        self.assertIn('reaproveitado', form.aviso_reaproveitamento)
        self.assertIn('1 lançamento', form.aviso_reaproveitamento)

    def test_criacao_com_matricula_atual_de_outro_imovel_invalida(self):
        imovel_x = self.criar_imovel(self.tis1, '200', nome='Imóvel X')
        self.criar_documento_principal(imovel_x, '200')

        form = ImovelForm(data=self.dados('200'), user=self.user)

        self.assertFalse(form.is_valid())
        self.assertIn('matricula', form.errors)
        self.assertIsNone(getattr(form, 'aviso_reaproveitamento', None))

    def test_edicao_para_identidade_de_documento_externo_invalida(self):
        self.criar_cadeia_a_com_ancestral_m200()
        imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

        form = ImovelForm(
            data=self.dados('200'), instance=imovel_b, user=self.user,
        )

        self.assertFalse(form.is_valid())
        self.assertIn('matricula', form.errors)

    def test_edicao_para_identidade_inexistente_valida(self):
        imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

        form = ImovelForm(
            data=self.dados('777'), instance=imovel_b, user=self.user,
        )

        self.assertTrue(form.is_valid(), form.errors.as_json())

    def test_edicao_sem_mudanca_de_identidade_nao_bloqueia(self):
        """Não piorar #212: salvar o imóvel sem trocar a matrícula continua
        válido, ainda que o documento da identidade exista."""
        imovel_a, _, _ = self.criar_cadeia_a_com_ancestral_m200()

        form = ImovelForm(
            data=self.dados('100'), instance=imovel_a, user=self.user,
        )

        self.assertTrue(form.is_valid(), form.errors.as_json())

    def _resolver_ambiguo(self):
        identidade = DocumentoIdentidade(
            tipo='matricula', numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )
        candidatos = (
            Documento(imovel=None, numero='M200'),
            Documento(imovel=None, numero='M200'),
        )
        return ResultadoResolucaoDocumento(
            status='ambiguo', identidade=identidade, candidatos=candidatos,
        )

    def test_edicao_ambigua_com_identidade_mudada_invalida(self):
        imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver_por_dados',
            return_value=self._resolver_ambiguo(),
        ):
            form = ImovelForm(
                data=self.dados('200'), instance=imovel_b, user=self.user,
            )
            self.assertFalse(form.is_valid())
            self.assertIn('matricula', form.errors)

    def test_edicao_ambigua_sem_mudanca_de_identidade_valida(self):
        imovel_a, _, _ = self.criar_cadeia_a_com_ancestral_m200()

        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver_por_dados',
            return_value=self._resolver_ambiguo(),
        ):
            form = ImovelForm(
                data=self.dados('100'), instance=imovel_a, user=self.user,
            )
            self.assertTrue(form.is_valid(), form.errors.as_json())


class ViewCadastroReaproveitaDocumentoTest(Issue419Fixture, TestCase):
    """Cenário 9: POST de cadastro de B adota o documento e mostra o aviso."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.client.force_login(self.user)
        self.url = reverse('imovel_cadastro', kwargs={'tis_id': self.tis1.id})
        self.post_data = {
            'nome': 'Imóvel B via view',
            'matricula': '200',
            'tipo_documento_principal': 'matricula',
            'proprietario_nome': 'Proprietário 419',
            'estado': self.cartorio.estado,
            'cidade': self.cartorio.cidade,
            'cartorio': self.cartorio.id,
        }

    def mensagens(self, response):
        return [m.message for m in response.wsgi_request._messages]

    def test_post_de_cadastro_adopta_o_documento_e_mostra_aviso(self):
        response = self.client.post(self.url, self.post_data)

        self.assertEqual(response.status_code, 302, response.status_code)

        imovel_b = Imovel.objects.get(
            matricula='200', terra_indigena_id=self.tis1,
        )
        documentos_200 = Documento.objects.filter(
            tipo__tipo='matricula',
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )
        self.assertEqual(documentos_200.count(), 1)
        self.assertEqual(documentos_200.get().imovel_id, imovel_b.pk)

        msgs = self.mensagens(response)
        self.assertTrue(
            any('reaproveitado' in m for m in msgs),
            f'Esperado aviso de reaproveitamento; mensagens: {msgs}',
        )
        self.assertFalse(
            any('criado automaticamente' in m for m in msgs),
            f'Documento adotado não deve ser anunciado como criado; {msgs}',
        )

    def test_post_de_cadastro_sem_documento_reaproveitavel_mantem_mensagem(self):
        self.post_data['matricula'] = '888'

        response = self.client.post(self.url, self.post_data)

        self.assertEqual(response.status_code, 302)
        msgs = self.mensagens(response)
        self.assertTrue(
            any('M888' in m for m in msgs),
            f'Esperada mensagem sobre o documento M888; mensagens: {msgs}',
        )
