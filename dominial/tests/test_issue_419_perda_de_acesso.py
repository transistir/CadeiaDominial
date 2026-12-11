"""Testes do #419 (parte 5) — perda de acesso legado na adoção.

Usuários atribuídos diretamente ao imóvel de origem por ``UserImovel``
(legado temporário da segregação #132) que não teriam acesso ao imóvel de
destino perderiam a visibilidade do documento com a mudança de dono. A
adoção deve ser recusada, sem mover o documento nem criar cópia.
"""

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from dominial.models import Documento, DocumentoImportado, UserImovel
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis

SERVICO = LancamentoDocumentoService.criar_documento_matricula_automatico


@override_settings(MEDIA_ROOT='/tmp/issue-419-media/')
class PerdaDeAcessoLegadoTest(Issue419Fixture, TestCase):
    """Adoção recusada quando usuário do UserImovel legado perderia acesso."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)
        cls.user_direto = User.objects.create_user(
            username='direto419', password='senha-419',
        )

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )
        self.imovel_b = self.criar_imovel(self.tis1, '200', nome='Imóvel B')
        UserImovel.objects.create(user=self.user_direto, imovel=self.imovel_a)

    def test_adocao_recusada_quando_usuario_legado_perde_acesso(self):
        """Usuário com acesso DIRETO a A (sem TI) não enxerga B: a adoção
        levanta ``ValidationError`` e nada muda."""
        documentos_antes = Documento.objects.count()
        importacoes_antes = DocumentoImportado.objects.count()

        with self.assertRaisesMessage(ValidationError, 'perderiam o acesso'):
            SERVICO(self.imovel_b, user=self.user)

        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_a.pk)
        self.assertEqual(Documento.objects.count(), documentos_antes)
        self.assertEqual(DocumentoImportado.objects.count(), importacoes_antes)

    def test_usuario_com_a_ti_do_destino_nao_bloqueia(self):
        """O mesmo usuário COM a TI1 atribuída enxerga B (for_user cobre pelo
        UserTI): não há perda de acesso e a adoção segue."""
        atribuir_tis(self.user_direto, self.tis1)

        doc = SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(doc.pk, self.doc_m200.pk)
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_b.pk)
