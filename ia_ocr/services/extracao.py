"""Solicitação de extração estruturada: reserva, HTTP e persistência.

``solicitar_extracao`` resolve ``get_extracao_backend`` e ``IndicePessoas``
VIA O PACOTE (``services.<nome>``): os testes fazem ``mock.patch`` em
``ia_ocr.services`` e o patch só vale se o call site resolver o nome no
objeto do pacote, a cada chamada.
"""

import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .. import estados, services
from ..estados import TransicaoConcorrente
from ..extracao_backends import ExtracaoBackendError, ResultadoExtracao
from ..extracao_schema import (
    SCHEMA_VERSION_PEDIDO, PayloadExtracaoInvalido, validar_payload,
)
from ..models import (
    CampoSugerido, ExtracaoSugerida, OcrJob, PaginaOcr, PendenciaLimpezaArquivo,
)
from ..revisao import IndiceCartorios, desnormalizar, enriquecer_payload
from .erros import (
    ExtracaoConcorrente, ExtracaoIncompativel, ExtracaoIndisponivel,
    ExtracaoPayloadInvalido, ExtracaoRecusada, _codigo_backend_para_log,
)

logger = logging.getLogger(__name__)

def _validar_solicitacao_extracao(job, extracao_id, somente_se_inexistente=False):
    if job.status not in {
        estados.CONCLUIDO, estados.TEXTO_CONFIRMADO, estados.EXTRAIDO,
        # Reextração da revisão ("Extrair novamente"): em `revisado` o job
        # não transiciona no fim (só `concluido`/`texto_confirmado` viram
        # `extraido`) — a revisão segue válida em extraido/revisado.
        estados.REVISADO,
    }:
        raise ExtracaoRecusada('estado_invalido')
    vigente = job.extracao_vigente()
    if somente_se_inexistente and vigente is not None:
        # PR #319: o POST atrasado de uma segunda aba não cria extração
        # vigente nova (o que esconderia as correções gravadas na primeira).
        raise ExtracaoRecusada('extracao_existente')
    vigente_id = vigente.pk if vigente is not None else None
    if extracao_id is not None and str(extracao_id) != str(vigente_id):
        raise ExtracaoConcorrente()
    if (
        job.extracao_reservada_ate is not None
        and job.extracao_reservada_ate > timezone.now()
    ):
        raise ExtracaoConcorrente()
    return vigente_id


def _textos_corrigidos_extracao(envelope, numeros_paginas):
    """Exige uma correção por página e DPI válido antes de persistir."""
    if not isinstance(envelope, dict):
        raise ExtracaoIndisponivel()
    dpi = envelope.get('dpi')
    if type(dpi) is not int or dpi <= 0:
        raise ExtracaoIndisponivel()
    paginas = envelope.get('paginas')
    if not isinstance(paginas, list):
        raise ExtracaoIndisponivel()
    textos = {}
    for pagina in paginas:
        if not isinstance(pagina, dict):
            raise ExtracaoIndisponivel()
        numero = pagina.get('pagina')
        texto = pagina.get('texto_corrigido')
        if (
            type(numero) is not int
            or numero not in numeros_paginas
            or numero in textos
            or not isinstance(texto, str)
        ):
            raise ExtracaoIndisponivel()
        textos[numero] = texto
    if set(textos) != numeros_paginas:
        raise ExtracaoIndisponivel()
    return textos


def _valor_nao_vazio(valor):
    """Considera strings só depois de remover espaços; nulo é vazio."""
    return bool(valor.strip()) if isinstance(valor, str) else valor is not None


def _motivos_do_documento(envelope):
    """Avisos textuais do envelope, só strings não vazias (strip)."""
    motivos = envelope.get('motivos')
    if not isinstance(motivos, list):
        return []
    return [
        motivo.strip() for motivo in motivos
        if isinstance(motivo, str) and motivo.strip()
    ]


