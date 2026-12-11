"""Testes do #419 (PR B) — Postgres: corrida nos caminhos do PR B.

Rode com::

    python manage.py test dominial.tests.test_issue_419_prb_concorrencia_postgres \\
        --settings=cadeia_dominial.settings_postgres_test

Em produção a constraint do Postgres é por-imóvel
``UNIQUE (tipo_id, numero_normalizado, cartorio_id, imovel_id)``, que
PERMITE a cópia que o bug #419 cria. Estes testes simulam esse estado do
banco (derrubando a constraint global das migrations e instalando a
por-imóvel) e são ignorados fora do Postgres.

Aqui se prova que a TRAVA advisory (e não a constraint) é quem impede a
duplicidade no card (``obter_ou_criar_documento`` com adoção desligada) e
na disputa card × origem, ambos criando a mesma identidade em imóveis
DIFERENTES (a constraint por-imóvel aceitaria as duas cópias).
"""

import threading
from unittest import mock, skipUnless

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoTipo,
    Imovel,
    Lancamento,
    LancamentoTipo,
    Pessoas,
    TIs,
    UserTI,
)
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.services.lancamento_origem_service import LancamentoOrigemService
from dominial.utils.identidade_lock import travar_identidade

OBTER_OU_CRIAR = LancamentoDocumentoService.obter_ou_criar_documento

CONSTRAINT_GLOBAL = 'unique_documento_identidade_canonica'
CONSTRAINT_POR_IMOVEL = 'dominial_documento_identidade_por_imovel_419'


def _executar(sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)


def _trocar_constraint():
    """Troca a constraint global das migrations pela por-imóvel de produção."""
    _executar(
        f'ALTER TABLE dominial_documento '
        f'DROP CONSTRAINT IF EXISTS {CONSTRAINT_GLOBAL}'
    )
    _executar(
        f'ALTER TABLE dominial_documento '
        f'DROP CONSTRAINT IF EXISTS {CONSTRAINT_POR_IMOVEL}'
    )
    _executar(
        f'ALTER TABLE dominial_documento '
        f'ADD CONSTRAINT {CONSTRAINT_POR_IMOVEL} '
        f'UNIQUE (tipo_id, numero_normalizado, cartorio_id, imovel_id)'
    )


def _restaurar_constraint():
    """Restaura a constraint global (idempotente, à prova de falha anterior)."""
    _executar(
        f'ALTER TABLE dominial_documento '
        f'DROP CONSTRAINT IF EXISTS {CONSTRAINT_POR_IMOVEL}'
    )
    _executar(
        f'ALTER TABLE dominial_documento '
        f'ADD CONSTRAINT {CONSTRAINT_GLOBAL} '
        f'UNIQUE (tipo_id, numero_normalizado, cartorio_id)'
    )


class _ConcorrenciaBase(TransactionTestCase):
    """Fixture comum: dois imóveis na MESMA TI, cartório único, usuário da TI."""

    def setUp(self):
        _trocar_constraint()
        self.tis1 = TIs.objects.create(
            nome='TI 419 PRB', codigo='TI-419-PRB', etnia='Teste',
        )
        self.pessoa = Pessoas.objects.create(nome='Pessoa 419 PRB')
        self.cartorio = Cartorios.objects.create(
            nome='Cartório 419 PRB', cns='CNS-419-PRB',
            cidade='Cidade 419 PRB', estado='MS',
        )
        self.user = User.objects.create_user(username='prb419', password='senha-419')
        UserTI.objects.create(user=self.user, tis=self.tis1)
        self.imovel_a = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel A',
            proprietario=self.pessoa, matricula='100',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )
        self.imovel_b = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel B',
            proprietario=self.pessoa, matricula='200',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )

    def tearDown(self):
        Imovel.objects.all().delete()
        _restaurar_constraint()
        close_old_connections()

    def documentos_400(self):
        return Documento.objects.filter(
            numero_normalizado='400', cartorio_id=self.cartorio.id,
        )

    def _chamar_card(self, nome, imovel_id, barreira, resultados):
        def alvo():
            try:
                close_old_connections()
                barreira.wait(timeout=10)
                imovel = Imovel.objects.get(pk=imovel_id)
                usuario = User.objects.get(pk=self.user.pk)
                cartorio = Cartorios.objects.get(pk=self.cartorio.pk)
                doc = OBTER_OU_CRIAR(
                    imovel, 'matricula', 'M400', cartorio,
                    user=usuario, adotar_como_matricula_atual=False,
                )
                resultados[nome] = ('ok', doc.pk)
            except Exception as erro:  # a corrida não pode vazar exceção
                resultados[nome] = ('erro', repr(erro))
            finally:
                close_old_connections()
        return alvo

    def _chamar_origem(self, nome, lancamento_id, barreira, resultados):
        def alvo():
            try:
                close_old_connections()
                barreira.wait(timeout=10)
                imovel = Imovel.objects.get(pk=self.imovel_b.pk)
                lancamento = Lancamento.objects.get(pk=lancamento_id)
                cartorio = Cartorios.objects.get(pk=self.cartorio.pk)
                doc = LancamentoOrigemService._criar_documento_origem(
                    imovel, lancamento, {'tipo': 'matricula', 'numero': 'M400'},
                    cartorio, documentos_queryset=Documento.objects.all(),
                )
                resultados[nome] = ('ok', doc.pk if doc is not None else None)
            except Exception as erro:
                resultados[nome] = ('erro', repr(erro))
            finally:
                close_old_connections()
        return alvo


