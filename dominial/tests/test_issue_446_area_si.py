from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.template.loader import get_template
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoTipo,
    Imovel,
    Lancamento,
    LancamentoTipo,
    Pessoas,
    TIs,
)
from dominial.tests.segregacao_fixtures import atribuir_tis


class AreaSiUnidadeTest(SimpleTestCase):
    """Garante que a unidade só apareça quando houver área informada."""

    DIRETORIO_STATIC = Path(settings.STATICFILES_DIRS[0]) / "dominial"

    def test_templates_de_detalhe_usam_unidade_condicional(self):
        templates = {
            "dominial/components/_lancamento_resumo_card.html": 1,
            "dominial/documento_lancamentos.html": 1,
            "dominial/lancamento_detail.html": 5,
            "dominial/lancamentos.html": 1,
        }

        for nome, ocorrencias_esperadas in templates.items():
            with self.subTest(template=nome):
                template = get_template(nome)
                codigo = template.template.source
                self.assertEqual(
                    codigo.count("{% if lancamento.area != None %}"),
                    ocorrencias_esperadas,
                )

    def test_js_preserva_tabela_sem_sufixo_e_condiciona_unidade_no_detalhe(self):
        codigo = (
            self.DIRETORIO_STATIC / "js" / "cadeia_dominial_tabela.js"
        ).read_text(encoding="utf-8")

        self.assertIn("<td>${lancamento.area_formatada || 'S/I'}</td>", codigo)
        self.assertNotIn("<td>${lancamento.area_formatada || 'S/I'} ha</td>", codigo)
        self.assertIn("lancamento.area_formatada === 'S/I'", codigo)
        self.assertIn('<span class="detalhe-valor">${areaComUnidade}</span>', codigo)


class AreaInputFilterTest(SimpleTestCase):
    def test_formata_apenas_valor_canonico_e_preserva_strings(self):
        from dominial.templatetags.dominial_extras import area_input

        self.assertEqual(area_input(Decimal("1")), "1,0000")
        self.assertEqual(area_input(12), "12,0000")
        self.assertEqual(area_input("1.000"), "1.000")
        self.assertEqual(area_input("1.234,5678"), "1.234,5678")
        self.assertEqual(area_input("abc"), "abc")
        self.assertEqual(area_input(None), "")


class AreaInputReRenderTest(TestCase):
    """A área digitada sobrevive intacta a um POST que volta com erro."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="issue446", password="segredo446"
        )
        self.client = Client()
        self.client.login(username="issue446", password="segredo446")

        self.tis = TIs.objects.create(nome="TI 446", etnia="Teste", estado="BA")
        atribuir_tis(self.user, self.tis)
        self.cartorio = Cartorios.objects.create(
            nome="Cartório 446", cns="CNS446446", cidade="Itamaraju", estado="BA"
        )
        self.pessoa = Pessoas.objects.create(nome="Proprietário 446")
        tipo_matricula = DocumentoTipo.objects.create(tipo="matricula")
        tipo_registro = LancamentoTipo.objects.create(tipo="registro")
        self.imovel = Imovel.objects.create(
            nome="Imóvel 446",
            matricula="446",
            terra_indigena_id=self.tis,
            proprietario=self.pessoa,
            tipo_documento_principal="matricula",
            cartorio=self.cartorio,
        )
        self.documento = Documento.objects.create(
            numero="446",
            tipo=tipo_matricula,
            imovel=self.imovel,
            cartorio=self.cartorio,
            data="2020-01-01",
            livro="1",
            folha="1",
        )
        # O segundo caso cria uma duplicata para forçar o mesmo re-render com
        # uma área que o parser aceitaria.
        self.tipo_registro = tipo_registro
        self.url = reverse("novo_lancamento", args=[self.tis.id, self.imovel.id])

    def _payload(self, **extra):
        payload = {
            "tipo_lancamento": str(self.tipo_registro.id),
            "numero_lancamento": "1",
            "numero_lancamento_simples": "1",
            "data": "2020-02-02",
            "forma_transacao": "Compra e Venda",
            "titulo_transacao": "Escritura Pública",
        }
        payload.update(extra)
        return payload

    def test_area_ambigua_preserva_texto_no_campo_visivel(self):
        resposta = self.client.post(self.url, self._payload(area="1.000"))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'value="1.000"')
        self.assertNotContains(resposta, "1,0000")

    def test_area_milhar_com_virgula_preserva_texto_em_outro_erro(self):
        Lancamento.objects.create(
            documento=self.documento,
            tipo=self.tipo_registro,
            numero_lancamento="1",
            data="2020-01-01",
        )
        resposta = self.client.post(
            self.url,
            self._payload(area="1.234,5678"),
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'value="1.234,5678"')
