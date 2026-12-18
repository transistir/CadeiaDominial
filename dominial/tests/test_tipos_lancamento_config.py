"""Configuração semeada dos tipos de lançamento (ajustes pós-entrega).

Feedback dos analistas: avisos onde não se aplicam. Dois contratos:

- o SEED (``criar_tipos_lancamento``/``criar_tipos_documento_lancamento``)
  cria ``inicio_matricula`` SEM ``requer_forma`` (não há transmissão no
  início de matrícula) e todos os tipos SEM ``requer_observacao`` (a
  observação é do analista e nunca avisa);
- a MIGRAÇÃO 0062 alinha as linhas JÁ EXISTENTES (dado de configuração): só
  ``inicio_matricula`` tem ``requer_forma`` desligado — forma de
  averbação/registro segue válida — e ``requer_observacao`` não é tocado.
"""

from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase

from dominial.models import LancamentoTipo

from .migration_utils import (
    executor_para_migracao_historica,
    restaurar_estado_mais_recente,
)

MIGRACAO = ('dominial', '0062_inicio_matricula_sem_requer_forma')
ANTES_DA_MIGRACAO = (
    'dominial', '0061_grupoacesso_acesso_todas_tis_and_more',
)


class SeedDosTiposLancamentoTest(TestCase):
    """Comandos de seed criam a configuração correta para instalações novas."""

    def _criar_via_comandos(self):
        call_command('criar_tipos_lancamento', verbosity=0)
        call_command('criar_tipos_documento_lancamento', verbosity=0)

    def test_inicio_matricula_nao_requer_forma(self):
        self._criar_via_comandos()

        inicio = LancamentoTipo.objects.get(tipo='inicio_matricula')
        self.assertFalse(inicio.requer_forma)
        # O que se aplica ao início de matrícula continua ligado.
        self.assertTrue(inicio.requer_descricao)

    def test_observacao_nao_e_requerida_em_nenhum_tipo(self):
        self._criar_via_comandos()

        for tipo in LancamentoTipo.objects.all():
            with self.subTest(tipo=tipo.tipo):
                self.assertFalse(tipo.requer_observacao)

    def test_forma_de_averbacao_e_registro_continua_ligada(self):
        self._criar_via_comandos()

        self.assertTrue(
            LancamentoTipo.objects.get(tipo='averbacao').requer_forma,
        )
        self.assertTrue(
            LancamentoTipo.objects.get(tipo='registro').requer_forma,
        )


class Migracao0062InicioSemFormaTest(TransactionTestCase):
    """Linhas já existentes: só o início de matrícula perde ``requer_forma``."""

    def setUp(self):
        super().setUp()
        self.executor = executor_para_migracao_historica(connection)
        self.executor.migrate([ANTES_DA_MIGRACAO])
        self.apps_antes = self.executor.loader.project_state(
            [ANTES_DA_MIGRACAO],
        ).apps
        Tipo = self.apps_antes.get_model('dominial', 'LancamentoTipo')
        Tipo.objects.create(
            tipo='inicio_matricula', requer_forma=True, requer_observacao=True,
        )
        Tipo.objects.create(
            tipo='registro', requer_forma=True, requer_observacao=True,
        )
        Tipo.objects.create(
            tipo='averbacao', requer_forma=True, requer_observacao=True,
        )

    def _migrar(self, alvo):
        """Migra com um executor NOVO e devolve o apps do estado alvo.

        O MigrationLoader em cache enxerga o recorder do momento em que
        foi construído: depois de ``migrate([ANTES])`` des-aplicar a 0062,
        o MESMO executor calcula plano vazio e ``migrate([MIGRACAO])`` vira
        no-op silencioso. Executor novo reconstrói o grafo do recorder
        atual (padrão também usado por ``restaurar_estado_mais_recente``).
        """
        executor = executor_para_migracao_historica(connection)
        executor.migrate([alvo])
        return executor.loader.project_state([alvo]).apps

    def tearDown(self):
        self.apps_antes.get_model('dominial', 'LancamentoTipo').objects.all().delete()
        restaurar_estado_mais_recente(connection)
        super().tearDown()

    def _tipos_depois_da_migracao(self):
        # Leitura via SQL cru: o registry de apps do ProjectState histórico
        # serve valores defasados para RunPython de dado; o banco é a verdade.
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT tipo, requer_forma FROM dominial_lancamentotipo',
            )
            return dict(cursor.fetchall())

    def test_so_o_inicio_perde_requer_forma(self):
        self._migrar(MIGRACAO)

        tipos = self._tipos_depois_da_migracao()
        self.assertFalse(tipos['inicio_matricula'])
        self.assertTrue(tipos['registro'])
        self.assertTrue(tipos['averbacao'])

    def test_requer_observacao_nao_e_tocado(self):
        self._migrar(MIGRACAO)

        # Mesma leitura fresca por SQL cru do helper acima, agora para a
        # coluna que a migração não pode tocar.
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT tipo, requer_observacao FROM dominial_lancamentotipo',
            )
            observacoes = dict(cursor.fetchall())
        for tipo, requer_observacao in observacoes.items():
            with self.subTest(tipo=tipo):
                self.assertTrue(requer_observacao)

    def test_reverso_religa_o_flag_do_inicio(self):
        self._migrar(MIGRACAO)
        self.assertFalse(self._tipos_depois_da_migracao()['inicio_matricula'])

        self._migrar(ANTES_DA_MIGRACAO)
        self.assertTrue(self._tipos_depois_da_migracao()['inicio_matricula'])
