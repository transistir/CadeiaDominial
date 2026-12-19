""""Não lançar" na revisão por ato: descartar, reabrir e a página do ato
descartado (ajustes pós-entrega dos analistas).

Irmão de ``revisar_extras``: a cola de view (messages/redirect/render) fica
aqui para ``revisar.py`` caber nas 400 linhas. A GRAVAÇÃO fica em
``revisao_ato.descarte`` (``aplicar_linha(incluir=False)`` na linha raiz
``/acts/N``, com as travas de ``salvar_ato``) — o POST de "não lançar" é
recusado para ato já importado e é idempotente para ato já descartado.

O ato descartado NÃO tem formulário: o ``prefill_do_ato`` levanta
``AtoInexistente`` para ato fora do contexto de revisão (descartado
inclusive), então o GET renderiza esta página própria com o "Reincluir este
ato" (POST ``_reabrir_ato=1``) e os links de volta.
"""
import logging

from django.contrib import messages
from django.shortcuts import redirect

from .. import revisao_ato, services, views
from .resposta import _url_ato, _url_entrada, _url_tela
from .revisar_extras import _url_documento

logger = logging.getLogger(__name__)

MENSAGEM_ATO_NAO_LANCADO = (
    '✅ O ato {rotulo} foi marcado como "não lançar". Ele não será importado '
    'e não conta mais como pendência.'
)
MENSAGEM_ATO_REINCLUIDO = (
    '✅ O ato {rotulo} voltou para a revisão como pendente.'
)


def _mensagens_de_revisar():
    """Módulo ``revisar`` com import TARDIO: ele importa este no topo (ciclo)."""
    from . import revisar
    return revisar


def descartar(request, tis, imovel, documento, job, extracao, kwargs_job, ato):
    """POST de "não lançar este ato": marca e leva ao próximo pendente."""
    indice = ato['indice']
    try:
        resultado = revisao_ato.descartar_ato(request, job, extracao, indice)
    except services.ExtracaoRecusada:
        messages.warning(request, _mensagens_de_revisar().MENSAGEM_EXTRACAO_TROCOU)
        return redirect(_url_entrada(kwargs_job))
    except Exception:
        # Traceback só no log do servidor (mesma regra do _salvar_ato).
        logger.exception(
            'Erro ao marcar o ato %s como não lançar (job=%s, documento=%s)',
            indice, job.pk, documento.pk,
        )
        messages.error(
            request, _mensagens_de_revisar().MENSAGEM_ERRO_INTERNO_DO_ATO,
        )
        return redirect(_url_tela(kwargs_job))
    if resultado.situacao != 'salvo':
        messages.error(request, resultado.mensagem)
        return redirect(_url_tela(kwargs_job))
    messages.success(request, MENSAGEM_ATO_NAO_LANCADO.format(rotulo=ato['rotulo']))
    if resultado.restantes:
        return redirect(_url_ato(kwargs_job, resultado.restantes[0]))
    messages.success(
        request, _mensagens_de_revisar().MENSAGEM_REVISAO_CONCLUIDA,
    )
    return redirect(_url_documento(tis, imovel, documento))


def reabrir(request, tis, imovel, documento, job, extracao, kwargs_job, ato):
    """POST de "Reincluir este ato": devolve o ato a pendente e o reabre."""
    indice = ato['indice']
    try:
        resultado = revisao_ato.reabrir_ato(request, job, extracao, indice)
    except services.ExtracaoRecusada:
        messages.warning(request, _mensagens_de_revisar().MENSAGEM_EXTRACAO_TROCOU)
        return redirect(_url_entrada(kwargs_job))
    except Exception:
        logger.exception(
            'Erro ao reincluir o ato %s na revisão (job=%s, documento=%s)',
            indice, job.pk, documento.pk,
        )
        messages.error(
            request, _mensagens_de_revisar().MENSAGEM_ERRO_INTERNO_DO_ATO,
        )
        return redirect(_url_ato(kwargs_job, indice))
    if resultado.situacao != 'salvo':
        messages.error(request, resultado.mensagem)
    else:
        messages.success(
            request, MENSAGEM_ATO_REINCLUIDO.format(rotulo=ato['rotulo']),
        )
    return redirect(_url_ato(kwargs_job, indice))


def mostrar_ato_descartado(request, tis, imovel, documento, extracao,
                           kwargs_job, atos, ato):
    """A página do ato marcado como "não lançar": reincluir ou voltar."""
    proximo = revisao_ato.proximo_pendente(atos)
    return views.render(request, 'ia_ocr/revisao_ato_descartado.html', {
        'tis': tis,
        'imovel': imovel,
        'documento': documento,
        'rotulo': ato['rotulo'],
        'posicao': ato['posicao'],
        'total': len(atos),
        'extracao_id': extracao.pk,
        'url_documento': _url_documento(tis, imovel, documento),
        'url_entrada': _url_entrada(kwargs_job),
        'url_proximo': (
            _url_ato(kwargs_job, proximo['indice']) if proximo else None
        ),
    })
