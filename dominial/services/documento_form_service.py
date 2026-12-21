"""Criação de documento pelo formulário "novo documento" (hotfix 500).

A view ``novo_documento`` estava quebrada desde a issue #223: chamava
``DocumentoService.criar_documento(request, imovel)`` com assinatura antiga e
redirecionava para a rota inexistente ``documentos``. Este service concentra o
parse e as validações do POST respeitando:

- #138: matrícula não tem folha (gravada como '');
- #419/#431: duplicidade de identidade registral (tipo + número normalizado +
  cartório) não estoura 500 na constraint global
  ``unique_documento_identidade_canonica``;
- D1/D3 (#132): mensagens fixas, sem ``str(exc)``, sem IDs/PII;
- #120: o modelo exige ``data`` — em formulário humano não se inventa data
  (``data_presumida`` só é aplicada na criação automática pelo sistema).
"""

import logging
from dataclasses import dataclass
from datetime import date

from django.db import IntegrityError, transaction

from ..managers import documentos_for_user
from ..models import Cartorios, Documento, DocumentoTipo
from ..utils.documento_identidade_utils import DocumentoIdentidade
from .documento_identidade_service import (
    ERRO_IDENTIDADE_EM_OUTRO_ESCOPO,
    DocumentoIdentidadeService,
)

logger = logging.getLogger(__name__)

# Mensagem idêntica à de ``Documento.clean()`` — constante, sem dados.
MSG_IDENTIDADE_DUPLICADA = (
    'Já existe outro documento com esta identidade registral '
    '(tipo, número e cartório). Para associá-lo a este imóvel, '
    'edite o documento existente em vez de criar uma cópia.'
)
MSG_NUMERO_OBRIGATORIO = 'Informe o número do documento.'
MSG_TIPO_OBRIGATORIO = 'Selecione um tipo de documento válido.'
MSG_DATA_OBRIGATORIA = (
    'Informe a data do documento. Se a data real não for conhecida, '
    'avalie com o administrador antes de cadastrar.'
)
MSG_DATA_INVALIDA = 'Data inválida. Use o seletor de data do formulário.'
MSG_CARTORIO_OBRIGATORIO = 'Informe o CRI do documento.'
MSG_CARTORIO_NAO_ENCONTRADO = (
    'CRI não encontrado. Selecione um CRI das sugestões do formulário '
    'ou digite o nome exato de um cartório já cadastrado.'
)
MSG_NUMERO_INVALIDO = 'Número de documento inválido para o tipo selecionado.'
MSG_CAMPO_LONGO = (
    'Número, livro e folha devem ter no máximo 50 caracteres cada.'
)
TAMANHO_MAXIMO_CAMPO = 50


@dataclass
class ResultadoCriacaoDocumentoForm:
    """Resultado do POST de novo-documento.

    ``documento`` preenchido = sucesso. Em falha, ``erro`` traz a mensagem
    amigável e ``rascunho`` (Documento NÃO salvo) repovoa o formulário.
    """

    documento: Documento | None = None
    rascunho: Documento | None = None
    erro: str | None = None

    @property
    def sucesso(self):
        return self.documento is not None


def _resolver_tipo(valor):
    """DocumentoTipo pelo id do POST, ou None se ausente/inválido."""
    if not valor:
        return None
    try:
        return DocumentoTipo.objects.get(pk=int(valor))
    except (ValueError, TypeError, DocumentoTipo.DoesNotExist):
        return None


def _resolver_data(valor):
    """Retorna (data|None, mensagem_de_erro|None). Sem data não há invenção."""
    valor = (valor or '').strip()
    if not valor:
        return None, MSG_DATA_OBRIGATORIA
    try:
        return date.fromisoformat(valor), None
    except (TypeError, ValueError):
        return None, MSG_DATA_INVALIDA


