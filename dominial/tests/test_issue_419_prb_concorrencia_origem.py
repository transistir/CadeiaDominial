"""Testes do #419 (PR B) — Postgres: RED determinístico do fluxo de origem.

Rode com::

    python manage.py test dominial.tests.test_issue_419_prb_concorrencia_origem \\
        --settings=cadeia_dominial.settings_postgres_test

Prova, de forma determinística, que a TRAVA advisory (e não a constraint
por-imóvel) é o que impede a duplicidade quando duas threads processam a
MESMA identidade de origem em imóveis DISTINTOS.

A barreira fica DENTRO de ``DocumentoIdentidadeService.resolver``, DEPOIS da
resolução real: cada thread resolve ``nao_encontrado`` e só então espera a
outra antes de criar. Isso força a ordem que o bug exige — ambas resolvem
antes de qualquer uma criar — sem depender de timing.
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
    """Simula a ausência da trava advisory no teste RED do fluxo de origem."""
    yield


@skipUnless(
    connection.vendor == 'postgresql',
    'Corrida com pg_advisory_xact_lock só faz sentido no Postgres.',
)
class OrigemSemTravaRedTest(_ConcorrenciaBase):
    """RED determinístico do fluxo de origem: a trava (não a constraint) é o
    que impede a duplicidade.

    - Sem a trava (``_trava_noop``): as duas passam a barreira juntas e criam
      ``M400`` em imóveis DISTINTOS (a constraint por-imóvel aceita) → 2 docs.
    - Com a trava ligada: só a primeira resolve antes do commit; a segunda
      espera na trava advisory, e a barreira estoura por timeout (a segunda
      nem chega a resolver antes do commit) → 1 doc.
    """

    BARREIRA_TIMEOUT = 3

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

    def _rodar_origem(self, nome, imovel, lancamento, resultados):
        try:
            close_old_connections()
            imovel = Imovel.objects.get(pk=imovel.pk)
            lancamento = Lancamento.objects.get(pk=lancamento.pk)
            cartorio = Cartorios.objects.get(pk=self.cartorio.pk)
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

    def _resolver_com_barreira(self, barreira, real_resolver):
        def resolver(identidade, queryset=None):
            resultado = real_resolver(identidade, queryset)
            try:
                barreira.wait(timeout=self.BARREIRA_TIMEOUT)
            except threading.BrokenBarrierError:
                pass  # a outra thread não chegou (trava ligada): segue sozinha.
            return resultado
        return resolver

    def test_sem_trava_duas_threads_criam_dois_documentos(self):
        """RED: sem a trava advisory, duas threads da mesma identidade criam 2."""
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
            side_effect=self._resolver_com_barreira(
                barreira, DocumentoIdentidadeService.resolver,
            ),
        ), mock.patch(
            'dominial.services.lancamento_documento_service.travar_identidade',
            _trava_noop,
        ):
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)

        for nome in ('a', 'b'):
            self.assertEqual(
                resultados[nome][0], 'ok', f'{nome} falhou: {resultados[nome]}',
            )
        self.assertEqual(self.documentos_400().count(), 2)

    def test_com_trava_apenas_uma_thread_cria_um_documento(self):
        """Com a trava ligada, a mesma corrida resulta em 1 documento."""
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
            side_effect=self._resolver_com_barreira(
                barreira, DocumentoIdentidadeService.resolver,
            ),
        ):
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)

        for nome in ('a', 'b'):
            self.assertEqual(
                resultados[nome][0], 'ok', f'{nome} falhou: {resultados[nome]}',
            )
        self.assertEqual(self.documentos_400().count(), 1)