def _atos_nao_extraidos_do_documento(envelope):
    """Lista sanitizada de atos não extraídos: ``ordem`` int e ``motivo`` str."""
    atos = envelope.get('atos_nao_extraidos')
    if not isinstance(atos, list):
        return []
    resultado = []
    for ato in atos:
        if not isinstance(ato, dict):
            continue
        ordem = ato.get('ordem')
        motivo = ato.get('motivo')
        if type(ordem) is not int:
            continue
        if not isinstance(motivo, str) or not motivo.strip():
            continue
        resultado.append({'ordem': ordem, 'motivo': motivo.strip()})
    return resultado


# Campos de texto de cada origem da fase 3.5 (``origens_por_ato``); ``data``
# vai junto porque é o que o documento leu, mesmo sem campo no formulário.
CAMPOS_DA_ORIGEM = ('numero', 'tipo', 'livro', 'folha', 'data', 'cartorio')


def _origem_do_documento(origem):
    """Dict da origem com os campos de texto (strip; vazio sai) e a página.

    Valor não-string num campo de texto é descartado, não convertido — o
    serviço lê texto; inventar apresentação aqui não é papel do app. Origem
    sem NENHUM campo de texto (só ``evidencia_pagina``) não volta: é metadado
    da leitura, não dado para a tela virar linha vazia.
    """
    if not isinstance(origem, dict):
        return None
    resultado = {}
    for campo in CAMPOS_DA_ORIGEM:
        valor = origem.get(campo)
        if isinstance(valor, str) and valor.strip():
            resultado[campo] = valor.strip()
    if not resultado:
        return None
    pagina = origem.get('evidencia_pagina')
    if type(pagina) is int:
        resultado['evidencia_pagina'] = pagina
    return resultado


def _origens_por_ato_do_documento(envelope):
    """Lista sanitizada de ``origens_por_ato`` (fase 3.5): por ato, TODAS as
    origens lidas do documento.

    ``ordem_ato`` int (1-based, o ``ordem`` do ato no A3) e ``origens`` lista
    de dicts; item inválido vira ``None`` na MESMA posição — a 1ª é a que o
    A3 modela, e compactar a lista deslocava as seguintes (a tela trocava
    qual origem era extra). A entrada sem NENHUMA origem válida sai — o que
    sobra é o que a tela pode mostrar. O ``origem`` único do A3 segue intacto.
    """
    entradas = envelope.get('origens_por_ato')
    if not isinstance(entradas, list):
        return []
    resultado = []
    for entrada in entradas:
        if not isinstance(entrada, dict):
            continue
        ordem = entrada.get('ordem_ato')
        if type(ordem) is not int:
            continue
        origens_brutas = entrada.get('origens')
        if not isinstance(origens_brutas, list):
            continue
        origens = [_origem_do_documento(origem) for origem in origens_brutas]
        if not any(origem is not None for origem in origens):
            continue
        resultado.append({'ordem_ato': ordem, 'origens': origens})
    return resultado


