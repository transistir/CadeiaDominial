"""Testes do #419 (parte 3) — Postgres: mecanismo do bug e corrida.

Rode com::

    python manage.py test dominial.tests.test_issue_419_concorrencia_postgres \\
        --settings=cadeia_dominial.settings_postgres_test

Em produção a constraint do Postgres é por-imóvel
``UNIQUE (tipo_id, numero_normalizado, cartorio_id, imovel_id)``, o que
PERMITE a cópia que o bug #419 cria. Estes testes simulam esse estado do
banco (derrubando a constraint global das migrations e instalando a
por-imóvel) e são ignorados fora do Postgres.

Cenários: 10 (mecanismo do bug), 11 (chamadas concorrentes do serviço) e
12 (identidade restrita fora do escopo do usuário — D1/D3 do #132).
"""

import threading
import time
from unittest import skipUnless

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoImportado,
    DocumentoTipo,
    Imovel,
    Pessoas,
    TIs,
    UserTI,
)
from dominial.services.lancamento_documento_service import LancamentoDocumentoService
from dominial.utils.identidade_lock import travar_identidade

SERVICO = LancamentoDocumentoService.criar_documento_matricula_automatico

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


@skipUnless(
    connection.vendor == 'postgresql',
    'Simula a constraint por-imóvel do Postgres de produção; fora dele é no-op.',
)
class MecanismoBugConstraintPorImovelTest(TransactionTestCase):
    """Cenário 10: com a constraint por-imóvel, o serviço deve ADOTAR."""

    def setUp(self):
        _trocar_constraint()
        self.tis1 = TIs.objects.create(nome='TI 419 PG', codigo='TI-419-PG', etnia='Teste')
        self.pessoa = Pessoas.objects.create(nome='Pessoa 419 PG')
        self.cartorio = Cartorios.objects.create(
            nome='Cartório 419 PG', cns='CNS-419-PG',
            cidade='Cidade 419 PG', estado='MS',
        )
        self.user = User.objects.create_user(username='pg419', password='senha-419')
        UserTI.objects.create(user=self.user, tis=self.tis1)
        self.imovel_a = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel A',
            proprietario=self.pessoa, matricula='100',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        self.doc_m200 = Documento.objects.create(
            imovel=self.imovel_a, tipo=tipo_matricula, numero='M200',
            data=timezone.localdate(), cartorio=self.cartorio,
            livro='12', folha='345',
        )
        self.imovel_b = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel B',
            proprietario=self.pessoa, matricula='200',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )

    def tearDown(self):
        # A constraint global só pode voltar sem os dados de teste (o teste
        # do mecanismo deixa propositalmente 2 documentos com a mesma
        # identidade no banco). A exclusão em massa dos dois imóveis é
        # permitida pela guarda #419: ambos estão no contexto de exclusão
        # conjunta, então as referências entre eles não bloqueiam (o rastro
        # DocumentoImportado sai por cascade).
        DocumentoImportado.objects.all().delete()
        Imovel.objects.all().delete()
        _restaurar_constraint()

    def documentos_200(self):
        return Documento.objects.filter(
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )

    def test_constraint_por_imovel_permite_a_copia(self):
        """Prova o mecanismo: a cópia direta passa na constraint por-imóvel."""
        tipo_matricula = DocumentoTipo.objects.get(tipo='matricula')
        Documento.objects.create(
            imovel=self.imovel_b, tipo=tipo_matricula, numero='M200',
            data=timezone.localdate(), cartorio=self.cartorio,
            livro='0', folha='0',
        )
        self.assertEqual(self.documentos_200().count(), 2)

    def test_fluxo_original_sem_user_nao_duplica(self):
        """RED REAL: a duplicidade pelo fluxo ORIGINAL, sem a assinatura nova.

        Assinatura legada — exatamente como a view chamava antes do PR A.
        Na base antiga o serviço criava a 2ª cópia (que a constraint
        por-imóvel aceita) e este teste falhava com count 2; na
        implementação atual o documento é adotado e o count fica em 1.
        """
        doc = SERVICO(self.imovel_b)

        self.assertEqual(self.documentos_200().count(), 1)
        self.assertEqual(doc.pk, self.doc_m200.pk)
        doc.refresh_from_db()
        self.assertEqual(doc.imovel_id, self.imovel_b.pk)

    def test_servico_adopta_o_documento_ao_invez_de_duplicar(self):
        doc = SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(self.documentos_200().count(), 1)
        self.assertEqual(doc.pk, self.doc_m200.pk)
        doc.refresh_from_db()
        self.assertEqual(doc.imovel_id, self.imovel_b.pk)
        self.assertTrue(
            DocumentoImportado.objects.filter(
                documento_id=self.doc_m200.pk,
                imovel_origem_id=self.imovel_a.pk,
            ).exists(),
        )


