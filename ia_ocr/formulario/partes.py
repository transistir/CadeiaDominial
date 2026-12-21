"""Partes do ato: transmitentes e adquirentes no formato do ``_pessoa_form.html``."""

from django.db.models import Q

from dominial.models import Pessoas

from .maiusculas import nome_de_pessoa
from .prefill import input_do_campo
from .texto import _evidencia


def _chave_do_nome(nome):
    """Chave de casamento por nome: ``strip`` + ``casefold``; não str (ou
    vazio) → None."""
    if not isinstance(nome, str) or not nome.strip():
        return None
    return nome.strip().casefold()


def _nomes_unicos_de_cadastro(ato):
    """``{chave do nome: nome no cadastro}`` quando o cadastro só tem ele.

    Para parte SEM pessoa escolhida: se o cadastro ``Pessoas`` tem o nome
    lido (``iexact`` do miolo — a leitura pode vir com espaços nas bordas)
    e ele é ÚNICO — um só nome distinto, mesmo repetido em
    várias pessoas — a sugestão é o nome COMO ESTÁ no cadastro. Homônimos de
    grafias diferentes não decidem por ninguém: sem chave na resposta, o
    texto lido vence. Uma consulta por ato (não por parte): a contagem de
    consultas do prefill não cresce com o número de partes.
    """
    nomes = {
        parte.nome for parte in ato.partes
        if parte.pessoa_id is None and _chave_do_nome(parte.nome) is not None
    }
    if not nomes:
        return {}
    filtro = Q()
    for nome in nomes:
        # A leitura pode vir com espaços nas bordas; o ``iexact`` compara o
        # valor inteiro, então o filtro usa o miolo (mesmo ``strip`` da
        # chave em ``_chave_do_nome``).
        filtro |= Q(nome__iexact=nome.strip())
    encontrados = (
        Pessoas.objects.filter(filtro)
        .values_list('nome', flat=True).distinct()
    )
    por_chave = {}
    for nome in encontrados:
        por_chave.setdefault(_chave_do_nome(nome), set()).add(nome)
    return {
        chave: next(iter(nomes_da_chave))
        for chave, nomes_da_chave in por_chave.items()
        if len(nomes_da_chave) == 1
    }


def _partes(ato, linhas, nomes_pessoas, evidencias):
    """``(transmitentes, adquirentes)`` no formato do ``_pessoa_form.html``.

    Cadastro escolhido: nome e id do CADASTRO — o serviço do formulário só
    reaproveita a pessoa vinculada quando o texto digitado é igual ao nome
    dela. Sem escolha (ou "criar novo"): quando o cadastro só tem aquele
    nome, o nome como está no cadastro, sem ``id``
    (``_nomes_unicos_de_cadastro``); senão o nome lido em caixa mista quando
    chegou inteiro em maiúsculas (só apresentação; ver ``maiusculas``), id
    vazio. CPF/RG não entram (regra I-11f); ver ``_lidos_sem_campo``.
    """
    nomes_unicos = _nomes_unicos_de_cadastro(ato)
    listas = {'transmitente': [], 'adquirente': []}
    for parte in ato.partes:
        lista = listas.get(parte.papel)
        if lista is None:
            continue
        nome_escolhido = (
            nomes_pessoas.get(parte.pessoa_id)
            if parte.pessoa_id is not None else None
        )
        nome_do_cadastro = (
            nomes_unicos.get(_chave_do_nome(parte.nome))
            if parte.pessoa_id is None else None
        )
        nome = (
            nome_escolhido or nome_do_cadastro
            or nome_de_pessoa(parte.nome) or ''
        ).strip()
        if not nome:
            continue
        lista.append({
            'id': str(parte.pessoa_id) if nome_escolhido else '',
            'nome': nome,
        })
        chave_do_nome = f'{parte.chave}/nome'
        evidencia = _evidencia(linhas, chave_do_nome)
        if evidencia is not None:
            nome_do_input = input_do_campo(chave_do_nome, papel=parte.papel)
            evidencias[f'{nome_do_input}[{len(lista) - 1}]'] = evidencia
    return listas['transmitente'], listas['adquirente']