def _resolver_cartorio(valor_id, nome):
    """Retorna (cartorio|None, mensagem_de_erro|None).

    Resolve pelo ``cartorio_id`` (hidden do autocomplete) quando válido; senão
    pelo nome EXATO digitado. Nunca cria cartório novo (#223/#500).
    """
    if valor_id:
        try:
            return Cartorios.objects.get(pk=int(valor_id)), None
        except (ValueError, TypeError, Cartorios.DoesNotExist):
            pass  # id ausente/inválido → tenta o nome exato
    nome = (nome or '').strip()
    if not nome:
        return None, MSG_CARTORIO_OBRIGATORIO
    cartorio = Cartorios.objects.filter(nome=nome).first()
    if cartorio is None:
        return None, MSG_CARTORIO_NAO_ENCONTRADO
    return cartorio, None


class DocumentoFormService:
    """Parse e criação do documento vindo do formulário novo-documento."""

    @staticmethod
    def criar_documento_do_form(request, imovel):
        """Parseia o POST de novo-documento e cria o ``Documento``.

        Em sucesso devolve ``documento``; em erro de validação devolve
        ``erro`` + ``rascunho`` para re-render preservando o digitado.
        Nenhuma exceção sobe ao usuário: duplicidade de identidade e corrida
        da constraint viram mensagem amigável (D3/#132), sem criar registro.
        """
        post = request.POST
        numero = post.get('numero', '').strip()
        livro = post.get('livro', '').strip()
        folha = post.get('folha', '').strip()
        origem = post.get('origem', '').strip()
        observacoes = post.get('observacoes', '').strip()

        rascunho = Documento(
            imovel=imovel, numero=numero, livro=livro, folha=folha,
            origem=origem, observacoes=observacoes,
        )

        def falha(mensagem):
            return ResultadoCriacaoDocumentoForm(rascunho=rascunho, erro=mensagem)

        tipo = _resolver_tipo(post.get('tipo', ''))
        if tipo is not None:
            rascunho.tipo = tipo
            if tipo.tipo == 'matricula':
                folha = ''  # #138: matrícula não tem folha
                rascunho.folha = ''

        data_documento, erro_data = _resolver_data(post.get('data', ''))
        if data_documento is not None:
            rascunho.data = data_documento

        cartorio, erro_cartorio = _resolver_cartorio(
            post.get('cartorio_id', ''), post.get('cartorio', ''),
        )
        if cartorio is not None:
            rascunho.cartorio = cartorio

        if not numero:
            return falha(MSG_NUMERO_OBRIGATORIO)
        if any(
            len(valor) > TAMANHO_MAXIMO_CAMPO
            for valor in (numero, livro, folha)
        ):
            return falha(MSG_CAMPO_LONGO)
        if tipo is None:
            return falha(MSG_TIPO_OBRIGATORIO)
        if erro_data:
            return falha(erro_data)
        if erro_cartorio:
            return falha(erro_cartorio)

        try:
            identidade = DocumentoIdentidade(tipo.tipo, numero, cartorio.pk)
        except (TypeError, ValueError):
            # Prefixo contraditório (ex.: T200 como matrícula) — mensagem fixa.
            return falha(MSG_NUMERO_INVALIDO)

        # Identidade registral (#419/#431): pré-checagem global amigável antes
        # da constraint. Existindo FORA do escopo do usuário, responde a
        # mensagem D1/D3 (#132) que não confirma dados do documento externo.
        resultado = DocumentoIdentidadeService.resolver(identidade)
        if resultado.status != 'nao_encontrado':
            no_escopo = any(
                documentos_for_user(request.user).filter(pk=candidato.pk).exists()
                for candidato in resultado.candidatos
            )
            return falha(
                MSG_IDENTIDADE_DUPLICADA if no_escopo
                else ERRO_IDENTIDADE_EM_OUTRO_ESCOPO
            )

        try:
            with transaction.atomic():
                documento = Documento.objects.create(
                    imovel=imovel, tipo=tipo, numero=numero,
                    data=data_documento, cartorio=cartorio, livro=livro,
                    folha=folha, origem=origem or None,
                    observacoes=observacoes or None,
                )
        except IntegrityError:
            # Corrida com a constraint global de identidade — mesma mensagem
            # de duplicidade, sem vazar a exceção (D3/#132).
            logger.warning(
                'criacao de documento bloqueada por identidade imovel=%s',
                imovel.pk,
            )
            return falha(MSG_IDENTIDADE_DUPLICADA)

        return ResultadoCriacaoDocumentoForm(documento=documento)
