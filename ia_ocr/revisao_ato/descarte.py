"""Descartar/reabrir ato na revisão — "não lançar" (ajustes pós-entrega).

O mecanismo é o do nível de LINHA, sem coluna nova: ``aplicar_linha`` com
``incluir=False`` marca a linha RAIZ ``/acts/N`` como
``status_revisao='descartado'`` — o MESMO estado que o descarte de linha já
usa na tela de cards (``revisao/linhas.py``). Consequências, todas já
existentes no código:

- ``_contexto_revisao`` exclui o ramo do ato: ele sai de ``dados_revisados``,
  de ``pendencias`` e da importação — o banner deixa de contá-lo como
  pendência e nenhum lançamento nasce dele;
- ``atos_da_revisao`` CONTINUA listando o ato, com estado próprio
  (``descartado``): a sidebar o mostra como "não lançar", fora de
  ``proximo_pendente`` e de ``_restantes``;
- o casamento da reextração (P7) não o vê: a decisão de não lançar vale
  para esta extração e não é ressuscitada por leitura nova.

As travas são as de ``salvar_ato`` (transação, ``DocumentoDigital``, job e
extração sob trava, identidade da extração no POST) e a finalização é a
mesma: descartado o ÚLTIMO ato pendente, o job vai
EXTRAIDO→REVISADO→IMPORTADO — não restou nada a importar. Reabrir devolve a
linha raiz a ``sugerido``/``editado`` (o ``aplicar_linha`` preserva a edição
anterior) e não transiciona nada.
"""

from django.db import transaction

from dominial.models import DocumentoDigital

from .. import estados, importacao, revisao, services
from ..revisao import aplicar_linha
from .consulta import (
    ESTADO_DESCARTADO,
    ESTADO_IMPORTADO,
    Resultado,
    atos_da_revisao,
)
from .rascunho import limpar_rascunho
from .salvar import (
    MENSAGEM_ATO_FORA_DA_REVISAO,
    MENSAGEM_JOB_FORA_DE_REVISAO,
    MOTIVO_TRANSICAO,
    _restantes,
)

MENSAGEM_DESCARTE_DE_IMPORTADO = (
    'Este ato já foi salvo como lançamento e não pode ser marcado como '
    '"não lançar". Nada foi gravado.'
)
MENSAGEM_REABRIR_NAO_DESCARTADO = (
    'Este ato não está marcado como "não lançar". Nada foi gravado.'
)


def descartar_ato(request, job, extracao, indice):
    """Marca o ato ``indice`` como "não lançar" e finaliza se não restou nada.

    Devolve ``Resultado('salvo', restantes=...)`` — ``restantes`` são os atos
    ainda pendentes, para a view levar ao próximo — ou ``'recusado'`` com a
    mensagem do motivo. Levanta ``services.ExtracaoRecusada`` quando a
    extração deixou de ser a vigente.
    """
    with transaction.atomic():
        extracao, job, raiz, atual, atos = _preparar(
            request, job, extracao, indice,
        )
        if job.status not in (estados.EXTRAIDO, estados.REVISADO):
            return Resultado('recusado', mensagem=MENSAGEM_JOB_FORA_DE_REVISAO)
        if raiz is None or atual is None:
            return Resultado('recusado', mensagem=MENSAGEM_ATO_FORA_DA_REVISAO)
        if atual['estado'] == ESTADO_IMPORTADO:
            # O lançamento existe: "não lançar" não apaga gravado; a edição
            # do lançamento é que corrige/exclui.
            return Resultado(
                'recusado', mensagem=MENSAGEM_DESCARTE_DE_IMPORTADO,
                restantes=_restantes(atos, atual['indice']),
            )
        if atual['estado'] == ESTADO_DESCARTADO:
            # Clique duplo ou aba velha: já está marcado — nada a fazer.
            return Resultado('salvo', restantes=_restantes(atos, atual['indice']))
        aplicar_linha(raiz, incluir=False, usuario=request.user)
        raiz.save()
        # O rascunho do ato descartado não serve mais para nada.
        limpar_rascunho(request, extracao, atual['indice'])
        restantes = _restantes(atos, atual['indice'])
        _finalizar_se_acabou(job, request.user, restantes)
        return Resultado('salvo', restantes=restantes)


def reabrir_ato(request, job, extracao, indice):
    """Reinclui o ato ``indice`` marcado como "não lançar".

    A linha raiz volta a ``sugerido`` (ou ``editado``, se havia valor
    preservado do descarte): o ato torna-se pendente de novo, com o pré
    -preenchimento de sempre. Não transiciona job — o salvar é que decide a
    finalização, como antes.
    """
    with transaction.atomic():
        extracao, job, raiz, atual, atos = _preparar(
            request, job, extracao, indice,
        )
        if job.status not in (estados.EXTRAIDO, estados.REVISADO):
            return Resultado('recusado', mensagem=MENSAGEM_JOB_FORA_DE_REVISAO)
        if raiz is None or atual is None:
            return Resultado('recusado', mensagem=MENSAGEM_ATO_FORA_DA_REVISAO)
        if atual['estado'] != ESTADO_DESCARTADO:
            return Resultado(
                'recusado', mensagem=MENSAGEM_REABRIR_NAO_DESCARTADO,
                restantes=_restantes(atos, atual['indice']),
            )
        aplicar_linha(raiz, incluir=True, usuario=request.user)
        raiz.save()
        return Resultado('salvo', restantes=_restantes(atos, atual['indice']))


def _preparar(request, job, extracao, indice):
    """``(extracao, job, raiz, atual, atos)`` sob as travas de ``salvar_ato``.

    Chamar DENTRO de ``transaction.atomic()``: as travas (``DocumentoDigital``,
    job e extração) precisam durar até a gravação. Levanta
    ``services.ExtracaoRecusada`` quando o POST não carrega a extração
    vigente; ``raiz``/``atual``/``atos`` vêm ``None`` quando o índice não é de
    um ato da extração — e o status do job volta para a chamada conferir.
    """
    DocumentoDigital.objects.select_for_update().get(
        pk=job.documento_digital_id,
    )
    extracao = services._travar_extracao_revisao(extracao)
    if (request.POST.get('extracao_id') or '').strip() != str(extracao.pk):
        raise services.ExtracaoRecusada('extracao_nao_vigente')
    job = extracao.ocr_job
    linhas = importacao._linhas_por_chave(extracao)
    raiz = linhas.get(f'/acts/{int(indice)}')
    if raiz is None or raiz.tipo_valor != 'ato':
        return extracao, job, None, None, None
    atos = atos_da_revisao(extracao, revisao._montar_dados(extracao), linhas)
    atual = next((ato for ato in atos if ato['indice'] == int(indice)), None)
    return extracao, job, raiz, atual, atos


def _finalizar_se_acabou(job, usuario, restantes):
    """Descartado o ÚLTIMO ato pendente, o job fecha como no ``salvar_ato``."""
    if job.status == estados.EXTRAIDO:
        job.transicionar(
            estados.REVISADO, usuario=usuario, motivo=MOTIVO_TRANSICAO,
        )
    if not restantes:
        job.transicionar(
            estados.IMPORTADO, usuario=usuario, motivo=MOTIVO_TRANSICAO,
        )
