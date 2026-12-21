"""Conversão APRESENTACIONAL de texto lido inteiro em maiúsculas (homologação).

A leitura do serviço costuma vir CAIXA ALTA; a sugestão do prefill apresenta
esse texto em caixa mista. Regra: só converte quando o valor INTEIRO está em
maiúsculas — texto misto (``"João DA SILVA"``) fica exatamente como está. É
apresentação do input, nada mais: o A3, o vocabulário pinado (#372) e o que
é persistido não mudam.
"""

import re

# Partículas de ligação que ficam em minúscula na caixa mista do nome.
PARTICULAS = frozenset(('da', 'de', 'do', 'dos', 'das', 'e'))
# Siglas que permanecem como estão (comparação pelo token.upper()).
SIGLAS = frozenset(('LTDA', 'ME', 'EPP', 'EIRELI', 'S/A', 'S.A.'))

# Split com o separador capturado: os pedaços de espaço voltam na junção.
_PECAS = re.compile(r'(\s+)')


def em_maiusculas(texto):
    """True só com ``str`` com ao menos uma letra e TODAS em maiúscula.

    Acento conta: ``"JOÃO"`` é maiúsculas, ``"João"`` não é. Sem letra
    (números, ``"123 / 45"``) ou sem ``str`` → False.
    """
    return (
        isinstance(texto, str)
        and any(caractere.isalpha() for caractere in texto)
        and texto.upper() == texto
    )


def _token_caixa_mista(token):
    """Primeira LETRA do token maiúscula, restante minúsculo (acento fica)."""
    for indice, caractere in enumerate(token):
        if caractere.isalpha():
            return (
                token[:indice] + caractere.upper()
                + token[indice + 1:].lower()
            )
    return token


def _primeira_letra_maiuscula(texto):
    """Só o primeiro caractere-letra do texto vira maiúscula; o resto fica."""
    for indice, caractere in enumerate(texto):
        if caractere.isalpha():
            return texto[:indice] + caractere.upper() + texto[indice + 1:]
    return texto


def _peca_do_nome(peca):
    """Um token do nome (ou o trecho de espaço entre eles) em caixa final."""
    if not peca.strip():
        return peca
    if peca.upper() in SIGLAS:
        return peca
    if peca.lower() in PARTICULAS:
        return peca.lower()
    return _token_caixa_mista(peca)


def nome_de_pessoa(texto):
    """Nome em caixa mista, token a token, preservando os espaços.

    Partículas (``da/de/do/dos/das/e``) em minúscula; siglas (``LTDA, ME,
    EPP, EIRELI, S/A, S.A.``) mantidas como estão; demais tokens com a
    primeira letra maiúscula e o restante minúsculo, acento preservado.
    Texto misto (não ``em_maiusculas``) volta inalterado.
    """
    if not em_maiusculas(texto):
        return texto
    return ''.join(_peca_do_nome(peca) for peca in _PECAS.split(texto))


def frase(texto):
    """Frase em caixa mista: minúsculas com a primeira letra maiúscula.

    Siglas da lista de ``nome_de_pessoa`` permanecem em maiúsculas no meio
    da frase (``"ESCRITURA PÚBLICA LTDA"`` → ``"Escritura pública LTDA"``).
    Texto misto (não ``em_maiusculas``) volta inalterado.
    """
    if not em_maiusculas(texto):
        return texto
    baixado = ''.join(
        peca if not peca.strip() or peca.upper() in SIGLAS else peca.lower()
        for peca in _PECAS.split(texto)
    )
    return _primeira_letra_maiuscula(baixado)
