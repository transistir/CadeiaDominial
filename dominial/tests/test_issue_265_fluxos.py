"""Regressão #265 de lançamento, organograma e fim de cadeia.

Todos os nomes, atos e identidades são fixtures sintéticos; nenhum dado real
ou documento com PII participa destes cenários.
"""

from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from dominial.managers import ESCOPO_GLOBAL
from dominial.models import (
    Cartorios,
    Documento,
    DocumentoTipo,
    FimCadeia,
    Imovel,
    Lancamento,
    LancamentoTipo,
    OrigemFimCadeia,
    Pessoas,
    TIs,
)
from dominial.services.hierarquia_arvore_service import HierarquiaArvoreService
from dominial.tests.segregacao_fixtures import atribuir_tis
from ia_ocr.models import ImportacaoIA


class RegressaoLancamentos265Test(TestCase):
    """Criação/edição dos três tipos preserva as validações requer_* e clean."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(username='regressao-265-atos')
        cls.ti = TIs.objects.create(nome='TI Sintética Atos', codigo='TI-265-A')
        cls.cartorio = Cartorios.objects.create(
            nome='CRI Sintético Atos', cns='CNS-265-A', estado='SP'
        )
        cls.pessoa = Pessoas.objects.create(nome='Pessoa Sintética Atos')
        cls.tipo_documento = DocumentoTipo.objects.create(tipo='matricula')
        cls.imovel = Imovel.objects.create(
            nome='Imóvel Sintético Atos', matricula='M265A',
            terra_indigena_id=cls.ti, proprietario=cls.pessoa,
            cartorio=cls.cartorio,
        )
        cls.documento = Documento.objects.create(
            imovel=cls.imovel, tipo=cls.tipo_documento, numero='M265A',
            data=date(2026, 2, 1), cartorio=cls.cartorio,
            livro='1', folha='',
        )
        cls.tipos = {
            'registro': LancamentoTipo.objects.create(
                tipo='registro', requer_transmissao=True,
                requer_titulo=True, requer_cartorio_origem=True,
                requer_livro_origem=True, requer_folha_origem=True,
                requer_data_origem=True, requer_forma=True,
            ),
            'averbacao': LancamentoTipo.objects.create(
                tipo='averbacao', requer_transmissao=True,
                requer_descricao=True, requer_forma=True,
            ),
            'inicio_matricula': LancamentoTipo.objects.create(
                tipo='inicio_matricula', requer_descricao=True,
                requer_forma=True,
            ),
        }
        atribuir_tis(cls.usuario, cls.ti)

    def setUp(self):
        self.client.force_login(self.usuario)

    def _url_novo(self):
        return reverse('novo_lancamento_documento', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk,
        })

    def _url_editar(self, lancamento):
        return reverse('editar_lancamento', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'lancamento_id': lancamento.pk,
        })

    def _dados(self, tipo, numero, *, edicao=None):
        numero_completo = edicao.numero_lancamento if edicao else ''
        return {
            'tipo_lancamento': str(self.tipos[tipo].pk),
            'numero_lancamento_simples': numero,
            'numero_lancamento': numero_completo,
            'sigla_matricula': self.documento.numero,
            'data': '2026-02-10', 'observacoes': 'Ato sintético inicial.',
            'cartorio': str(self.cartorio.pk),
            'cartorio_nome': self.cartorio.nome,
            'livro_documento': self.documento.livro,
            'folha_documento': self.documento.folha,
            'forma_averbacao': 'Retificação sintética',
            'forma_transacao': 'Instrumento sintético',
            'titulo': 'Título sintético',
            'titulo_transacao': 'Título sintético',
            'descricao': 'Descrição sintética do ato.',
            'cartorio_transmissao': str(self.cartorio.pk),
            'cartorio_transmissao_nome': self.cartorio.nome,
            'livro_transacao': '2', 'folha_transacao': '3',
            'data_transacao': '2026-02-09',
            'origem_completa[]': [''],
            'cartorio_origem[]': [''],
            'cartorio_origem_nome[]': [''],
            'livro_origem[]': [''], 'folha_origem[]': [''],
            'transmitente_nome[]': ['Transmitente Sintético'],
            'transmitente[]': [''],
            'adquirente_nome[]': ['Adquirente Sintético'],
            'adquirente[]': [''], 'area': '10,5000',
        }

    def test_cria_e_edita_registro_averbacao_e_inicio_matricula(self):
        for indice, tipo in enumerate(
            ('registro', 'averbacao', 'inicio_matricula'), start=1
        ):
            with self.subTest(tipo=tipo):
                resposta = self.client.post(
                    self._url_novo(), self._dados(tipo, str(indice))
                )
                self.assertEqual(resposta.status_code, 302, resposta.content[:500])
                lancamento = Lancamento.objects.filter(
                    documento=self.documento, tipo=self.tipos[tipo]
                ).get()
                self.assertEqual(lancamento.eh_inicio_matricula,
                                 tipo == 'inicio_matricula')
                lancamento.full_clean()

                dados_edicao = self._dados(tipo, str(indice), edicao=lancamento)
                dados_edicao.update({
                    'data': '2026-02-11',
                    'observacoes': f'Ato sintético {tipo} editado.',
                    'descricao': f'Descrição sintética {tipo} editada.',
                    'titulo_transacao': f'Título sintético {tipo} editado',
                })
                editado = self.client.post(
                    self._url_editar(lancamento), dados_edicao
                )
                self.assertEqual(editado.status_code, 302, editado.content[:500])
                lancamento.refresh_from_db()
                self.assertEqual(lancamento.data, date(2026, 2, 11))
                self.assertIn('editado', lancamento.observacoes)
                lancamento.full_clean()

    def test_clean_rejeita_flags_e_campos_requeridos_ausentes(self):
        tipos_invalidos = (
            LancamentoTipo(tipo='registro', requer_titulo=True),
            LancamentoTipo(tipo='registro', requer_cartorio_origem=True),
            LancamentoTipo(tipo='averbacao', requer_descricao=False),
        )
        for tipo in tipos_invalidos:
            with self.subTest(tipo=tipo.tipo, flags=tipo.__dict__):
                with self.assertRaises(ValidationError):
                    tipo.full_clean()

        for nome in ('registro', 'averbacao', 'inicio_matricula'):
            with self.subTest(tipo=nome):
                lancamento = Lancamento(
                    documento=self.documento, tipo=self.tipos[nome],
                    numero_lancamento='SINTÉTICO', data=date(2026, 2, 10),
                )
                with self.assertRaises(ValidationError):
                    lancamento.full_clean()

        for tipo in self.tipos.values():
            tipo.full_clean()


class RegressaoOrganogramaFimCadeia265Test(TestCase):
    """Importação IA e ato manual entram juntos na árvore e no fim de cadeia."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(username='regressao-265-arvore')
        cls.ti = TIs.objects.create(nome='TI Sintética Árvore', codigo='TI-265-O')
        cls.cartorio = Cartorios.objects.create(
            nome='CRI Sintético Árvore', cns='CNS-265-O', estado='SP'
        )
        cls.imovel = Imovel.objects.create(
            nome='Imóvel Sintético Árvore', matricula='M265O',
            terra_indigena_id=cls.ti,
            proprietario=Pessoas.objects.create(nome='Pessoa Sintética Árvore'),
            cartorio=cls.cartorio,
        )
        cls.documento = Documento.objects.create(
            imovel=cls.imovel,
            tipo=DocumentoTipo.objects.create(tipo='matricula'),
            numero='M265O', data=date(2026, 3, 1),
            cartorio=cls.cartorio, livro='1', folha='',
        )
        cls.tipo = LancamentoTipo.objects.create(tipo='averbacao')
        atribuir_tis(cls.usuario, cls.ti)

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_importado_ia_manual_e_classificacao_aparecem_no_organograma(self):
        manual = Lancamento.objects.create(
            documento=self.documento, tipo=self.tipo,
            numero_lancamento='AV1 M265O', data=date(2026, 3, 2),
            descricao='Ato manual sintético.',
        )
        importado = Lancamento.objects.create(
            documento=self.documento, tipo=self.tipo,
            numero_lancamento='AV2 M265O', data=date(2026, 3, 3),
            descricao='Ato IA sintético.',
        )
        vinculo = ImportacaoIA.objects.create(
            modelo='Lancamento', objeto_id=importado.pk,
            lancamento=importado, documento_digital_id=265,
            criado_por=self.usuario,
        )
        catalogo = FimCadeia.objects.create(
            nome='Origem pública sintética', tipo='destacamento_publico',
            classificacao='origem_lidima', sigla='OPS',
        )
        origem = OrigemFimCadeia(
            lancamento=importado, indice_origem=0, fim_cadeia=True,
            tipo_fim_cadeia=catalogo.tipo,
            classificacao_fim_cadeia=catalogo.classificacao,
        )
        origem.full_clean()
        origem.save()

        arvore = HierarquiaArvoreService.construir_arvore_cadeia_dominial(
            self.imovel, documentos_queryset=ESCOPO_GLOBAL,
        )
        no_documento = next(
            no for no in arvore['documentos'] if no['id'] == self.documento.pk
        )
        no_fim = next(
            no for no in arvore['documentos'] if no.get('is_fim_cadeia')
        )
        self.assertEqual(no_documento['total_lancamentos'], 2)
        self.assertEqual(no_fim['classificacao_fim_cadeia'], 'origem_lidima')
        self.assertEqual(no_fim['documento_origem_id'], self.documento.pk)
        self.assertEqual(catalogo.get_cor_css(), '#28a745')
        self.assertEqual(vinculo.lancamento, importado)
        self.assertEqual(
            set(self.documento.lancamentos.values_list('pk', flat=True)),
            {manual.pk, importado.pk},
        )

        resposta = self.client.get(reverse(
            'obter_arvore_cadeia_dominial',
            kwargs={'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk},
        ))
        self.assertEqual(resposta.status_code, 200)
        documento_json = next(
            item for item in resposta.json()['documentos']
            if item['id'] == self.documento.pk
        )
        self.assertEqual(documento_json['lancamentos_count'], 2)
