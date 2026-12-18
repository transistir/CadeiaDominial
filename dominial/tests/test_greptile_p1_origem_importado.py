"""Regressão do P1 do Greptile na rodada final do PR B (#419, PR #431).

O achado: ``documento_detalhado`` montava o histórico de adoção
(``DocumentoImportado``) com matrícula e nome de TODOS os imóveis de origem,
sem checar o acesso do usuário a eles. Um usuário atribuído ao imóvel de
destino consegue abrir o documento por uma segunda propriedade acessível e
via nome/matrícula do imóvel de origem que não pode abrir.

A correção mantém o histórico, filtrando as origens exibidas por
``Imovel.objects.for_user`` — o mesmo filtro que a própria view já usa no
imóvel da URL. O controle prova que o histórico não quebrou para quem pode
ver o imóvel de origem.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from dominial.models import DocumentoImportado
from dominial.tests.issue_419_fixtures import Issue419Fixture, atribuir_tis


class DocumentoDetalhadoOrigemSegregadaTest(Issue419Fixture, TestCase):
    """Histórico de adoção não pode vazar imóvel de origem sem acesso."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Origem proibida: imóvel de outra TI, sem atribuição para o usuário.
        cls.imovel_origem = cls.criar_imovel(
            cls.tis2, 'ORIGEM-700', nome='Imóvel Origem Sigiloso',
        )
        # Imóveis permitidos ao usuário (mesma TI): o documento adotado mora
        # em um e é aberto pelo outro — a "segunda propriedade acessível" do
        # achado é o que força o caminho de documento importado da view.
        cls.imovel_casa = cls.criar_imovel(cls.tis1, '800', nome='Imóvel Casa')
        cls.imovel_segundo = cls.criar_imovel(
            cls.tis1, '900', nome='Imóvel Segundo',
        )
        cls.documento = cls.criar_documento_principal(cls.imovel_casa, '800')
        cls.criar_lancamento(cls.documento)
        # Rastros de adoção do documento: uma origem proibida e uma permitida.
        DocumentoImportado.objects.create(
            documento=cls.documento,
            imovel_origem=cls.imovel_origem,
            importado_por=cls.user,
        )
        DocumentoImportado.objects.create(
            documento=cls.documento,
            imovel_origem=cls.imovel_segundo,
            importado_por=cls.user,
        )
        # Usuário restrito: só a TI dos imóveis permitidos.
        atribuir_tis(cls.user, cls.tis1)
        # Controle: usuário com acesso às duas TIs vê o histórico completo.
        cls.user_livre = User.objects.create_user(
            username='greptile-431', password='senha-431',
        )
        atribuir_tis(cls.user_livre, cls.tis1, cls.tis2)

    def _url(self):
        return reverse('documento_detalhado', kwargs={
            'tis_id': self.tis1.id,
            'imovel_id': self.imovel_segundo.id,
            'documento_id': self.documento.id,
        })

    def test_sem_acesso_a_origem_nao_ve_matricula_nem_nome_dela(self):
        self.client.force_login(self.user)
        response = self.client.get(self._url())

        # O documento em si é acessível: mora em imóvel permitido e a view
        # o resolve pelo usuário (200, não 404).
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'M800')

        # O vazamento do P1: matrícula e nome do imóvel de origem proibido.
        self.assertNotContains(response, 'ORIGEM-700')
        self.assertNotContains(response, 'Imóvel Origem Sigiloso')

        # O histórico de adoção continua para as origens permitidas —
        # filtrar não pode virar esconder tudo.
        self.assertContains(response, 'Imóvel Segundo')
        self.assertEqual(
            [cadeia['imovel_id'] for cadeia in response.context['cadeias_dominiais']],
            [self.imovel_segundo.id],
        )
        self.assertEqual(response.context['total_cadeias'], 1)

    def test_com_acesso_a_origem_ve_o_historico_completo(self):
        self.client.force_login(self.user_livre)
        response = self.client.get(self._url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Imóvel Origem Sigiloso')
        self.assertContains(response, 'ORIGEM-700')
        self.assertContains(response, 'Imóvel Segundo')
        self.assertEqual(
            sorted(
                cadeia['imovel_id']
                for cadeia in response.context['cadeias_dominiais']
            ),
            sorted([self.imovel_origem.id, self.imovel_segundo.id]),
        )
        self.assertEqual(response.context['total_cadeias'], 2)
