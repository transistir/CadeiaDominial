"""Trava advisory da identidade registral (#419).

Serializa, no Postgres, operações que resolvem/criam/adotam documentos pela
mesma identidade registral (tipo + número normalizado + cartório), evitando
a corrida em que duas transações resolvem ``nao_encontrado`` ao mesmo tempo
e criam cópias do mesmo documento.

No Postgres usa ``pg_advisory_xact_lock``: a trava vive até o fim da
transação (commit/rollback), sem necessidade de liberação manual. Em outros
bancos (SQLite etc.) é um no-op — a serialização local vem do próprio
``transaction.atomic`` + constraint de identidade.

DEVE ser usado dentro de ``transaction.atomic()`` (``pg_advisory_xact_lock``
é uma trava de transação; fora de transação ela se solta imediatamente).

GARANTIA PARCIAL (#419): o PR B estende a trava ao card da cadeia
(``obter_ou_criar_documento``) e ao fluxo de origem do lançamento
(``_criar_documento_origem``). A constraint global de identidade é do PR D.
"""

import hashlib
from contextlib import ExitStack, contextmanager

from django.db import connection


@contextmanager
def travar_identidade(tipo, numero_normalizado, cartorio_id):
    """Adquire a trava advisory da identidade registral (no-op fora do Postgres).

    A chave é o resumo blake2b de 64 bits de ``tipo|numero|cartorio_id`` —
    estável entre processos e sem colisões práticas dentro do domínio de
    identidades do sistema.
    """
    if connection.vendor != 'postgresql':
        yield
        return

    resumo = f'{tipo}|{numero_normalizado}|{cartorio_id}'.encode('utf-8')
    chave = int.from_bytes(
        hashlib.blake2b(resumo, digest_size=8).digest(),
        'big',
        signed=True,
    )
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [chave])
    yield


@contextmanager
def travar_identidades(identidades):
    """Adquire as travas de várias identidades em ordem canônica.

    Ordena por ``(tipo, numero_normalizado, cartorio_id)`` para que dois
    chamadores concorrentes com conjuntos de origens em ordens opostas
    adquiram as travas na MESMA ordem — eliminando o deadlock entre
    lançamentos cujas origens se invertem (ex.: ``A;B`` vs ``B;A``, #419).

    Fora do Postgres é no-op (cada ``travar_identidade`` já o é). As travas
    internas dos chamadores são reentrantes: readquirir a mesma identidade
    dentro da mesma transação não bloqueia.
    """
    ordenadas = sorted(
        identidades,
        key=lambda identidade: (
            identidade.tipo,
            identidade.numero_normalizado,
            identidade.cartorio_id,
        ),
    )
    with ExitStack() as stack:
        for identidade in ordenadas:
            stack.enter_context(
                travar_identidade(
                    identidade.tipo,
                    identidade.numero_normalizado,
                    identidade.cartorio_id,
                )
            )
        yield
