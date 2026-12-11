"""
Signals Django para processamento automático
"""
from django.db.models import ProtectedError, Q
from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from .models import Documento, Lancamento, LancamentoOrigem
from .services.lancamento_origem_leitura_service import (
    LancamentoOrigemLeituraService,
)
from .services.lancamento_origem_service import LancamentoOrigemService
from .utils.documento_identidade_utils import PREFIXOS_POR_TIPO
from .utils.exclusao_contexto import imoveis_em_exclusao
import logging
import re

logger = logging.getLogger(__name__)

# A exceção carrega uma amostra dos objetos protetores (a view só usa os
# tipos, para não vazar PII); o limite evita materializar referências em massa.
LIMITE_REFERENCIAS_NA_EXCECAO = 20

# Tamanho do lote de leitura dos candidatos textuais (``iterator`` com
# ``prefetch_related`` carrega as origens estruturadas lote a lote). TODOS
# os candidatos são percorridos e confirmados um a um com o leitor
# canônico: o tamanho do lote não é teto — nenhum truncamento decide a
# exclusão; o limite acima só amostra a exceção.
TAMANHO_LOTE_CANDIDATOS_TEXTO = 200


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
      ``M200`` — e o limite de token mantém ``M2000`` sem citar ``200``. O
      regex é apenas o PRÉ-FILTRO barato no banco; cada candidato é
      CONFIRMADO em Python com o leitor canônico
      (``LancamentoOrigemLeituraService.obter_origens``), comparando a
      identidade completa ``(tipo, numero_normalizado, cartorio_id)``. A
      guarda fica idêntica ao resolvedor por construção: a origem
      ESTRUTURADA tem precedência (o texto legado só é lido quando ela não
      existe), o número sem prefixo é ``matricula`` e o cartório é o de
      fato (explícito em ``cartorio_origem``; sem ele, o do documento do
      lançamento). A mesma matrícula em outro cartório é homônimo legítimo
      e não bloqueia. A TI NÃO faz parte da identidade registral e não
      restringe a busca: uma referência legada em imóvel de outra TI, no
      mesmo cartório, resolve para este documento e quebraria a cadeia da
      outra TI se a exclusão seguisse.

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
        # O regex é só o pré-filtro barato no banco; a confirmação da
        # identidade completa (estrutura com precedência, tipo e cartório de
        # fato) é em Python, com o MESMO leitor usado pelo resolvedor.
        # Todos os candidatos são percorridos em lotes (``iterator``): o
        # tamanho do lote é só de leitura — a exceção carrega amostra, mas
        # a decisão binária (bloquear/não bloquear) precisa de confirmação
        # real de cada candidato.
        alvo = (instance.tipo.tipo, instance.numero_normalizado, instance.cartorio_id)
        candidatos = (
            Lancamento.objects
            .filter(origem__iregex=padrao)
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
            # documento__cartorio: o fallback textual lê o cartório do
            # documento do lançamento — sem ele, cada candidato sem
            # cartorio_origem custa uma query (N+1).
            .select_related('documento__cartorio', 'cartorio_origem')
            .prefetch_related(LancamentoOrigemLeituraService.prefetch_linhas())
            .order_by('pk')
        )
        confirmados = []
        for lancamento in candidatos.iterator(chunk_size=TAMANHO_LOTE_CANDIDATOS_TEXTO):
            if any(
                (o.tipo_documento, o.numero_normalizado, o.cartorio_id) == alvo
                for o in LancamentoOrigemLeituraService.obter_origens(lancamento)
            ):
                confirmados.append(lancamento)
                # A exceção só carrega amostra: confirmadas as referências
                # de que ela precisa, parar de percorrer.
                if len(confirmados) >= LIMITE_REFERENCIAS_NA_EXCECAO:
                    break
        protegidos.extend(confirmados)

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