@skipUnless(
    connection.vendor == 'postgresql',
    'Corrida com pg_advisory_xact_lock só faz sentido no Postgres.',
)
class CardConcorrenciaTest(_ConcorrenciaBase):
    """Duas threads do card com a mesma identidade em imóveis distintos → 1 doc."""

    def test_duas_threads_card_resultam_um_documento(self):
        barreira = threading.Barrier(2)
        resultados = {}

        threads = [
            threading.Thread(
                target=self._chamar_card('card-a', self.imovel_a.pk, barreira, resultados),
            ),
            threading.Thread(
                target=self._chamar_card('card-b', self.imovel_b.pk, barreira, resultados),
            ),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        for nome in ('card-a', 'card-b'):
            self.assertEqual(
                resultados[nome][0], 'ok',
                f'{nome} falhou na corrida: {resultados[nome]}',
            )
        self.assertEqual(
            resultados['card-a'][1], resultados['card-b'][1],
            'As duas chamadas devem devolver o mesmo documento.',
        )
        self.assertEqual(self.documentos_400().count(), 1)


@skipUnless(
    connection.vendor == 'postgresql',
    'Corrida com pg_advisory_xact_lock só faz sentido no Postgres.',
)
class CardOrigemConcorrenciaTest(_ConcorrenciaBase):
    """Card e origem simultâneos com a mesma identidade → 1 doc."""

    def setUp(self):
        super().setUp()
        # Lançamento para o caminho de origem (identidade 'M999' não conflita).
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        self.doc_b = Documento.objects.create(
            imovel=self.imovel_b, tipo=tipo_matricula, numero='M999',
            data=timezone.localdate(), data_presumida=True,
            cartorio=self.cartorio,
        )
        tipo_inicio = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')[0]
        self.lancamento = Lancamento.objects.create(
            documento=self.doc_b, tipo=tipo_inicio,
            data=timezone.localdate(), origem='', cartorio_origem=self.cartorio,
        )

    def test_card_e_origem_simultaneos_resultam_um_documento(self):
        barreira = threading.Barrier(2)
        resultados = {}

        threads = [
            threading.Thread(
                target=self._chamar_card('card', self.imovel_a.pk, barreira, resultados),
            ),
            threading.Thread(
                target=self._chamar_origem('origem', self.lancamento.pk, barreira, resultados),
            ),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        for nome in ('card', 'origem'):
            self.assertEqual(
                resultados[nome][0], 'ok',
                f'{nome} falhou na corrida: {resultados[nome]}',
            )
        self.assertEqual(self.documentos_400().count(), 1)


@skipUnless(
    connection.vendor == 'postgresql',
    'Deadlock entre travas advisory só faz sentido no Postgres.',
)
class OrigensInvertidasConcorrenciaTest(_ConcorrenciaBase):
    """Dois lançamentos com origens em ordem invertida → sem deadlock, 1 doc/identidade."""

    def setUp(self):
        super().setUp()
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        self.doc_b = Documento.objects.create(
            imovel=self.imovel_b, tipo=tipo_matricula, numero='M999',
            data=timezone.localdate(), data_presumida=True,
            cartorio=self.cartorio,
        )
        tipo_inicio = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')[0]
        self.lancamento_a = Lancamento.objects.create(
            documento=self.doc_b, tipo=tipo_inicio, data=timezone.localdate(),
            origem='', cartorio_origem=self.cartorio, eh_inicio_matricula=True,
        )
        self.lancamento_b = Lancamento.objects.create(
            documento=self.doc_b, tipo=tipo_inicio, data=timezone.localdate(),
            origem='', cartorio_origem=self.cartorio, eh_inicio_matricula=True,
        )

    def test_origens_invertidas_terminam_sem_deadlock(self):
        barreira = threading.Barrier(2)
        resultados = {}

        def processar(nome, lancamento_id, origem):
            try:
                close_old_connections()
                barreira.wait(timeout=10)
                lancamento = Lancamento.objects.get(pk=lancamento_id)
                imovel = Imovel.objects.get(pk=self.imovel_b.pk)
                with transaction.atomic():
                    LancamentoOrigemService.processar_origens_automaticas(
                        lancamento, origem, imovel,
                        documentos_queryset=Documento.objects.all(),
                    )
                resultados[nome] = ('ok',)
            except Exception as erro:
                resultados[nome] = ('erro', repr(erro))
            finally:
                close_old_connections()

        threads = [
            threading.Thread(target=processar, args=('a', self.lancamento_a.pk, 'M100; M200')),
            threading.Thread(target=processar, args=('b', self.lancamento_b.pk, 'M200; M100')),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        for nome in ('a', 'b'):
            self.assertEqual(
                resultados[nome][0], 'ok',
                f'{nome} falhou na corrida: {resultados[nome]}',
            )
        self.assertEqual(
            Documento.objects.filter(
                numero_normalizado__in=['100', '200'], cartorio_id=self.cartorio.id,
            ).count(),
            2,
        )


@skipUnless(
    connection.vendor == 'postgresql',
    'Ambiguidade com a constraint por-imóvel só se reproduz no Postgres.',
)
class AmbiguidadePorImovelTest(_ConcorrenciaBase):
    """Dois documentos com a mesma identidade (por-imóvel) → erro, nada novo."""

    def test_ambiguidade_real_bloqueia_sem_criar(self):
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        Documento.objects.create(
            imovel=self.imovel_a, tipo=tipo_matricula, numero='M400',
            data=timezone.localdate(), cartorio=self.cartorio,
            livro='0', folha='0',
        )
        Documento.objects.create(
            imovel=self.imovel_b, tipo=tipo_matricula, numero='M400',
            data=timezone.localdate(), cartorio=self.cartorio,
            livro='0', folha='0',
        )
        imovel_c = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel C',
            proprietario=self.pessoa, matricula='500',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )
        antes = Documento.objects.count()

        with self.assertRaisesMessage(
            ValidationError, 'interrompida para evitar ambiguidade',
        ):
            OBTER_OU_CRIAR(
                imovel_c, 'matricula', 'M400', self.cartorio,
                user=self.user, adotar_como_matricula_atual=False,
            )

        self.assertEqual(Documento.objects.count(), antes)


@skipUnless(connection.vendor == 'postgresql', 'Savepoint por origem só faz sentido no Postgres.')
class SavepointPorOrigemTest(_ConcorrenciaBase):
    """Falha de uma origem no lote não derruba as demais; travas ordenadas."""

    def setUp(self):
        super().setUp()
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        self.doc_b = Documento.objects.create(imovel=self.imovel_b, tipo=tipo_matricula, numero='M999', data=timezone.localdate(), data_presumida=True, cartorio=self.cartorio)
        tipo_inicio = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')[0]
        self.lancamento = Lancamento.objects.create(documento=self.doc_b, tipo=tipo_inicio, data=timezone.localdate(), origem='', cartorio_origem=self.cartorio, eh_inicio_matricula=True)

    def test_falha_no_meio_nao_derruba_demais_e_travas_ordenadas(self):
        # Ordem NÃO canônica do POST: prova que travar_identidades ordena.
        ordem_travas = []
        real_travar = travar_identidade
        chamadas = {'n': 0}
        real_criar = LancamentoOrigemService._criar_documento_automatico_com_cartorio

        def criar_falha_real_no_meio(*args, **kwargs):
            # Erro SQL de VERDADE (divisão por zero) no meio do lote: aborta
            # a transação Postgres, que só o ROLLBACK TO SAVEPOINT recupera —
            # o mock de ``OperationalError`` não exercitava esse caminho.
            chamadas['n'] += 1
            if chamadas['n'] == 2:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT 1/0')
            return real_criar(*args, **kwargs)

        def travar_registrando(tipo, numero_normalizado, cartorio_id):
            ordem_travas.append((tipo, numero_normalizado, cartorio_id))
            return real_travar(tipo, numero_normalizado, cartorio_id)

        with mock.patch.object(
            LancamentoOrigemService, '_criar_documento_automatico_com_cartorio',
            side_effect=criar_falha_real_no_meio,
        ), mock.patch(
            'dominial.utils.identidade_lock.travar_identidade',
            side_effect=travar_registrando,
        ):
            mensagem = LancamentoOrigemService.processar_origens_automaticas(self.lancamento, 'M300; M100; M200', self.imovel_b, documentos_queryset=Documento.objects.all())

        self.assertEqual(Documento.objects.filter(numero_normalizado__in=['300', '200'], cartorio_id=self.cartorio.id).count(), 2)
        self.assertFalse(Documento.objects.filter(numero_normalizado='100', cartorio_id=self.cartorio.id).exists())
        self.assertIn('1 não puderam ser vinculadas', mensagem or '')
        self.assertEqual(ordem_travas, [('matricula', '100', self.cartorio.pk), ('matricula', '200', self.cartorio.pk), ('matricula', '300', self.cartorio.pk)])