def solicitar_extracao(
    job, usuario, extracao_id=None, somente_se_inexistente=False,
) -> ExtracaoSugerida:
    """Reserva → HTTP sem transação → persistência atômica da extração.

    O chamador deve executar fora de uma transação abrangente. Reextrações
    preservam as versões anteriores; a maior PK passa a ser a vigente.

    ``somente_se_inexistente`` (auto-extração da #314) recusa com
    ``ExtracaoRecusada('extracao_existente')`` quando o job já tem extração
    vigente — inclusive na releitura sob ``select_for_update``, que fecha a
    janela entre a leitura otimista e a transação. Sem o flag, a reextração
    manual funciona como antes.

    Falhas da chamada ao serviço (``ExtracaoBackendError``) e erros
    inesperados viram ``ExtracaoIndisponivel``; resposta fora do contrato
    (``PayloadExtracaoInvalido``) vira ``ExtracaoPayloadInvalido``, com
    código e caminho; 422 do serviço (formato da requisição recusado) vira
    ``ExtracaoIncompativel``. Nenhum dado do serviço vai para log ou exceção.
    """
    atual = OcrJob.objects.get(pk=job.pk)
    _validar_solicitacao_extracao(atual, extracao_id, somente_se_inexistente)
    reserva = uuid.uuid4()
    try:
        # F1: relê as guardas sob trava e só mantém a reserva durante o HTTP.
        with transaction.atomic():
            travado = OcrJob.objects.select_for_update().get(pk=job.pk)
            vigente_id = _validar_solicitacao_extracao(
                travado, extracao_id, somente_se_inexistente,
            )
            status_inicial = travado.status
            paginas = list(travado.paginas.all())
            versoes = {
                pagina.numero_pagina: pagina.versao for pagina in paginas
            }
            if not paginas or any(pagina.texto_ocr is None for pagina in paginas):
                raise ExtracaoRecusada('sem_texto_ocr')
            if any(pagina.confirmado_em is None for pagina in paginas):
                raise ExtracaoRecusada('texto_nao_confirmado')
            documento = travado.documento_digital.documento
            numero_documento = documento.numero.strip()
            contexto = {
                'cartorio': documento.cartorio.nome,
                'municipio': documento.cartorio.cidade,
                'dpi': travado.dpi or 200,
            }
            requisicao = {
                'schema_version': SCHEMA_VERSION_PEDIDO,
                'job_id': str(travado.job_id),
                'tipo_documento': documento.tipo.tipo,
                'paginas': [
                    {'pagina': pagina.numero_pagina, 'texto': pagina.texto_exibido}
                    for pagina in paginas
                ],
                'contexto': contexto,
            }
            if numero_documento:
                requisicao['numero_documento'] = numero_documento
            travado.extracao_reserva = reserva
            travado.extracao_reservada_ate = timezone.now() + timedelta(
                seconds=settings.EXTRACAO_HTTP_TIMEOUT_SECONDS + 30,
            )
            travado.save(update_fields=['extracao_reserva', 'extracao_reservada_ate'])

        # F2: nenhuma transação aberta pelo serviço durante a chamada externa.
        envelope = services.get_extracao_backend().extrair(requisicao)
        if isinstance(envelope, ResultadoExtracao):
            envelope = envelope.payload
        numeros_paginas = {pagina.numero_pagina for pagina in paginas}
        textos_corrigidos = _textos_corrigidos_extracao(envelope, numeros_paginas)
        payload_servico = envelope['extracao']
        validar_payload(payload_servico, travado.job_id, numeros_paginas)
        meta = envelope.get('meta', {})
        numero_extraido = (
            meta.get('numero_extraido') if isinstance(meta, dict) else None
        )

        # F3: respostas tardias não podem sobrescrever outra reserva/versão.
        with transaction.atomic():
            travado = OcrJob.objects.select_for_update().get(pk=job.pk)
            vigente = travado.extracao_vigente()
            if (
                travado.extracao_reserva != reserva
                or travado.status != status_inicial
                or (vigente.pk if vigente is not None else None) != vigente_id
            ):
                raise ExtracaoConcorrente()
            paginas = list(
                PaginaOcr.objects.select_for_update().filter(
                    ocr_job=travado,
                )
            )
            if (
                {pagina.numero_pagina for pagina in paginas} != set(versoes)
                or any(
                    pagina.versao != versoes[pagina.numero_pagina]
                    for pagina in paginas
                )
            ):
                raise ExtracaoConcorrente()
            agora = timezone.now()
            for pagina in paginas:
                pagina.texto_corrigido = textos_corrigidos[pagina.numero_pagina]
                pagina.corrigido_em = agora
            PaginaOcr.objects.bulk_update(paginas, ['texto_corrigido', 'corrigido_em'])
            payload = enriquecer_payload(
                payload_servico, services.IndicePessoas(), IndiceCartorios(),
            )
            meta_payload = payload.get('meta')
            if not isinstance(meta_payload, dict):
                meta_payload = {}
                payload['meta'] = meta_payload
            if isinstance(numero_extraido, dict) and any(
                _valor_nao_vazio(numero_extraido.get(chave))
                for chave in ('raw', 'normalized')
            ):
                meta_payload['numero_extraido'] = dict(numero_extraido)
            motivos = _motivos_do_documento(envelope)
            if motivos:
                meta_payload['motivos'] = motivos
            atos_nao_extraidos = _atos_nao_extraidos_do_documento(envelope)
            if atos_nao_extraidos:
                meta_payload['atos_nao_extraidos'] = atos_nao_extraidos
            origens_por_ato = _origens_por_ato_do_documento(envelope)
            if origens_por_ato:
                meta_payload['origens_por_ato'] = origens_por_ato
            extracao = ExtracaoSugerida.objects.create(
                ocr_job=travado,
                payload_servico=payload_servico,
                payload=payload,
                schema_version=payload_servico['schema_version'],
                provider=payload_servico['meta']['provider'],
                solicitada_por=usuario,
                finalizada_em=None,
            )
            CampoSugerido.objects.bulk_create(desnormalizar(extracao, payload, paginas))
            travado.dpi = envelope['dpi']
            travado.extracao_reserva = None
            travado.extracao_reservada_ate = None
            travado.save(update_fields=['dpi', 'extracao_reserva', 'extracao_reservada_ate'])
            if status_inicial in {estados.CONCLUIDO, estados.TEXTO_CONFIRMADO}:
                travado.transicionar(estados.EXTRAIDO, usuario=usuario)
    except Exception as erro:
        # Atomic separado: um rollback da F3 não deve restaurar a reserva.
        with transaction.atomic():
            OcrJob.objects.filter(pk=job.pk, extracao_reserva=reserva).update(
                extracao_reserva=None, extracao_reservada_ate=None,
            )
        if isinstance(erro, (IntegrityError, TransicaoConcorrente)):
            raise ExtracaoConcorrente() from None
        if isinstance(erro, PayloadExtracaoInvalido):
            # Resposta fora do contrato: código + caminho são estrutura (nunca
            # o valor lido), então podem ir ao log e à exceção.
            logger.warning(
                'job_id=%s extracao_payload_invalido codigo=%s caminho=%s',
                job.job_id, erro.codigo, erro.caminho,
            )
            raise ExtracaoPayloadInvalido(erro.codigo, erro.caminho) from None
        if isinstance(erro, ExtracaoBackendError):
            # Falha da CHAMADA (transporte, autenticação, tamanho, status HTTP
            # inesperado): não há payload para comparar com o contrato, então
            # segue ExtracaoIndisponivel ("não respondeu"). Exceção: o 422 do
            # serviço (EXTRACAO_INCOMPATIVEL) — o serviço respondeu e recusou
            # o formato da requisição, o que merece diagnóstico próprio em
            # vez de "não respondeu". O que distingue uma falha da outra é o
            # código estável, que vai ao log; a mensagem do backend (texto
            # livre) não.
            logger.warning(
                'job_id=%s extracao_backend_falhou codigo=%s',
                job.job_id, _codigo_backend_para_log(erro.codigo),
            )
            if erro.codigo == 'EXTRACAO_INCOMPATIVEL':
                raise ExtracaoIncompativel() from None
            raise ExtracaoIndisponivel() from None
        if isinstance(erro, (ExtracaoRecusada, ExtracaoConcorrente, ExtracaoIndisponivel)):
            raise
        # Inesperado: só o TIPO da exceção (str(erro)/traceback podem trazer
        # valor lido do serviço).
        logger.error(
            'job_id=%s extracao_falhou tipo_erro=%s', job.job_id, type(erro).__name__,
        )
        raise ExtracaoIndisponivel() from None

    job.status = travado.status
    job.dpi = travado.dpi
    job.atualizado_em = travado.atualizado_em
    job.extracao_reserva = None
    job.extracao_reservada_ate = None
    return extracao


def registrar_pendencia_limpeza(
    documento_digital_id, caminho_storage, documento_id=None
):
    """Registra a intenção de limpeza antes da remoção física do arquivo.

    A intenção é gravada na mesma transação que exclui o DocumentoDigital.
    Ela é removida quando a limpeza física conclui e permanece, para retomada
    pelo suporte, somente quando essa limpeza falha. Só o caminho fica no banco,
    nunca em log, para não expor o nome do arquivo fora do sistema.
    """
    return PendenciaLimpezaArquivo.objects.create(
        documento_digital_id=documento_digital_id,
        documento_id=documento_id,
        caminho_storage=caminho_storage,
    )
