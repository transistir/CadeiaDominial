"""Testes do #419 (PR B) — rodada 6: guarda de identidade no admin.

Rode com::

    python manage.py test dominial.tests.test_issue_419_prb_admin_identidade \\
        --settings=cadeia_dominial.settings_test

Cobre os P2 da revisão do Codex sobre ``fbbe88d1``:

- **Correção 2**: prefixo contraditório (``T200`` como matrícula) não pode ser
  engolido por ``Documento._validar_identidade_duplicada`` — o erro real do
  ``DocumentoIdentidade`` aparece no formulário e nada é gravado.
- **Correção 3**: EDIÇÃO não pode trocar a identidade para uma que já existe
  (``M700`` → ``M200``), mas continua salvando edições que não compõem a
  identidade — inclusive em duplicatas legadas (o PR existe justamente
  porque duplicatas legadas existem).
- **Correção 4**: ``DocumentoAdmin.save_model`` revalida a identidade DENTRO
  da trava advisory: a corrida em que duas requisições validam o formulário
  antes de qualquer gravação termina com 1 documento e erro amigável (sem
  threads — a validação "já feita" da segunda requisição é simulada
  neutralizando ``Documento.clean``).
- **Correção r7 (achado do Codex em ``ecf193b8``)**: a recusa da guarda não
  pode virar sucesso — ``log_addition``/``log_change`` não gravam ``LogEntry``
  e ``response_add``/``response_change`` devolvem o usuário ao formulário
  (add → URL de add; change → URL de change do objeto), sem mensagem
  "added/changed successfully".

Observação sobre o banco de teste: nas migrations a constraint de identidade
é GLOBAL (tripla), então a duplicata legada dos testes só existe depois de
derrubá-la com ``schema_editor`` (em produção a constraint é por-imóvel e
aceita a cópia — é exatamente o estado que estes testes simulam).
"""

from unittest import mock

from django.apps import apps
from django.contrib import messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.db import connection
from django.db.migrations.state import ProjectState
from django.db.models import UniqueConstraint
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from dominial.models import Cartorios, Documento, DocumentoTipo, Imovel, Pessoas, TIs
from dominial.tests.issue_419_fixtures import Issue419Fixture

CONSTRAINT_GLOBAL = UniqueConstraint(
    fields=('tipo', 'numero_normalizado', 'cartorio'),
    name='unique_documento_identidade_canonica',
)

