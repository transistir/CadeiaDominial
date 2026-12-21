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
# Siglas que permanecem como estão. A comparação é pelo MIOLO do token, sem
# a pontuação externa: "LTDA." reconhece "LTDA", "(S/A)" reconhece "S/A",
# "ME," reconhece "ME" — e o token original volta inteiro, pontuação e tudo.
SIGLAS = frozenset(('LTDA', 'ME', 'MEI', 'EPP', 'EIRELI', 'CIA', 'S/A', 'S.A'))
# Letra depois destas volta a ser maiúscula dentro do token (hífen e
# apóstrofo: "MARIA-JOSÉ", "D'ÁVILA").
_REINICIA_MAIUSCULA = frozenset(('-', "'", '’'))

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


def _miolo(token):
    """Token sem a pontuação externa: o que se reconhece (sigla/partícula)."""
    inicio, fim = 0, len(token)
    while inicio < fim and not token[inicio].isalnum():
        inicio += 1
    while fim > inicio and not token[fim - 1].isalnum():
        fim -= 1
    return token[inicio:fim]


def _eh_sigla(peca):
    """True quando o miolo da peça é sigla — a pontuação externa não conta."""
    return _miolo(peca).upper() in SIGLAS


def _token_caixa_mista(token):
    """Primeira LETRA do token maiúscula, restante minúsculo (acento fica).

    Letra depois de ``-`` ou apóstrofo também é maiúscula:
    ``"MARIA-JOSÉ"`` → ``"Maria-José"``, ``"D'ÁVILA"`` → ``"D'Ávila"``.
    """
    maiuscula_seguinte = True
    convertidos = []
    for caractere in token:
        if caractere.isalpha():
            convertidos.append(
                caractere.upper() if maiuscula_seguinte else caractere.lower()
            )
            maiuscula_seguinte = False
        else:
            convertidos.append(caractere)
            if caractere in _REINICIA_MAIUSCULA:
                maiuscula_seguinte = True
    return ''.join(convertidos)


def _primeira_letra_maiuscula(texto):
    """Só o primeiro caractere-letra do texto vira maiúscula; o resto fica."""
    for indice, caractere in enumerate(texto):
        if caractere.isalpha():
            return texto[:indice] + caractere.upper() + texto[indice + 1:]
    return texto


def _peca_do_nome(peca, primeira=False):
    """Um token do nome (ou o trecho de espaço entre eles) em caixa final.

    ``primeira``: o primeiro token com letra do nome nunca fica em
    minúsculas (``"DA SILVA"`` → ``"Da Silva"``, e não ``"da Silva"``).
    """
    if not peca.strip():
        return peca
    if _eh_sigla(peca):
        return peca
    if not primeira and _miolo(peca).lower() in PARTICULAS:
        return peca.lower()
    return _token_caixa_mista(peca)


def nome_de_pessoa(texto):
    """Nome em caixa mista, token a token, preservando os espaços.

    Partículas (``da/de/do/dos/das/e``) em minúscula — menos na primeira
    posição do nome (``"DA SILVA"`` → ``"Da Silva"``); siglas (``LTDA, ME,
    MEI, EPP, EIRELI, CIA, S/A, S.A``) mantidas como estão, com a pontuação
    externa que vier colada (``"LTDA."``, ``"(S/A)"``, ``"ME,"``); demais
    tokens com a primeira letra maiúscula — também depois de ``-`` e
    apóstrofo (``"MARIA-JOSÉ"``, ``"D'ÁVILA"``) — e o restante minúsculo,
    acento preservado. Texto misto (não ``em_maiusculas``) volta inalterado.
    """
    if not em_maiusculas(texto):
        return texto
    convertidas = []
    tem_letra = False
    for peca in _PECAS.split(texto):
        primeira = not tem_letra and any(
            caractere.isalpha() for caractere in peca
        )
        convertidas.append(_peca_do_nome(peca, primeira=primeira))
        tem_letra = tem_letra or primeira
    return ''.join(convertidas)


def frase(texto):
    """Frase em caixa mista: minúsculas com a primeira letra maiúscula.

    Siglas da lista de ``nome_de_pessoa`` permanecem em maiúsculas no meio
    da frase (``"ESCRITURA PÚBLICA LTDA"`` → ``"Escritura pública LTDA"``),
    com a pontuação externa que vier colada (``"LTDA."``, ``"(S/A)"``).
    Texto misto (não ``em_maiusculas``) volta inalterado.
    """
    if not em_maiusculas(texto):
        return texto
    baixado = ''.join(
        peca if not peca.strip() or _eh_sigla(peca) else peca.lower()
        for peca in _PECAS.split(texto)
    )
    return _primeira_letra_maiuscula(baixado)
