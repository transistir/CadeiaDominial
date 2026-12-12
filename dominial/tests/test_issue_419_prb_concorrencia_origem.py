"""Testes do #419 (PR B) — Postgres: corrida determinística do fluxo de origem.

Rode com::

    python manage.py test dominial.tests.test_issue_419_prb_concorrencia_origem \\
        --settings=cadeia_dominial.settings_postgres_test

Prova, de forma determinística, que a TRAVA advisory (e não a constraint
por-imóvel) é o que impede a duplicidade quando duas threads processam a
MESMA identidade de origem em imóveis DISTINTOS.

Dois testes:

- ``OrigemSemTravaTest`` (RED): a trava é neutralizada (no-op) e a barreira
  fica DENTRO de ``DocumentoIdentidadeService.resolver``, DEPOIS da resolução
  real. Cada thread resolve ``nao_encontrado`` e SÓ ENTÃO espera a outra antes
  de criar. Isso força a corrida que o bug exige: sem a trava, as duas criam
  cópias — 2 documentos. Barreira com timeout, threads daemon e checagem de
  threads vivas ao final: worker perdida vira FALHA, nunca hang.

- ``OrigemComTravaTest``: a trava é observada de DENTRO — ``mock.patch`` de
  ``dominial.services.lancamento_documento_service.travar_identidade`` com um
  wrapper que DELEGA à trava real e registra, por thread, tentativa →
  aquisição → liberação, marcando ``concorrencia`` se em qualquer momento
  houver mais de um thread dentro da seção crítica. A thread que adquire
  primeiro só prossegue depois de observar BLOQUEIO EFETIVO da outra: numa
  conexão SEPARADA, consulta ``pg_locks`` até existir backend esperando
  trava advisory (``NOT granted``) — tentativa REGISTRADA não basta, B pode
  ser suspensa antes de entrar na trava (timeout de 10 s sem waiter:
  estourou, o teste falha — nunca sucesso). Sem barreira no ``resolver`` e
  sem sleep fixo. Com a trava real: 1 documento, EXATAMENTE uma thread
  resolve ``nao_encontrado``, ``concorrencia`` nunca acontece e a segunda
  aquisição é posterior à liberação da primeira. Neutralizar a trava faz o
  teste falhar em QUALQUER escalonamento — B atrasada, suspensa após a
  tentativa ou desscheduled (ganchos ``atraso_por_thread`` /
  ``pausa_pos_tentativa``, exclusivos da prova de mutação externa).
"""

import itertools
import threading
import time
from contextlib import contextmanager
from unittest import mock, skipUnless

