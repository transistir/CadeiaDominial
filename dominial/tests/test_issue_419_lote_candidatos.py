"""Testes do #419 (rodada 3) — guarda textual em lotes de candidatos.

A guarda de exclusão percorre TODOS os candidatos textuais em lotes
(``QuerySet.iterator``), confirmando cada um com o leitor canônico: nenhum
teto de candidatos pode substituir a confirmação (P2 da revisão), e a
leitura não pode custar uma query por candidato (N+1 do cartório de
fallback).
"""

from contextlib import ExitStack, contextmanager
from unittest import mock

from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import ProtectedError
from django.db.models.signals import pre_delete
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from dominial import signals as signals_mod
from dominial.models import (
    Cartorios, Documento, Lancamento, LancamentoOrigem,
)
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis


@contextmanager
def lote_pequeno(tamanho):
    """Reduz o lote de candidatos da guarda textual para ``tamanho``.

    A constante de lote trocou de papel entre as rodadas do #419: era o
    teto ``LIMITE_CANDIDATOS_TEXTO`` (acima dele a guarda bloqueava sem
    confirmar) e virou o tamanho de lote do ``iterator``
    (``TAMANHO_LOTE_CANDIDATOS_TEXTO``). O contexto reduz a que existir —
    com o teto antigo o teste reproduz o bloqueio indevido; com o lote,
    exercita a travessia de mais de um lote.
    """
    with ExitStack() as pilha:
        for nome in (
            'TAMANHO_LOTE_CANDIDATOS_TEXTO', 'LIMITE_CANDIDATOS_TEXTO',
        ):
            if hasattr(signals_mod, nome):
                pilha.enter_context(
                    mock.patch.object(signals_mod, nome, tamanho)
                )
        yield


@override_settings(MEDIA_ROOT='/tmp/issue-419-media/')
class LoteDeCandidatosTextuaisTest(Issue419Fixture, TestCase):
    """A decisão de bloquear atravessa os lotes; a leitura é em lote."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        atribuir_tis(cls.user, cls.tis1)
        cls.outro_cartorio = Cartorios.objects.create(
            nome='Cartório Outro 419-lote', cns='CNS-419-OUTRO-LOTE',
            cidade='Outra cidade', estado='MS',
        )

    def setUp(self):
        cache.clear()
        self.imovel_a, self.doc_m100, self.doc_m200 = (
            self.criar_cadeia_a_com_ancestral_m200()
        )

    def _criar_candidatos_com_origem_estruturada(self, estruturas):
        """Lançamentos candidatos em OUTRA cadeia (imóvel C): o texto
        ``'200'`` casa o pré-filtro regex, mas cada um tem origem
        ESTRUTURADA própria — é ela que decide a identidade. Devolve
        ``(lancamentos, documento)``: os lançamentos na ordem de criação
        (a guarda ordena por ``pk``) e o documento C que os recebeu."""
        doc_m300 = self._criar_cadeia_c()
        lancamentos = []
        for numero, cartorio in estruturas:
            lancamento = self.criar_lancamento(
                doc_m300, numero_documento_origem=numero,
            )
            LancamentoOrigem.objects.filter(lancamento=lancamento).update(
                cartorio=cartorio,
            )
            Lancamento.objects.filter(pk=lancamento.pk).update(origem='200')
            lancamentos.append(lancamento)
        return lancamentos, doc_m300

    def _criar_cadeia_c(self):
        """Imóvel C (300) fora da cadeia de A, com documento principal."""
        imovel_c = self.criar_imovel(self.tis1, '300', nome='Imóvel C')
        return self.criar_documento_principal(imovel_c, '300')

    def _adicionar_candidatos_textuais(self, doc_m300, quantidade):
        """Lançamentos candidatos apenas textuais: ``'área 200'`` casa o
        pré-filtro mas não cita documento algum, sem ``cartorio_origem`` e
        sem origem estruturada — o caminho de fallback lê o cartório do
        documento do lançamento (o alvo do N+1)."""
        for _ in range(quantidade):
            lancamento = self.criar_lancamento(doc_m300)
            Lancamento.objects.filter(pk=lancamento.pk).update(
                origem='área 200', cartorio_origem=None,
            )

    def _queries_da_guarda(self):
        """Dispara a guarda (``pre_delete``) do M200 e devolve as queries."""
        with CaptureQueriesContext(connection) as captura:
            pre_delete.send(sender=Documento, instance=self.doc_m200)
        return captura.captured_queries

    def test_lote_de_candidatos_falsos_nao_bloqueia(self):
        """Três candidatos com um lote de 2: todos são percorridos e
        confirmados um a um — textos que casam o pré-filtro mas apontam
        (estrutura) para OUTRA identidade não bloqueiam a exclusão."""
        self._criar_candidatos_com_origem_estruturada(
            [('M999', self.outro_cartorio)] * 3,
        )
        doc_pk = self.doc_m200.pk

        with lote_pequeno(2):
            self.doc_m200.delete()

        self.assertFalse(Documento.objects.filter(pk=doc_pk).exists())

    def test_lote_com_referencia_real_bloqueia(self):
        """Um candidato no SEGUNDO lote é referência real APENAS TEXTUAL
        ('M200' do cartório local, sem ``LancamentoOrigem`` nem
        ``documento_origem``): a guarda estruturada não o vê e o primeiro
        lote só confirma falsos — só a travessia do laço textual até o
        segundo lote bloqueia a exclusão."""
        _, doc_m300 = self._criar_candidatos_com_origem_estruturada([
            ('M999', self.outro_cartorio),
            ('M999', self.outro_cartorio),
        ])
        # ``update()`` não dispara o signal de origens automáticas e
        # ``criar_lancamento`` já grava ``cartorio_origem`` do cartório
        # local (o pré-filtro casa): o candidato existe SÓ no texto.
        lancamento_textual = self.criar_lancamento(doc_m300)
        Lancamento.objects.filter(pk=lancamento_textual.pk).update(origem='M200')

        with lote_pequeno(2):
            with self.assertRaises(ProtectedError):
                with transaction.atomic():
                    self.doc_m200.delete()

        self.assertTrue(Documento.objects.filter(pk=self.doc_m200.pk).exists())

    def test_contagem_de_queries_nao_cresce_com_candidatos(self):
        """A leitura dos candidatos é em lote (``iterator`` +
        ``select_related`` do cartório de fallback): 1 candidato e 5
        candidatos gastam o MESMO número de queries — sem N+1."""
        doc_m300 = self._criar_cadeia_c()
        self._adicionar_candidatos_textuais(doc_m300, 1)
        queries_com_1 = self._queries_da_guarda()
        self.assertTrue(queries_com_1)  # sanity: a guarda rodou de fato

        self._adicionar_candidatos_textuais(doc_m300, 4)
        queries_com_5 = self._queries_da_guarda()

        self.assertEqual(
            len(queries_com_1), len(queries_com_5),
            f'A guarda fez {len(queries_com_1)} queries com 1 candidato e '
            f'{len(queries_com_5)} com 5 — uma delas por candidato (N+1).',
        )
