"""Testes do #419 (parte 4) — exclusão conjunta de imóveis.

``Imovel.objects.filter(pk__in=[A, B]).delete()`` após a adoção do M200 por
B não pode ser bloqueado pelas referências ENTRE A e B: elas apontam para
objetos que também serão apagados (contexto de exclusão conjunta,
``utils/exclusao_contexto.py``). Referências de FORA do conjunto continuam
bloqueando com ``ProtectedError``.
"""

from django.core.cache import cache
from django.db import transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings

from dominial.models import Documento, Imovel, Lancamento
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis

SERVICO = LancamentoDocumentoService.criar_documento_matricula_automatico


@override_settings(MEDIA_ROOT='/tmp/issue-419-media/')
class ExclusaoConjuntaDeImoveisTest(Issue419Fixture, TestCase):
    """Exclusão conjunta vs. individual após a adoção A → B."""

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
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_b.pk)  # sanity

    def _referencias_de_a_para_m200(self):
        """Referências da cadeia de A para o M200: a estruturada
        (``LancamentoOrigem`` já criada pela fixture) e a textual ``'M200'``
        na ``origem`` do lançamento do M100 (``update()`` não dispara o
        signal de origens automáticas)."""
        lancamento_m100 = self.doc_m100.lancamentos.get()
        Lancamento.objects.filter(pk=lancamento_m100.pk).update(origem='M200')

    def test_exclusao_conjunta_de_a_e_b_funciona(self):
        """A adoção conecta as cadeias: apagar A e B JUNTOS apaga tudo, pois
        as referências entre eles sairão junto."""
        self._referencias_de_a_para_m200()

        Imovel.objects.filter(
            pk__in=[self.imovel_a.pk, self.imovel_b.pk],
        ).delete()

        self.assertFalse(
            Imovel.objects.filter(
                pk__in=[self.imovel_a.pk, self.imovel_b.pk],
            ).exists()
        )
        self.assertFalse(
            Documento.objects.filter(
                pk__in=[self.doc_m100.pk, self.doc_m200.pk],
            ).exists()
        )

    def test_exclusao_de_b_sozinho_bloqueia(self):
        """B sozinho não pode sair: a cadeia de A ainda referencia o M200 e
        A não está em exclusão."""
        self._referencias_de_a_para_m200()

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                self.imovel_b.delete()

        self.assertTrue(Imovel.objects.filter(pk=self.imovel_b.pk).exists())
        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

    def test_exclusao_de_a_sozinho_apos_adocao_funciona(self):
        """A pode sair: as referências de A para o M200 são apagadas junto
        (estão no contexto de exclusão) e o documento adotado fica em B."""
        self._referencias_de_a_para_m200()

        imovel_pk = self.imovel_a.pk
        self.imovel_a.delete()

        self.assertFalse(Imovel.objects.filter(pk=imovel_pk).exists())
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_b.pk)

    def test_documento_adotado_bloqueado_direto(self):
        """Excluir o documento adotado DIRETAMENTE (sem exclusão de imóvel)
        continua bloqueado: a referência externa de A é real e A não está em
        exclusão — remover ``DocumentoImportado`` da guarda não enfraquece.
        """
        self._referencias_de_a_para_m200()

        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                Documento.objects.get(pk=self.doc_m200.pk).delete()

        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())