ERRO_DUPLICATA = 'identidade registral'


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class AdminIdentidadeBase(Issue419Fixture, TestCase):
    """Base comum: superuser logado + cadeia A com M200 ancestral."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = User.objects.create_superuser(
            username='admin-419-guarda', password='senha-419',
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.admin)
        self.imovel_a, _, self.doc_m200 = self.criar_cadeia_a_com_ancestral_m200()
        self.imovel_b = self.criar_imovel(self.tis1, '300', nome='Imóvel B')

    def _dados(self, imovel, numero='M200', cartorio=None, **extras):
        dados = {
            'imovel': imovel.pk,
            'tipo': self.doc_m200.tipo_id,
            'numero': numero,
            'data': timezone.localdate().isoformat(),
            'cartorio': (cartorio or self.cartorio).pk,
            'livro': '12',
            'folha': '345',
            'origem': '',
            'observacoes': '',
        }
        dados.update(extras)
        return dados

    def _mensagens(self, response):
        return ' | '.join(str(m) for m in get_messages(response.wsgi_request))

    def _mensagens_de_sucesso(self, response):
        """Mensagens por NÍVEL (SUCCESS) — a de cartório é em português."""
        return [
            str(m) for m in get_messages(response.wsgi_request)
            if m.level == messages.SUCCESS
        ]


class PrefixoContraditorioTest(AdminIdentidadeBase):
    """Correção 2: ``T200`` com tipo matrícula é erro de dado, não de duplicata."""

    def setUp(self):
        super().setUp()
        # Cartório próprio: sem ele o POST colidiria com a constraint global
        # de teste (normalizado '200' já existe aqui), mascarando o erro de
        # prefixo que este teste isola.
        self.cartorio_b = Cartorios.objects.create(
            nome='Cartório B guarda', cns='CNS-B-GUARDA',
            cidade='Cidade B guarda', estado='MS',
        )

    def test_post_prefixo_contraditorio_retorna_erro_e_nao_cria(self):
        antes = Documento.objects.count()

        response = self.client.post(
            reverse('admin:dominial_documento_add'),
            self._dados(self.imovel_b, numero='T200', cartorio=self.cartorio_b),
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Documento.objects.count(), antes)
        self.assertIn(
            'incompatível',
            ' '.join(response.context['adminform'].form.non_field_errors()),
        )


class EdicaoParaIdentidadeDuplicadaTest(AdminIdentidadeBase):
    """Correção 3: edição não pode trocar a identidade para uma já existente."""

    def test_edicao_nao_pode_trocar_para_identidade_existente(self):
        doc_m700 = self.criar_documento_principal(self.imovel_b, '700')
        antes = Documento.objects.count()

        response = self.client.post(
            reverse('admin:dominial_documento_change', args=[doc_m700.pk]),
            self._dados(self.imovel_b, numero='M200'),
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Documento.objects.count(), antes)
        doc_m700.refresh_from_db()
        self.assertEqual(doc_m700.numero, 'M700')
        self.assertEqual(doc_m700.numero_normalizado, '700')


class RevalidacaoNaGravacaoTest(AdminIdentidadeBase):
    """Correção 4: revalidação DENTRO da trava, no caminho de gravação.

    Duas gravações com a MESMA identidade: na corrida simulada, a segunda
    requisição passou pela validação do formulário antes da primeira gravar
    (``Documento.clean`` neutralizado), e chega ao ``save_model`` com a linha
    da primeira já no banco — a trava + revalidação não deixa criar a cópia.
    """

    def test_segunda_gravacao_da_mesma_identidade_nao_cria(self):
        response = self.client.post(
            reverse('admin:dominial_documento_add'),
            self._dados(self.imovel_b, numero='M800'),
        )
        self.assertEqual(response.status_code, 302, response.content)
        antes = Documento.objects.count()

        with mock.patch.object(Documento, 'clean'):
            response = self.client.post(
                reverse('admin:dominial_documento_add'),
                self._dados(self.imovel_a, numero='M800'),
            )

        self.assertEqual(Documento.objects.count(), antes)
        self.assertIn(ERRO_DUPLICATA, self._mensagens(response))


class RecusaSemSucessoNemLogEntryTest(AdminIdentidadeBase):
    """Correção r7: recusa da guarda não vira sucesso nem LogEntry.

    ``messages.error`` + ``return`` dentro de ``save_model`` não encerram o
    fluxo do admin: o Django seguia para ``log_addition``/``log_change`` e
    ``response_add``/``response_change``, gravando ``LogEntry`` com
    ``object_id=None``, mostrando "was added successfully" e redirecionando
    para a changelist (evidência ``repro-logentry.out``). A recusa tem de
    devolver o usuário ao formulário, com o erro e sem log de auditoria.
    """

    def test_add_recusado_nao_gera_log_nem_mensagem_de_sucesso(self):
        # Primeira gravação da identidade já existe (simula a corrida vencida
        # antes): criada por ORM para que o POST recusado seja a ÚNICA
        # request deste client — o storage de messages é persistente entre
        # requests e o sucesso de um POST anterior vazaria na leitura.
        self.criar_documento_principal(self.imovel_a, '800')
        antes_documentos = Documento.objects.count()
        antes_logs = LogEntry.objects.count()

        with mock.patch.object(Documento, 'clean'):
            response = self.client.post(
                reverse('admin:dominial_documento_add'),
                self._dados(self.imovel_b, numero='M800'),
            )

        self.assertEqual(response.status_code, 302, response.content)
        self.assertEqual(
            response['Location'], reverse('admin:dominial_documento_add'),
            'recusa no add tem de voltar ao formulário de add',
        )
        self.assertEqual(Documento.objects.count(), antes_documentos)
        self.assertEqual(LogEntry.objects.count(), antes_logs)
        mensagens = self._mensagens(response)
        self.assertIn(ERRO_DUPLICATA, mensagens)
        self.assertNotIn('added successfully', mensagens)
        self.assertEqual(
            self._mensagens_de_sucesso(response), [],
            'add recusado não pode emitir mensagem de sucesso',
        )

    def test_edicao_sem_lancamentos_trocando_cartorio_recusada_sem_sucesso(self):
        """r8: recusa por troca de cartório para identidade existente.
        Documento SEM lançamentos, ``clean`` neutralizado (corrida): o
        sucesso de "Cartório … alterado" não pode acompanhar o erro
        (checado por NÍVEL, não por texto).
        """
        cartorio_b = Cartorios.objects.create(
            nome='Cartório B troca', cns='CNS-B-TROCA',
            cidade='Cidade B troca', estado='MS',
        )
        doc_m700 = Documento.objects.create(
            imovel=self.imovel_b, tipo=self.doc_m200.tipo,
            numero='M700', data=timezone.localdate(),
            cartorio=cartorio_b, livro='0', folha='0',
        )
        url_change = reverse('admin:dominial_documento_change', args=[doc_m700.pk])
        antes_documentos = Documento.objects.count()
        antes_logs = LogEntry.objects.count()

        with mock.patch.object(Documento, 'clean'):
            response = self.client.post(
                url_change, self._dados(self.imovel_b, numero='M200'),
            )

        self.assertEqual(response.status_code, 302, response.content)
        self.assertEqual(
            response['Location'], url_change,
            'recusa no change tem de voltar ao formulário do próprio objeto',
        )
        self.assertEqual(Documento.objects.count(), antes_documentos)
        self.assertEqual(LogEntry.objects.count(), antes_logs)
        self.assertIn(ERRO_DUPLICATA, self._mensagens(response))
        self.assertEqual(
            self._mensagens_de_sucesso(response), [],
            'recusa da guarda não pode emitir mensagem de sucesso',
        )
        doc_m700.refresh_from_db()
        self.assertEqual(doc_m700.numero, 'M700')
        self.assertEqual(doc_m700.cartorio_id, cartorio_b.pk)

    def test_edicao_recusada_nao_gera_log_nem_mensagem_de_sucesso(self):
        doc_m700 = self.criar_documento_principal(self.imovel_b, '700')
        antes_documentos = Documento.objects.count()
        antes_logs = LogEntry.objects.count()

        with mock.patch.object(Documento, 'clean'):
            response = self.client.post(
                reverse('admin:dominial_documento_change', args=[doc_m700.pk]),
                self._dados(self.imovel_b, numero='M200'),
            )

        self.assertEqual(response.status_code, 302, response.content)
        self.assertEqual(
            response['Location'],
            reverse('admin:dominial_documento_change', args=[doc_m700.pk]),
            'recusa no change tem de voltar ao formulário do próprio objeto',
        )
        self.assertEqual(Documento.objects.count(), antes_documentos)
        self.assertEqual(LogEntry.objects.count(), antes_logs)
        mensagens = self._mensagens(response)
        self.assertIn(ERRO_DUPLICATA, mensagens)
        self.assertNotIn('successfully', mensagens)
        doc_m700.refresh_from_db()
        self.assertEqual(doc_m700.numero, 'M700')
        self.assertEqual(doc_m700.numero_normalizado, '700')


@override_settings(MEDIA_ROOT='/tmp/issue-419-prb-media/')
class EdicaoDuplicataLegadaTest(TransactionTestCase):
    """Correção 3 (não-regressão): edição inocente em duplicata legada persiste.

    ``TransactionTestCase`` porque o cenário exige derrubar a constraint
    global de identidade (DDL) — nas migrations ela é tripla; em produção a
    constraint é por-imóvel e aceita a duplicata, que é o estado simulado
    aqui. Os dados são criados no ``setUp`` (``setUpTestData`` não é
    suportado com ``TransactionTestCase``).
    """

    def setUp(self):
        tis = TIs.objects.create(nome='TI 419 legada', codigo='TI-419-L', etnia='Teste')
        pessoa = Pessoas.objects.create(nome='Pessoa legada')
        self.cartorio = Cartorios.objects.create(
            nome='Cartório legada', cns='CNS-L',
            cidade='Cidade legada', estado='MS',
        )
        self.admin = User.objects.create_superuser(
            username='admin-419-legada', password='senha-419',
        )
        self.imovel_a = self._criar_imovel(tis, pessoa, '100', nome='Imóvel A')
        self.imovel_b = self._criar_imovel(tis, pessoa, '300', nome='Imóvel B')

        self._derrubar_constraint()
        tipo_matricula = DocumentoTipo.objects.get_or_create(tipo='matricula')[0]
        self.doc_m200_a = Documento.objects.create(
            imovel=self.imovel_a, tipo=tipo_matricula, numero='M200',
            data=timezone.localdate(), data_presumida=True,
            cartorio=self.cartorio, livro='12', folha='345',
        )
        self.doc_m200_b = Documento.objects.create(
            imovel=self.imovel_b, tipo=tipo_matricula, numero='M200',
            data=timezone.localdate(), data_presumida=True,
            cartorio=self.cartorio, livro='1', folha='1',
        )

        self.client = Client()
        self.client.force_login(self.admin)

    def tearDown(self):
        # Antes do flush: limpa as duplicatas (o ADD CONSTRAINT de volta
        # exigiria tabela sem violação) e devolve a constraint ao estado das
        # migrations para o próximo teste.
        Documento.objects.all().delete()
        self._restaurar_constraint()
        super().tearDown()

    @staticmethod
    def _derrubar_constraint():
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute(
                    'ALTER TABLE dominial_documento '
                    'DROP CONSTRAINT unique_documento_identidade_canonica'
                )
            return
        # SQLite: ``remove_constraint`` recria a tabela a partir do modelo em
        # memória, que AINDA declara a constraint — no-op. Recria a partir de
        # um estado de migration SEM ela (estado de produção: por-imóvel).
        estado = ProjectState.from_apps(apps)
        modelo_estado = estado.models[('dominial', 'documento')]
        modelo_estado.options['constraints'] = [
            c for c in modelo_estado.options['constraints']
            if getattr(c, 'name', None) != 'unique_documento_identidade_canonica'
        ]
        with connection.schema_editor(atomic=False) as editor:
            editor._remake_table(estado.apps.get_model('dominial', 'documento'))

    @staticmethod
    def _restaurar_constraint():
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute(
                    'ALTER TABLE dominial_documento '
                    'ADD CONSTRAINT unique_documento_identidade_canonica '
                    'UNIQUE (tipo_id, numero_normalizado, cartorio_id)'
                )
            return
        with connection.schema_editor(atomic=False) as editor:
            editor.add_constraint(Documento, CONSTRAINT_GLOBAL)

    def _criar_imovel(self, tis, pessoa, numero, nome):
        return Imovel.objects.create(
            terra_indigena_id=tis, nome=nome, proprietario=pessoa,
            matricula=numero, tipo_documento_principal='matricula',
            cartorio=self.cartorio,
        )

    def test_editar_livro_de_duplicata_legada_persiste(self):
        dados = {
            'imovel': self.imovel_b.pk,
            'tipo': self.doc_m200_a.tipo_id,
            'numero': 'M200',
            'data': timezone.localdate().isoformat(),
            'cartorio': self.cartorio.pk,
            'livro': '77',
            'folha': '345',
            'origem': '',
            'observacoes': '',
        }

        response = self.client.post(
            reverse('admin:dominial_documento_change', args=[self.doc_m200_b.pk]),
            dados,
        )

        self.assertEqual(response.status_code, 302, response.content)
        self.doc_m200_b.refresh_from_db()
        self.assertEqual(self.doc_m200_b.livro, '77')
        self.assertEqual(
            Documento.objects.filter(
                numero_normalizado='200', cartorio_id=self.cartorio.pk,
            ).count(),
            2,
        )