@skipUnless(
    connection.vendor == 'postgresql',
    'Simula a constraint por-imóvel do Postgres de produção; fora dele é no-op.',
)
class IdentidadeForaDoEscopoTest(TransactionTestCase):
    """Cenário 12: identidade na TI1, usuário só da TI2 → bloqueia sem copiar.

    Sem a proteção (D1/D3 do #132), o serviço resolve ``nao_encontrado`` no
    escopo do usuário e cria a cópia em B — que a constraint por-imóvel de
    produção ACEITA, mantendo o bug #419 cross-TI. Com a proteção, a checagem
    booleana global levanta ``ValidationError`` e nada é criado.
    """

    def setUp(self):
        _trocar_constraint()
        self.tis1 = TIs.objects.create(
            nome='TI 419 escopo A', codigo='TI-419-ESC-A', etnia='Teste',
        )
        self.tis2 = TIs.objects.create(
            nome='TI 419 escopo B', codigo='TI-419-ESC-B', etnia='Teste',
        )
        self.pessoa = Pessoas.objects.create(nome='Pessoa escopo 419')
        self.cartorio = Cartorios.objects.create(
            nome='Cartório escopo 419', cns='CNS-419-ESC',
            cidade='Cidade escopo', estado='MS',
        )
        # Usuário com acesso APENAS à TI2.
        self.user = User.objects.create_user(username='escopo419', password='senha-419')
        UserTI.objects.create(user=self.user, tis=self.tis2)
        self.imovel_a = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel A escopo',
            proprietario=self.pessoa, matricula='100',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        self.doc_m200 = Documento.objects.create(
            imovel=self.imovel_a, tipo=tipo_matricula, numero='M200',
            data=timezone.localdate(), cartorio=self.cartorio,
            livro='12', folha='345',
        )
        self.imovel_b = Imovel.objects.create(
            terra_indigena_id=self.tis2, nome='Imóvel B escopo',
            proprietario=self.pessoa, matricula='200',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )

    def tearDown(self):
        Imovel.objects.all().delete()
        _restaurar_constraint()

    def documentos_200(self):
        return Documento.objects.filter(
            numero_normalizado='200',
            cartorio_id=self.cartorio.id,
        )

    def test_usuario_da_ti2_nao_cria_copia_do_documento_da_ti1(self):
        """Sem a proteção este cenário criava a 2ª cópia (constraint
        por-imóvel permite); com ela, ValidationError e 1 único documento."""
        antes = Documento.objects.count()

        with self.assertRaisesMessage(ValidationError, 'outro escopo'):
            SERVICO(self.imovel_b, user=self.user)

        self.assertEqual(Documento.objects.count(), antes)
        self.assertEqual(self.documentos_200().count(), 1)
        self.doc_m200.refresh_from_db()
        self.assertEqual(self.doc_m200.imovel_id, self.imovel_a.pk)
        self.assertEqual(
            self.doc_m200.imovel.terra_indigena_id_id, self.tis1.pk,
        )


