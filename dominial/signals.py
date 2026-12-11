"""
Signals Django para processamento automático
"""
from django.db.models import ProtectedError, Q
from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from .models import Documento, Lancamento, LancamentoOrigem
from .services.lancamento_origem_service import LancamentoOrigemService
from .utils.documento_identidade_utils import PREFIXOS_POR_TIPO
from .utils.exclusao_contexto import imoveis_em_exclusao
import logging
import re

logger = logging.getLogger(__name__)

# A exceção carrega uma amostra dos objetos protetores (a view só usa os
# tipos, para não vazar PII); o limite evita materializar referências em massa.
LIMITE_REFERENCIAS_NA_EXCECAO = 20


@receiver(post_save, sender=Lancamento)
def processar_origens_automaticas_signal(sender, instance, created, **kwargs):
    """
    Signal para processar origens automaticamente sempre que um lançamento for salvo
    """
    # Só processar se o lançamento tem documento e imóvel
    if not instance.documento or not instance.documento.imovel:
        return

    try:
        # Processar origens para criar documentos automáticos
        resultado = LancamentoOrigemService.processar_origens_automaticas(
            instance, instance.origem or '', instance.documento.imovel
        )

        if resultado:
            logger.info(f"Signal: {resultado} (Lançamento {instance.id})")

    except Exception:
        # O signal não pode derrubar o save, mas a falha nunca é silenciosa (#144)
        logger.exception(
            "Erro ao processar origens automaticamente para lançamento %s", instance.id
        )


@receiver(pre_delete, sender=Documento)
def bloquear_exclusao_documento_referenciado(sender, instance, **kwargs):
    """#419: impede excluir um documento referenciado por OUTRA cadeia.

    A exclusão de um documento move junto (cascade) tudo o que pertence ao
    PRÓPRIO imóvel dele — por isso referências internas do imóvel não
    bloqueiam. Referências externas (outra cadeia apontando para este
    documento) indicam que o documento ancora história de outra cadeia:
    - ``Lancamento.documento_origem`` de outro imóvel;
    - ``LancamentoOrigem`` (identidade estruturada) de outro imóvel;
    - ``Lancamento.origem`` textual de outro imóvel citando o número como
      token completo, por identidade normalizada: o prefixo de apresentação
      (``M``/``T``) e espaços são opcionais — ``M 200`` e ``200`` citam o
      ``M200`` — e o limite de token mantém ``M2000`` sem citar ``200``. A
      busca é restrita à MESMA TI e ao MESMO cartório de origem do
      lançamento (explícito em ``cartorio_origem``; sem ele, o cartório do
      documento do lançamento): a mesma matrícula em outro cartório ou TI é
      homônimo legítimo e não bloqueia.

    Exclusão conjunta (#419): referências cujo imóvel também está sendo
    excluído (``registrar_imoveis_em_exclusao``, em
    ``utils/exclusao_contexto.py``) apontam para objetos que vão sair junto
    e são puladas — não bloqueiam.

    ``DocumentoImportado`` NÃO participa da guarda: é rastro do
    reaproveitamento (#419) — não concede acesso e não é dependência de
    cadeia.
    """
    imovel_id = instance.imovel_id
    # Referências que sairão junto com a exclusão em curso: o próprio imóvel
    # e qualquer imóvel registrado na exclusão conjunta.
    pular_imoveis = imoveis_em_exclusao() | {imovel_id}
    protegidos = []

    referencias_documento_origem = (
        Lancamento.objects
        .filter(documento_origem=instance)
        .exclude(documento__imovel_id__in=pular_imoveis)
    )
    protegidos.extend(referencias_documento_origem[:LIMITE_REFERENCIAS_NA_EXCECAO])

    referencias_origem_estruturada = (
        LancamentoOrigem.objects
        .filter(
            tipo_documento=instance.tipo.tipo,
            numero_normalizado=instance.numero_normalizado,
            cartorio_id=instance.cartorio_id,
        )
        .exclude(lancamento__documento__imovel_id__in=pular_imoveis)
        .distinct()
    )
    protegidos.extend(referencias_origem_estruturada[:LIMITE_REFERENCIAS_NA_EXCECAO])

    digitos = (instance.numero_normalizado or '').strip()
    if digitos:
        # Identidade normalizada (#419): o corpo do número aceita espaços
        # entre os caracteres (``2 0 0``) e o prefixo de apresentação é
        # opcional; o limite de token (lookahead/lookbehind alfanumérico)
        # impede que ``M2000`` seja lido como citação de ``200``.
        prefixo = PREFIXOS_POR_TIPO.get(instance.tipo.tipo, '')
        corpo = r'\s*'.join(re.escape(caractere) for caractere in digitos)
        padrao = rf'(?<![0-9A-Za-z])(?:{re.escape(prefixo)}\s*)?{corpo}(?![0-9A-Za-z])'
        referencias_origem_textual = (
            Lancamento.objects
            .filter(origem__iregex=padrao)
            # Mesma TI: homônimo em outra TI é outro documento legítimo.
            .filter(
                documento__imovel__terra_indigena_id=(
                    instance.imovel.terra_indigena_id_id
                )
            )
            # Mesmo cartório: explícito no lançamento (cartorio_origem); sem
            # ele, o cartório do documento em que o lançamento está.
            .filter(
                Q(cartorio_origem_id=instance.cartorio_id)
                | Q(
                    cartorio_origem__isnull=True,
                    documento__cartorio_id=instance.cartorio_id,
                )
            )
            .exclude(documento__imovel_id__in=pular_imoveis)
            .distinct()
        )
        protegidos.extend(referencias_origem_textual[:LIMITE_REFERENCIAS_NA_EXCECAO])

    if not protegidos:
        return

    logger.warning(
        'exclusao de documento bloqueada por referencia externa (#419): '
        'documento id=%s referencias=%s',
        instance.pk,
        len(protegidos),
    )
    raise ProtectedError(
        'Documento referenciado por outras cadeias dominiais; remova essas '
        'referências antes de excluir.',
        protegidos,
    )
