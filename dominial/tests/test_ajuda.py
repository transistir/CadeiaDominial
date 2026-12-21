from types import SimpleNamespace

from django.contrib.auth.models import User
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from dominial.views.ajuda_views import ajuda


class AjudaPageTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(
            username='analista-ajuda',
            password='senha-sintetica-ajuda',
            first_name='Analista',
        )

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_usuario_anonimo_e_redirecionado_para_login(self):
        self.client.logout()

        resposta = self.client.get('/ajuda/')

        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(resposta.url, '/accounts/login/?next=/ajuda/')

    def test_usuario_logado_recebe_a_pagina_com_conteudo_obrigatorio(self):
        resposta = self.client.get('/ajuda/')

        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, 'dominial/ajuda.html')
        self.assertContains(resposta, 'Como usar, passo a passo')
        self.assertContains(resposta, 'Erros e avisos: o que fazer')
        self.assertContains(resposta, 'Limitações em linguagem simples')
        for texto in (
            'Anexar Arquivo Digital',
            'Confirmar página',
            'Extrair campos',
            'Não lançar',
            'Importado com IA',
            'S/I',
            'novo upload',
            '3–4 analistas',
            'Data “sem informação”',
        ):
            with self.subTest(texto=texto):
                self.assertContains(resposta, texto)

        self.assertContains(resposta, 'Sair sem salvar (Cancelar)')
        self.assertNotContains(resposta, 'Cancelar descarta os atos não salvos')

    def test_pagina_inicial_autenticada_tem_link_para_ajuda(self):
        resposta = self.client.get(reverse('home'))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'href="/ajuda/"')
        self.assertContains(resposta, '>Ajuda</a>')

    def test_view_direta_nao_faz_consultas_ao_banco(self):
        request = RequestFactory().get('/ajuda/')
        request.user = SimpleNamespace(
            is_authenticated=True,
            is_staff=False,
            username='analista-sintetico',
            get_full_name=lambda: 'Analista Sintético',
        )
        request.resolver_match = SimpleNamespace(url_name='ajuda')

        with CaptureQueriesContext(connection) as consultas:
            resposta = ajuda(request)

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(len(consultas), 0)

    def test_orientacao_de_marcas_de_atos_esta_visivel(self):
        resposta = self.client.get('/ajuda/')

        self.assertContains(
            resposta,
            "Para o sistema separar os atos, comece cada ato em uma linha nova com a sua "
            "marca (ex.: R-1, AV-1, AV-2). Averbações numeradas só com '1)', '2)' na mesma "
            "linha podem ser lidas como um ato só.",
        )

    def test_html_nao_expoe_referencias_de_implementacao(self):
        conteudo = self.client.get('/ajuda/').content.decode()

        for termo in ('issue', 'PR #', 'views.py'):
            with self.subTest(termo=termo):
                self.assertNotIn(termo, conteudo)
