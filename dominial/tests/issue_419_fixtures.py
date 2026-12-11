"""Fixtures compartilhadas dos testes do #419.

Cenário base: o imóvel A (matrícula 100) tem, como ancestral da sua cadeia,
o documento M200. Ao cadastrar o imóvel B (matrícula 200) na mesma TI, o
sistema deve REAPROVEITAR o documento M200 em vez de criar uma segunda
cópia (bug #419).
"""

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.utils import timezone

from dominial.models import (
    Cartorios,
    Documento,
    DocumentoDigital,
    DocumentoTipo,
    Imovel,
    Lancamento,
    LancamentoOrigem,
    LancamentoPessoa,
    LancamentoTipo,
    Pessoas,
    TIs,
)
from dominial.tests.segregacao_fixtures import atribuir_tis  # noqa: F401 (reexport)


class Issue419Fixture:
    """Mixin de fixtures — classes filhas devem herdar de
    (Issue419Fixture, TestCase) para não serem coletadas como casos vazios."""

    @classmethod
    def setUpTestData(cls):
        cls.tis1 = TIs.objects.create(nome='TI 419 A', codigo='TI-419-A', etnia='Teste')
        cls.tis2 = TIs.objects.create(nome='TI 419 B', codigo='TI-419-B', etnia='Teste')
        cls.pessoa = Pessoas.objects.create(nome='Pessoa 419')
        cls.cartorio = Cartorios.objects.create(
            nome='Cartório 419', cns='CNS-419',
            cidade='Cidade 419', estado='MS',
        )
        cls.user = User.objects.create_user(username='usuario419', password='senha-419')
        cls.user_sem_acesso = User.objects.create_user(
            username='fora419', password='senha-419',
        )

    # ------------------------------------------------------------------
    # Fábricas
    # ------------------------------------------------------------------

    @classmethod
    def criar_imovel(cls, tis, numero, nome=None, tipo='matricula'):
        return Imovel.objects.create(
            terra_indigena_id=tis,
            nome=nome or f'Imóvel {numero}',
            proprietario=cls.pessoa,
            matricula=numero,
            tipo_documento_principal=tipo,
            cartorio=cls.cartorio,
        )

    @classmethod
    def _criar_documento(cls, imovel, numero, tipo='matricula', ancestral=False):
        tipo_obj = DocumentoTipo.objects.get_or_create(tipo=tipo)[0]
        prefixo = 'M' if tipo == 'matricula' else 'T'
        rotulo = tipo_obj.get_tipo_display()
        if ancestral:
            return Documento.objects.create(
                imovel=imovel, tipo=tipo_obj,
                numero=f'{prefixo}{numero}', data=timezone.localdate(),
                cartorio=cls.cartorio, livro='12', folha='345',
            )
        return Documento.objects.create(
            imovel=imovel, tipo=tipo_obj,
            numero=f'{prefixo}{numero}', data=timezone.localdate(),
            data_presumida=True, cartorio=cls.cartorio,
            livro='0', folha='0',
            origem=f'{rotulo} atual do imóvel',
            observacoes=(
                f'Documento de {rotulo.lower()} criado automaticamente '
                'para iniciar a cadeia dominial'
            ),
        )

    @classmethod
    def criar_documento_principal(cls, imovel, numero, tipo='matricula'):
        """Documento principal do imóvel, como o service de #230 cria."""
        return cls._criar_documento(imovel, numero, tipo)

    @classmethod
    def criar_documento_ancestral(cls, imovel, numero, tipo='matricula'):
        """Documento ancestral da cadeia (não é a matrícula atual)."""
        return cls._criar_documento(imovel, numero, tipo, ancestral=True)

    @classmethod
    def criar_lancamento(cls, documento, numero_documento_origem=None,
                         tipo_documento_origem='matricula', com_pessoa=True):
        """Cria lançamento sem disparar o signal de origens automáticas
        (padrão da suíte: ``bulk_create`` + ``origem=''``)."""
        tipo_inicio, _ = LancamentoTipo.objects.get_or_create(tipo='inicio_matricula')
        lancamento = Lancamento(
            documento=documento,
            tipo=tipo_inicio,
            data=timezone.localdate(),
            origem='',
            cartorio_origem=cls.cartorio,
            eh_inicio_matricula=True,
        )
        Lancamento.objects.bulk_create([lancamento])
        lancamento = Lancamento.objects.get(pk=lancamento.pk)
        if numero_documento_origem:
            LancamentoOrigem.objects.create(
                lancamento=lancamento,
                indice_origem=0,
                tipo_documento=tipo_documento_origem,
                numero=numero_documento_origem,
                cartorio=cls.cartorio,
            )
        if com_pessoa:
            LancamentoPessoa.objects.create(
                lancamento=lancamento, pessoa=cls.pessoa, tipo='transmitente',
            )
        return lancamento

    @classmethod
    def criar_documento_digital(cls, documento, user):
        return DocumentoDigital.objects.create(
            documento=documento,
            arquivo=ContentFile(b'%PDF-419-test', name='doc-419-teste.pdf'),
            nome_original='doc-419-teste.pdf',
            tipo_mime='application/pdf',
            tamanho_bytes=12,
            upload_por=user,
        )

    # ------------------------------------------------------------------
    # Cenário canônico do #419
    # ------------------------------------------------------------------

    @classmethod
    def criar_cadeia_a_com_ancestral_m200(cls):
        """Imóvel A (matrícula 100, TI1) com documento principal M100 e o
        ancestral M200 da sua cadeia. Devolve (imovel_a, doc_m100, doc_m200)."""
        imovel_a = cls.criar_imovel(cls.tis1, '100', nome='Imóvel A')
        doc_m100 = cls.criar_documento_principal(imovel_a, '100')
        doc_m200 = cls.criar_documento_ancestral(imovel_a, '200')
        # Ancestral M200 tem lançamento próprio (com pessoa e origem
        # estruturada) e a cadeia de A o declara como origem do M100.
        cls.criar_lancamento(
            doc_m200,
            numero_documento_origem='T150',
            tipo_documento_origem='transcricao',
        )
        cls.criar_lancamento(doc_m100, numero_documento_origem='M200')
        return imovel_a, doc_m100, doc_m200