@skipUnless(
    connection.vendor == 'postgresql',
    'Corrida com pg_advisory_xact_lock só faz sentido no Postgres.',
)
class ChamadasConcorrentesTest(TransactionTestCase):
    """Cenário 11: duas chamadas concorrentes para o mesmo imóvel → 1 doc.

    Este teste é de IDEMPOTÊNCIA sob concorrência do serviço (o estado final
    fica correto: um único documento, mesmo ID nas duas chamadas). Ele não
    prova a trava advisory por si só — a prova do primitivo (seções críticas
    com a mesma chave não se sobrepõem) está em
    ``TravaIdentidadePrimitivoTest``.
    """

    def setUp(self):
        _trocar_constraint()
        self.tis1 = TIs.objects.create(
            nome='TI 419 corrida', codigo='TI-419-CORRIDA', etnia='Teste',
        )
        self.pessoa = Pessoas.objects.create(nome='Pessoa corrida 419')
        self.cartorio = Cartorios.objects.create(
            nome='Cartório corrida 419', cns='CNS-419-CORRIDA',
            cidade='Cidade corrida 419', estado='MS',
        )
        self.user = User.objects.create_user(username='corrida419', password='senha-419')
        UserTI.objects.create(user=self.user, tis=self.tis1)
        self.imovel_b = Imovel.objects.create(
            terra_indigena_id=self.tis1, nome='Imóvel B corrida',
            proprietario=self.pessoa, matricula='400',
            tipo_documento_principal='matricula', cartorio=self.cartorio,
        )

    def tearDown(self):
        _restaurar_constraint()
        close_old_connections()

    def test_duas_chamadas_concorrentes_resultam_um_documento(self):
        barreira = threading.Barrier(2)
        resultados = {}

        def chamar(nome):
            try:
                close_old_connections()
                barreira.wait(timeout=10)
                imovel = Imovel.objects.get(pk=self.imovel_b.pk)
                usuario = User.objects.get(pk=self.user.pk)
                doc = SERVICO(imovel, user=usuario)
                resultados[nome] = ('ok', doc.pk)
            except Exception as erro:  # a corrida não pode vazar exceção
                resultados[nome] = ('erro', repr(erro))
            finally:
                close_old_connections()

        threads = [
            threading.Thread(target=chamar, args=('thread-1',)),
            threading.Thread(target=chamar, args=('thread-2',)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        for nome in ('thread-1', 'thread-2'):
            self.assertEqual(
                resultados[nome][0], 'ok',
                f'{nome} falhou na corrida: {resultados[nome]}',
            )
        self.assertEqual(
            resultados['thread-1'][1], resultados['thread-2'][1],
            'As duas chamadas devem devolver o mesmo documento.',
        )

        documentos = Documento.objects.filter(
            numero_normalizado='400',
            cartorio_id=self.cartorio.id,
        )
        self.assertEqual(documentos.count(), 1)
        self.assertEqual(documentos.get().imovel_id, self.imovel_b.pk)


@skipUnless(
    connection.vendor == 'postgresql',
    'pg_advisory_xact_lock só existe no Postgres.',
)
class TravaIdentidadePrimitivoTest(TransactionTestCase):
    """Primitivo da trava advisory (#419): duas seções críticas com a MESMA
    chave não se sobrepõem — a segunda só entra depois do commit da primeira.

    Prova o mecanismo isolado de ``travar_identidade``, sem o serviço; o
    serviço é coberto por ``ChamadasConcorrentesTest`` (idempotência sob
    concorrência).
    """

    def setUp(self):
        self.cartorio = Cartorios.objects.create(
            nome='Cartório trava 419', cns='CNS-419-TRAVA',
            cidade='Cidade trava', estado='MS',
        )

    def tearDown(self):
        close_old_connections()

    def test_secoes_com_a_mesma_chave_nao_sobrepoem(self):
        eventos = []  # (nome, 'in'/'out', monotonic) sob trava de lista
        trava_lista = threading.Lock()

        def secao_critica(nome):
            try:
                close_old_connections()
                with transaction.atomic():
                    with travar_identidade('matricula', '200', self.cartorio.id):
                        with trava_lista:
                            eventos.append((nome, 'in', time.monotonic()))
                        time.sleep(0.2)
                        with trava_lista:
                            eventos.append((nome, 'out', time.monotonic()))
            finally:
                close_old_connections()

        threads = [
            threading.Thread(target=secao_critica, args=('a',)),
            threading.Thread(target=secao_critica, args=('b',)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertEqual(
            len(eventos), 4, f'Seções incompletas (thread morta?): {eventos}',
        )
        por_nome = {}
        for nome, fase, momento in eventos:
            por_nome.setdefault(nome, {})[fase] = momento
        self.assertEqual(set(por_nome), {'a', 'b'})
        a_in, a_out = por_nome['a']['in'], por_nome['a']['out']
        b_in, b_out = por_nome['b']['in'], por_nome['b']['out']

        # Uma seção só pode começar depois que a outra terminou (e a
        # transação dela commitou): intervalos disjuntos.
        self.assertTrue(
            a_out <= b_in or b_out <= a_in,
            f'Seções críticas sobrepostas: {eventos}',
        )
        # Sanity: a trava não encurtou as seções (cada uma contém o sleep).
        self.assertGreaterEqual(a_out - a_in, 0.2)
        self.assertGreaterEqual(b_out - b_in, 0.2)
