"""Contexto de exclusão conjunta de imóveis (#419).

Quando vários imóveis são excluídos na mesma operação — ``imovel.delete()``
de uma instância ou ``Imovel.objects.filter(...).delete()`` em massa — as
referências ENTRE eles (``Lancamento.documento_origem``, ``LancamentoOrigem``
e a citação textual do número na ``origem``) apontam para objetos que também
vão sair, e não podem bloquear a exclusão. A guarda de exclusão de
``Documento`` (``dominial.signals``) consulta este contexto e pula as
referências cujo imóvel também está sendo excluído.

``ContextVar`` (e não variável de módulo) para não vazar o estado entre
threads e para aninhar corretamente: uma exclusão em massa disparada dentro
de outra acumula os dois conjuntos e o estado anterior é restaurado no fim.
"""

from contextlib import contextmanager
from contextvars import ContextVar

_imoveis_em_exclusao = ContextVar('imoveis_em_exclusao', default=frozenset())


def imovel_em_exclusao(imovel_id):
    """True se o imóvel está em uma exclusão em curso (sozinho ou conjunta)."""
    return imovel_id in _imoveis_em_exclusao.get()


def imoveis_em_exclusao():
    """Frozenset com os PKs dos imóveis em exclusão no contexto atual."""
    return _imoveis_em_exclusao.get()


@contextmanager
def registrar_imoveis_em_exclusao(ids):
    """Registra os imóveis como "em exclusão" durante o bloco.

    Aninhamento acumula: dentro do bloco, ``imoveis_em_exclusao()`` devolve a
    união dos PKs já registrados com os novos. O conjunto anterior volta no
    ``finally``, mesmo se o bloco levantar exceção.
    """
    atuais = set(_imoveis_em_exclusao.get())
    atuais.update(i for i in ids if i is not None)
    token = _imoveis_em_exclusao.set(frozenset(atuais))
    try:
        yield
    finally:
        _imoveis_em_exclusao.reset(token)
