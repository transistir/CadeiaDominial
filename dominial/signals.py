"""
Signals Django para processamento automático
"""
from django.db.models import ProtectedError
from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from .models import Documento, DocumentoImportado, Lancamento, LancamentoOrigem
from .services.lancamento_origem_service import LancamentoOrigemService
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
      token completo (limite de token: ``M2000`` não cita ``M200``;
      ignorada para números curtos);
    - ``DocumentoImportado`` com ``imovel_origem`` diferente do imóvel do
      documento (ex.: documento adotado pelo #419).
    """
    imovel_id = instance.imovel_id
    protegidos = []

    referencias_documento_origem = (
        Lancamento.objects
        .filter(documento_origem=instance)
        .exclude(documento__imovel_id=imovel_id)
    )
    protegidos.extend(referencias_documento_origem[:LIMITE_REFERENCIAS_NA_EXCECAO])

    referencias_origem_estruturada = (
        LancamentoOrigem.objects
        .filter(
            tipo_documento=instance.tipo.tipo,
            numero_normalizado=instance.numero_normalizado,
            cartorio_id=instance.cartorio_id,
        )
        .exclude(lancamento__documento__imovel_id=imovel_id)
        .distinct()
    )
    protegidos.extend(referencias_origem_estruturada[:LIMITE_REFERENCIAS_NA_EXCECAO])

    numero = (instance.numero or '').strip()
    if len(numero) >= 3:
        padrao = r'(?<![0-9A-Za-z])' + re.escape(numero) + r'(?![0-9A-Za-z])'
        referencias_origem_textual = (
            Lancamento.objects
            .filter(origem__iregex=padrao)
            .exclude(documento__imovel_id=imovel_id)
            .distinct()
        )
        protegidos.extend(referencias_origem_textual[:LIMITE_REFERENCIAS_NA_EXCECAO])

    referencias_importacao = (
        DocumentoImportado.objects
        .filter(documento=instance)
        .exclude(imovel_origem_id=imovel_id)
    )
    protegidos.extend(referencias_importacao[:LIMITE_REFERENCIAS_NA_EXCECAO])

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
