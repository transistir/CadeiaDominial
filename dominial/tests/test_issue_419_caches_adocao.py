"""Testes do #419 (parte 1b) — invalidação de caches da adoção no COMMIT.

A adoção move o documento entre imóveis e registra a invalidação dos caches
derivados dos DOIS imóveis (origem e destino) via ``transaction.on_commit``
(ver ``LancamentoDocumentoService._adotar_documento_existente``): as
invalidações só rodam no COMMIT da transação — em rollback, os callbacks são
descartados (invalidar antes do commit recarregaria o cache com o estado
pré-adoção se a transação rolasse back).

Separado de ``test_issue_419_reaproveitamento_matricula`` pelo limite de 400
linhas por arquivo do CI (``scripts/check_file_size.py``).
"""

from unittest import mock

from django.core.cache import cache
from django.db import transaction
from django.test import TestCase, override_settings

from dominial.services.cache_service import CacheService
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis

SERVICO = LancamentoDocumentoService.criar_documento_matricula_automatico


@override_settings(MEDIA_ROOT='/tmp/issue-419-media/')
class AdocaoInvalidaCachesNoCommitTest(Issue419Fixture, TestCase):
    """O commit da adoção invalida os caches de A (origem) e B (destino)."""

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

    def test_commit_da_adocao_invalida_caches_dos_dois_imoveis(self):
        """Documentos e tronco principal de A (origem) e B (destino) são
        invalidados, nesta ordem, no commit da adoção."""
        with mock.patch.object(
            CacheService, 'invalidate_documentos_imovel',
        ) as invalidar_documentos, mock.patch.object(
            CacheService, 'invalidate_tronco_principal',
        ) as invalidar_tronco:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                SERVICO(self.imovel_b, user=self.user)

        # Sanity: a adoção aconteceu (senão o teste seria vazio).
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_b.pk)
        # As invalidações foram DEFERIDAS: chegaram via on_commit, não como
        # efeito colateral eager do save da adoção.
        self.assertEqual(len(callbacks), 2)
        for invalidar in (invalidar_documentos, invalidar_tronco):
            self.assertEqual(
                [chamada.args[0] for chamada in invalidar.call_args_list],
                [self.imovel_a.pk, self.imovel_b.pk],
            )

    def test_rollback_da_adocao_nao_invalida_caches(self):
        """Rollback da transação descarta os callbacks: nada é invalidado e o
        documento segue no imóvel de origem."""
        with mock.patch.object(
            CacheService, 'invalidate_documentos_imovel',
        ) as invalidar_documentos, mock.patch.object(
            CacheService, 'invalidate_tronco_principal',
        ) as invalidar_tronco:
            with self.assertRaises(RuntimeError):
                with self.captureOnCommitCallbacks(execute=True) as callbacks:
                    with transaction.atomic():
                        SERVICO(self.imovel_b, user=self.user)
                        raise RuntimeError('rollback simulado pós-adoção')

        self.assertEqual(callbacks, [])
        invalidar_documentos.assert_not_called()
        invalidar_tronco.assert_not_called()
        # Nada foi movido: o documento segue no imóvel de origem.
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_a.pk)
