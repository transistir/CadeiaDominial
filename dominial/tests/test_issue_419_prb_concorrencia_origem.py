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

- ``OrigemComTravaTest``: o MESMO patch de ``resolver`` (barreira DEPOIS da
  resolução real, com ``timeout=5``), agora provando a trava por
  observationalidade: cada thread registra o resultado da resolução e se viu
  a barreira quebrar. Com a trava real, A resolve ``nao_encontrado`` e espera
  na barreira; B não passa da trava advisory enquanto A não commitar. A
  estoura o timeout (``BrokenBarrierError``), cria e commita; só então B
  entra no ``resolver`` e encontra o documento. Asserções: 1 documento,
  EXATAMENTE uma thread com ``nao_encontrado`` e pelo menos uma com
  ``BrokenBarrierError`` — ou seja, as resoluções nunca foram simultâneas.
  Neutralizar a trava faz este teste falhar (a própria corrida do RED
  acontece); remover o start gate da versão antiga não provava nada, pois A
  podia criar e commitar antes de B resolver sem qualquer escalonamento
  favorável.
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

    def _rodar_origem(self, nome, imovel, lancamento, resultados,
                      start_gate=None, eventos=None, nomes_por_thread=None):
        try:
            close_old_connections()
            if eventos is not None:
                nomes_por_thread[threading.get_ident()] = nome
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
    """Com a trava real, as resoluções NUNCA são simultâneas → 1 documento.

    Mesmo patch de ``DocumentoIdentidadeService.resolver`` do teste RED, com
    ``threading.Barrier(2, timeout=5)`` DEPOIS da resolução real — e o
    ``resolver`` roda DENTRO da trava
    (``lancamento_documento_service._obter_ou_criar_documento``). Cada thread
    registra o resultado da resolução e se viu a barreira quebrar. O retry de
    ``IntegrityError`` chama o ``resolver`` de novo; a barreira quebrada
    levantaria ``BrokenBarrierError`` imediatamente — o patch captura e nunca
    propaga.
    """

    def _resolver_com_barreira(self, barreira, eventos, nomes_por_thread):
        resolver_real = DocumentoIdentidadeService.resolver

        def resolver(identidade, queryset=None):
            resultado = resolver_real(identidade, queryset)
            quebrou = False
            try:
                barreira.wait()  # timeout=5 definido no construtor
            except threading.BrokenBarrierError:
                quebrou = True
            nome = nomes_por_thread.get(threading.get_ident(), '?')
            eventos.setdefault(nome, []).append(
                {'status': resultado.status, 'barreira_quebrada': quebrou},
            )
            return resultado

        return resolver

    def _correr_com_barreira_no_resolver(self):
        barreira = threading.Barrier(2, timeout=5)
        eventos = {}
        nomes_por_thread = {}
        resultados = {}
        threads = [
            threading.Thread(
                target=self._rodar_origem,
                args=('a', self.imovel_a, self.lancamento_a, resultados),
                kwargs={'eventos': eventos, 'nomes_por_thread': nomes_por_thread},
            ),
            threading.Thread(
                target=self._rodar_origem,
                args=('b', self.imovel_b, self.lancamento_b, resultados),
                kwargs={'eventos': eventos, 'nomes_por_thread': nomes_por_thread},
            ),
        ]
        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver',
            side_effect=self._resolver_com_barreira(
                barreira, eventos, nomes_por_thread,
            ),
        ):
            self._disparar(threads)
        return resultados, eventos

    def test_com_trava_resolucao_nunca_e_simultanea(self):
        resultados, eventos = self._correr_com_barreira_no_resolver()

        self._afirmar_sucesso(resultados)
        self.assertEqual(self.documentos_400().count(), 1)
        primeiras = [eventos_thread[0]['status'] for eventos_thread in eventos.values()]
        self.assertEqual(
            primeiras.count('nao_encontrado'), 1,
            f'as duas threads resolveram simultaneamente: {eventos}',
        )
        quebradas = [
            evento['barreira_quebrada']
            for eventos_thread in eventos.values()
            for evento in eventos_thread
        ]
        self.assertTrue(
            any(quebradas),
            'nenhuma thread viu a barreira quebrar: as resoluções foram '
            'simultâneas ou o teste deixou de observá-las '
            f'(eventos: {eventos})',
        )
