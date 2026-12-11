"""Testes do #419 (PR B) — Postgres: corrida determinística do fluxo de origem.

Rode com::

    python manage.py test dominial.tests.test_issue_419_prb_concorrencia_origem \\
        --settings=cadeia_dominial.settings_postgres_test

Prova, de forma determinística, que a TRAVA advisory (e não a constraint
por-imóvel) é o que impede a duplicidade quando duas threads processam a
MESMA identidade de origem em imóveis DISTINTOS.

Dois testes, ambos SEM timeout como evidência (``threading.Barrier(2)`` sem
timeout — se uma thread não chegar, o teste trava, nunca passa por um
escalonamento favorável):

- ``OrigemSemTravaTest`` (RED): a trava é neutralizada (no-op) e a barreira
  fica DENTRO de ``DocumentoIdentidadeService.resolver``, DEPOIS da resolução
  real. Cada thread resolve ``nao_encontrado`` e SÓ ENTÃO espera a outra antes
  de criar. Isso força a corrida que o bug exige: sem a trava, as duas criam
  cópias — 2 documentos.

- ``OrigemComTravaTest``: a barreira é um start gate ANTES de entrar no
  serviço (sem patch de resolver). Com a trava real, uma thread resolve, cria
  e commita enquanto a outra espera na trava advisory e então encontra o
  documento criado — 1 documento. A serialização é garantida pela trava, não
  pelo escalonamento.
"""

import threading
from contextlib import contextmanager
from unittest import mock, skipUnless

from django.db import close_old_connections, connection
from django.utils import timezone

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoTipo,
    Imovel,
    Lancamento,
    LancamentoTipo,
)
from dominial.services.documento_identidade_service import DocumentoIdentidadeService
from dominial.services.lancamento_origem_service import LancamentoOrigemService
from dominial.tests.test_issue_419_prb_concorrencia_postgres import _ConcorrenciaBase


@contextmanager
def _trava_noop(*_args, **_kwargs):
    """Simula a ausência da trava advisory no teste RED do fluxo de origem.

    O caminho ``_criar_documento_origem`` delega a ``_obter_ou_criar_documento``,
    que adquire ``travar_identidade`` (singular) — única trava deste fluxo.
    """
    yield


class _OrigemConcorrenciaBase(_ConcorrenciaBase):
    """Fixture comum aos dois testes do fluxo de origem."""

    def setUp(self):
        super().setUp()
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        tipo_inicio = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')[0]
        self.doc_a = Documento.objects.create(
            imovel=self.imovel_a, tipo=tipo_matricula, numero='M999',
            data=timezone.localdate(), data_presumida=True,
            cartorio=self.cartorio,
        )
        self.doc_b = Documento.objects.create(
            imovel=self.imovel_b, tipo=tipo_matricula, numero='M998',
            data=timezone.localdate(), data_presumida=True,
            cartorio=self.cartorio,
        )
        self.lancamento_a = Lancamento.objects.create(
            documento=self.doc_a, tipo=tipo_inicio, data=timezone.localdate(),
            origem='', cartorio_origem=self.cartorio, eh_inicio_matricula=True,
        )
        self.lancamento_b = Lancamento.objects.create(
            documento=self.doc_b, tipo=tipo_inicio, data=timezone.localdate(),
            origem='', cartorio_origem=self.cartorio, eh_inicio_matricula=True,
        )

    def _rodar_origem(self, nome, imovel, lancamento, resultados, start_gate=None):
        try:
            close_old_connections()
            imovel = Imovel.objects.get(pk=imovel.pk)
            lancamento = Lancamento.objects.get(pk=lancamento.pk)
            cartorio = Cartorios.objects.get(pk=self.cartorio.pk)
            if start_gate is not None:
                start_gate.wait()  # start gate, sem timeout
            doc = LancamentoOrigemService._criar_documento_origem(
                imovel, lancamento,
                {'tipo': 'matricula', 'numero': 'M400'},
                cartorio, documentos_queryset=Documento.objects.all(),
            )
            resultados[nome] = ('ok', doc.pk if doc is not None else None)
        except Exception as erro:
            resultados[nome] = ('erro', repr(erro))
        finally:
            close_old_connections()

    def _disparar(self, threads):
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

    def _afirmar_sucesso(self, resultados, nomes=('a', 'b')):
        for nome in nomes:
            self.assertEqual(
                resultados[nome][0], 'ok',
                f'{nome} falhou na corrida: {resultados[nome]}',
            )


@skipUnless(
    connection.vendor == 'postgresql',
    'Corrida com pg_advisory_xact_lock só faz sentido no Postgres.',
)
class OrigemSemTravaTest(_OrigemConcorrenciaBase):
    """RED determinístico: sem a trava advisory, duas threads criam 2 docs."""

    def _resolver_com_barreira(self, barreira):
        resolver_real = DocumentoIdentidadeService.resolver

        def resolver(identidade, queryset=None):
            resultado = resolver_real(identidade, queryset)
            # Só libera quando as DUAS resolverem ``nao_encontrado`` — sem
            # timeout, a corrida é forçada em vez de esperada.
            barreira.wait()
            return resultado

        return resolver

    def test_sem_trava_duas_threads_criam_dois_documentos(self):
        barreira = threading.Barrier(2)
        resultados = {}
        threads = [
            threading.Thread(target=self._rodar_origem, args=(
                'a', self.imovel_a, self.lancamento_a, resultados,
            )),
            threading.Thread(target=self._rodar_origem, args=(
                'b', self.imovel_b, self.lancamento_b, resultados,
            )),
        ]

        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver',
            side_effect=self._resolver_com_barreira(barreira),
        ), mock.patch(
            'dominial.services.lancamento_documento_service.travar_identidade',
            _trava_noop,
        ):
            self._disparar(threads)

        self._afirmar_sucesso(resultados)
        self.assertEqual(self.documentos_400().count(), 2)


@skipUnless(
    connection.vendor == 'postgresql',
    'Corrida com pg_advisory_xact_lock só faz sentido no Postgres.',
)
class OrigemComTravaTest(_OrigemConcorrenciaBase):
    """Com a trava real, a mesma corrida serializa e resulta em 1 documento."""

    def test_com_trava_apenas_uma_thread_cria_um_documento(self):
        start_gate = threading.Barrier(2)
        resultados = {}
        threads = [
            threading.Thread(target=self._rodar_origem, args=(
                'a', self.imovel_a, self.lancamento_a, resultados, start_gate,
            )),
            threading.Thread(target=self._rodar_origem, args=(
                'b', self.imovel_b, self.lancamento_b, resultados, start_gate,
            )),
        ]

        self._disparar(threads)

        self._afirmar_sucesso(resultados)
        self.assertEqual(self.documentos_400().count(), 1)