import psycopg2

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
                      start_gate=None, nomes_por_thread=None):
        try:
            close_old_connections()
            if nomes_por_thread is not None:
                nomes_por_thread[threading.get_ident()] = nome
            imovel = Imovel.objects.get(pk=imovel.pk)
            lancamento = Lancamento.objects.get(pk=lancamento.pk)
            cartorio = Cartorios.objects.get(pk=self.cartorio.pk)
            if start_gate is not None:
                start_gate.wait()  # start gate, sem timeout
            # Gancho EXCLUSIVO da prova de mutação externa (atrasar a thread
            # B para reproduzir o falso PASS da rodada 6). Ninguém define
            # ``atraso_por_thread`` na suíte — nenhum sleep fixo nos testes.
            atrasos = getattr(self, 'atraso_por_thread', None) or {}
            if atrasos.get(nome):
                time.sleep(atrasos[nome])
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
        # Worker que não terminou (ex.: presa numa barreira quebrada) é
        # FALHA, não hang — threads daemon não prendem o processo da suíte.
        vivas = [thread for thread in threads if thread.is_alive()]
        if vivas:
            self.fail(f'threads da corrida não terminaram: {vivas}')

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
            # Só libera quando as DUAS resolverem ``nao_encontrado`` — a
            # corrida é forçada; o timeout da barreira (30 s) transforma
            # worker perdida em ``BrokenBarrierError`` = FALHA, nunca hang.
            barreira.wait()
            return resultado

        return resolver

    def test_sem_trava_duas_threads_criam_dois_documentos(self):
        barreira = threading.Barrier(2, timeout=30)
        resultados = {}
        threads = [
            threading.Thread(
                target=self._rodar_origem, args=(
                    'a', self.imovel_a, self.lancamento_a, resultados,
                ), daemon=True,
            ),
            threading.Thread(
                target=self._rodar_origem, args=(
                    'b', self.imovel_b, self.lancamento_b, resultados,
                ), daemon=True,
            ),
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
    """Com a trava real, a seção crítica é serializada → 1 documento.

    A trava é instrumentada: ``travar_identidade`` é patcheada por um wrapper
    que DELEGA à trava real (``dominial.utils.identidade_lock``) e registra,
    por thread, tentativa → aquisição → liberação, além de contar os
    ``holders`` — threads dentro da seção crítica — e marcar
    ``concorrencia`` se houver mais de um no momento da aquisição. A thread
    que adquire primeiro só prossegue depois de observar BLOQUEIO EFETIVO da
    outra, consultando ``pg_locks`` numa conexão SEPARADA até existir backend
    esperando trava advisory (timeout de 10 s sem waiter: estourou, o teste
    falha — nunca sucesso; tentativa registrada não basta, B pode ser
    suspensa antes de entrar na trava). Sem barreira: o ``resolver`` só
    registra o status por thread e o retry de ``IntegrityError`` nunca
    propaga exceção de sincronização.

    Neutralizar a trava (wrapper delegando a um no-op) faz este teste falhar
    em QUALQUER escalonamento — inclusive com B atrasada 6 s ou suspensa
    depois da tentativa: ninguém jamais fica waiter, então a primeira thread
    esgota o timeout e falha; ou dois threads ficam dentro da seção crítica
    ao mesmo tempo (``concorrencia``), ou a segunda aquisição acontece antes
    da liberação da primeira, ou as duas resolvem ``nao_encontrado`` e criam
    2 documentos.
    """

    TIMEOUT_COMPANHEIRO = 10

    def _correr_com_trava_instrumentada(self):
        from dominial.utils import identidade_lock as modulo_trava

        nomes_por_thread = {}
        registros = []
        estado = {
            'holders': 0,
            'ja_adquiriram': 0,  # 1ª aquisição GLOBAL — holders zera entre seções
            'tentou': {},
            'concorrencia': False,
            'falha_espera': None,
        }
        mutex = threading.Lock()
        contador = itertools.count()

        def registrar(nome, evento):
            with mutex:
                seq = next(contador)
                registros.append(
                    {'nome': nome, 'evento': evento, 'seq': seq,
                     't': time.monotonic()},
                )
                if evento == 'tentativa':
                    estado['tentou'][nome] = seq

        def aguardar_bloqueio_efetivo_do_outro(nome, outro):
            """Quem adquire primeiro só prossegue vendo o outro BLOQUEADO.

            Consulta ``pg_locks`` numa conexão SEPARADA até existir backend
            esperando trava advisory (``locktype='advisory'`` e ``NOT
            granted``): só o bloqueio REAL fecha a janela em que B registra
            a tentativa e é suspensa antes da trava (achado r8). Timeout de
            10 s sem waiter: falha — com a trava neutralizada, ninguém
            jamais fica waiter, em QUALQUER escalonamento de B.
            """
            prazo = time.monotonic() + self.TIMEOUT_COMPANHEIRO
            observador = psycopg2.connect(
                **connection.get_connection_params(),
            )
            try:
                while time.monotonic() < prazo:
                    with observador.cursor() as cursor:
                        cursor.execute(
                            'SELECT count(*) FROM pg_locks '
                            "WHERE locktype = 'advisory' AND NOT granted",
                        )
                        if cursor.fetchone()[0] > 0:
                            return True
                    time.sleep(0.05)
            finally:
                observador.close()
            estado['falha_espera'] = (
                f'{outro} nunca foi observada BLOQUEADA na trava advisory '
                f'enquanto {nome} a mantinha — a corrida não foi estabelecida '
                f'(timeout de {self.TIMEOUT_COMPANHEIRO}s).'
            )
            return False

        @contextmanager
        def trava_instrumentada(tipo, numero_normalizado, cartorio_id):
            nome = nomes_por_thread.get(threading.get_ident(), '?')
            registrar(nome, 'tentativa')
            # Gancho EXCLUSIVO da prova externa de mutação (r8): pausa B
            # DEPOIS da tentativa e ANTES de entrar na trava — a janela do
            # falso PASS da r7. Ninguém define ``pausa_pos_tentativa`` na
            # suíte; o limite excede TIMEOUT_COMPANHEIRO para A esgotar a
            # espera do waiter PRIMEIRO.
            pausas = getattr(self, 'pausa_pos_tentativa_por_thread', None) or {}
            pausa = pausas.get(nome)
            if pausa is not None:
                pausa.wait(timeout=self.TIMEOUT_COMPANHEIRO + 5)
            # Delega à trava REAL, resolvida no módulo na hora da
            # chamada — a mutação externa de no-op é observada aqui.
            with modulo_trava.travar_identidade(
                tipo, numero_normalizado, cartorio_id,
            ):
                with mutex:
                    primeiro = estado['ja_adquiriram'] == 0
                    estado['ja_adquiriram'] += 1
                    estado['holders'] += 1
                    if estado['holders'] > 1:
                        estado['concorrencia'] = True
                try:
                    outro = 'b' if nome == 'a' else 'a'
                    if primeiro and not aguardar_bloqueio_efetivo_do_outro(
                        nome, outro,
                    ):
                        raise AssertionError(estado['falha_espera'])
                    registrar(nome, 'adquiriu')
                    yield
                finally:
                    registrar(nome, 'liberou')
                    with mutex:
                        estado['holders'] -= 1

        resultados = {}
        aquisicoes = []
        # UM gate para as duas threads; com timeout para o pior caso virar
        # ``BrokenBarrierError`` (resultado 'erro', teste falha) em vez de um
        # hang eterno. Threads daemon: um thread perdido não prende o
        # processo da suíte no fim da execução.
        start_gate = threading.Barrier(2, timeout=30)
        threads = [
            threading.Thread(
                target=self._rodar_origem,
                args=(nome, imovel, lancamento, resultados),
                kwargs={
                    'start_gate': start_gate,
                    'nomes_por_thread': nomes_por_thread,
                },
                daemon=True,
            )
            for nome, imovel, lancamento in (
                ('a', self.imovel_a, self.lancamento_a),
                ('b', self.imovel_b, self.lancamento_b),
            )
        ]
        with mock.patch.object(
            DocumentoIdentidadeService, 'resolver',
            side_effect=self._resolver_com_registro(nomes_por_thread, aquisicoes),
        ), mock.patch(
            'dominial.services.lancamento_documento_service.travar_identidade',
            trava_instrumentada,
        ):
            self._disparar(threads)
        return resultados, estado, registros, aquisicoes

    def _resolver_com_registro(self, nomes_por_thread, aquisicoes):
        """Registra o status de cada resolução, por thread — sem barreira, o
        retry de ``IntegrityError`` não propaga exceção de sincronização."""
        resolver_real = DocumentoIdentidadeService.resolver

        def resolver(identidade, queryset=None):
            resultado = resolver_real(identidade, queryset)
            nome = nomes_por_thread.get(threading.get_ident(), '?')
            aquisicoes.append({'nome': nome, 'status': resultado.status})
            return resultado

        return resolver

    def test_com_trava_resolucao_nunca_e_simultanea(self):
        resultados, estado, registros, aquisicoes = (
            self._correr_com_trava_instrumentada()
        )

        self.assertIsNone(estado['falha_espera'], estado['falha_espera'])
        self._afirmar_sucesso(resultados)
        self.assertEqual(self.documentos_400().count(), 1)

        primeiras = {}
        for resolucao in aquisicoes:
            primeiras.setdefault(resolucao['nome'], resolucao['status'])
        self.assertEqual(
            list(primeiras.values()).count('nao_encontrado'), 1,
            f'as duas threads resolveram simultaneamente: {aquisicoes}',
        )
        self.assertFalse(
            estado['concorrencia'],
            'houve momento com dois threads dentro da seção crítica — '
            f'a trava advisory não serializou: {registros}',
        )

        entradas = [r for r in registros if r['evento'] == 'adquiriu']
        saidas = [r for r in registros if r['evento'] == 'liberou']
        self.assertEqual(len(entradas), 2, registros)
        primeira, segunda = entradas
        self.assertNotEqual(primeira['nome'], segunda['nome'], registros)
        liberacao_primeira = next(
            saida for saida in saidas if saida['nome'] == primeira['nome']
        )
        self.assertGreaterEqual(
            segunda['t'], liberacao_primeira['t'],
            'a segunda aquisição aconteceu ANTES da liberação da primeira — '
            f'as seções críticas se sobrepõem: {registros}',
        )
