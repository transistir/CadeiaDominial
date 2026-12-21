"""Banner da revisão em DOIS grupos: bloqueios × avisos (#332).

O grupo bloqueante mostra o que o próximo "salvar" recusaria. Sem rascunho
(GET), é o que o pré-preenchimento consegue provar — início sem origem/data e
a área sem decisão. Com rascunho (POST recusado ou restaurado da sessão, sempre
um ``QueryDict``), vale o POST: o que o usuário já resolveu sai do banner.

O grupo informativo nunca impede a gravação; ele é o que fica registrado no
lançamento para correção posterior (``avisos_registrados``).

O checkbox de descarte da área aparece nos DOIS grupos, enquanto a decisão
estiver pendente: no bloqueante com o valor vazio e no informativo quando o
rascunho já marcou o descarte. Ele nunca some no reenvio — era o trap da #320.
"""

from dominial.models import LancamentoTipo

from .. import importacao, revisao
from ..classe_pendencia import eh_bloqueante
from ..formulario import input_do_campo
from ..formulario.numeros import normalizar_numero_sugerido
from .bloqueios import (
    MOTIVO_AREA_SEM_DECISAO, _descarte_efetivo, bloqueios_do_post_itens,
    bloqueios_do_prefill,
)

MOTIVO_AREA_DESCARTADA = 'area_descartada'
MOTIVO_REQUER_TRANSMISSAO = 'requer_transmissao'

_DESCRICAO_MOTIVO_ATO_NAO_EXTRAIDO = {
    'ato_vazio': 'sem campos extraídos',
    'erro_provedor': 'falha na leitura automática',
    'erro_interno': 'falha na leitura automática',
    'prazo_do_job': 'tempo esgotado',
    'limite_de_atos': 'limite de atos atingido',
}


def _faixas_de_ordens(ordens):
    """Ordens ordenadas em faixas legíveis (``21–23, 25``)."""
    faixas = []
    inicio = anterior = ordens[0]
    for ordem in ordens[1:]:
        if ordem == anterior + 1:
            anterior = ordem
            continue
        faixas.append(
            str(inicio) if inicio == anterior else f'{inicio}–{anterior}',
        )
        inicio = anterior = ordem
    faixas.append(
        str(inicio) if inicio == anterior else f'{inicio}–{anterior}',
    )
    return ', '.join(faixas)


def avisos_do_documento(extracao):
    """Avisos do documento (fora do A3) prontos para o banner.

    ``motivos`` entram verbatim; ``atos_nao_extraidos`` são resumidos por
    motivo, com as ordens agrupadas em faixas. Lista vazia em extrações
    antigas ou com metadados inválidos.
    """
    payload = getattr(extracao, 'payload', None)
    if not isinstance(payload, dict):
        payload = {}
    meta = payload.get('meta')
    if not isinstance(meta, dict):
        meta = {}
    avisos = []
    vistos = set()

    def adicionar(texto):
        if texto and texto not in vistos:
            vistos.add(texto)
            avisos.append(texto)

    motivos = meta.get('motivos')
    if isinstance(motivos, list):
        for motivo in motivos:
            if isinstance(motivo, str) and motivo.strip():
                adicionar(motivo)

    atos = meta.get('atos_nao_extraidos')
    if isinstance(atos, list):
        ordens_por_motivo = {}
        for ato in atos:
            if not isinstance(ato, dict):
                continue
            ordem = ato.get('ordem')
            motivo = ato.get('motivo')
            if type(ordem) is not int:
                continue
            if not isinstance(motivo, str) or not motivo.strip():
                continue
            ordens_por_motivo.setdefault(motivo.strip(), set()).add(ordem)
        for codigo, ordens in ordens_por_motivo.items():
            ordenadas = sorted(ordens)
            descricao = _DESCRICAO_MOTIVO_ATO_NAO_EXTRAIDO.get(
                codigo, codigo,
            )
            faixas = _faixas_de_ordens(ordenadas)
            if len(ordenadas) == 1:
                adicionar(f'Ato {faixas} não extraído: {descricao}')
            else:
                adicionar(f'Atos {faixas} não extraídos: {descricao}')
    return avisos


def numero_divergente(extracao, documento):
    """Fragmento do banner para o número extraído, se houver valor efetivo."""
    payload = extracao.payload or {}
    meta = payload.get('meta') or {}
    numero = meta.get('numero_extraido') if isinstance(meta, dict) else None
    if not isinstance(numero, dict):
        return {}
    raw = numero.get('raw')
    normalized = numero.get('normalized')
    if isinstance(raw, str):
        raw = normalizar_numero_sugerido(raw.strip())
    if isinstance(normalized, str):
        normalized = normalizar_numero_sugerido(normalized.strip())
    extraido = raw or normalized
    if extraido in (None, ''):
        return {}
    return {
        'numero_divergente': {
            'cadastro': documento.numero,
            'extraido': extraido,
        },
    }


def avisos_do_formulario(prefill, extracao, indice, post=None):
    """Informativos do ato sem a pendência de área (tratada à parte).

    Com ``post`` (rascunho), o mesmo filtro do snapshot: o ``requer_*`` que o
    revisor já preencheu deixa de aparecer e de ser registrado.
    """
    avisos = [
        item for item in prefill.get('pendencias', ())
        if not eh_bloqueante(item['motivo'])
        and item['motivo'] != MOTIVO_AREA_SEM_DECISAO
    ]
    avisos.extend(_avisos_da_revisao(extracao, indice, post))
    return _dedupe_por_motivo(avisos)


def aviso_resolvido_no_post(aviso, post):
    """Se o input que o aviso pede já veio preenchido no POST.

    Só vale para ``requer_*`` (informativo de campo recomendado) e para
    ``requer_transmissao``. ``*_nao_consta`` e ``lido_sem_campo`` nunca são
    descartados; ``origem/data`` não tem input e por isso permanece.
    """
    if post is None:
        return False
    motivo = aviso.get('motivo') or ''
    if motivo == MOTIVO_REQUER_TRANSMISSAO:
        return _transmissao_preenchida(post)
    chave = aviso.get('chave') or ''
    if not motivo.startswith('requer_') or chave.endswith('/origem/data'):
        return False
    nome = input_do_campo(chave, _tipo_do_post(post))
    if nome is None:
        return False
    return _campo_preenchido(post, nome)


def _tipo_do_post(post):
    """Código do ``LancamentoTipo`` do POST (``registro``, ``averbacao``...)."""
    tipo_id = post.get('tipo_lancamento')
    if not str(tipo_id or '').strip():
        return None
    try:
        return LancamentoTipo.objects.filter(
            pk=tipo_id,
        ).values_list('tipo', flat=True).first()
    except (TypeError, ValueError):
        return None


def _campo_preenchido(post, nome):
    """Qualquer valor não vazio da lista conta (o service grava todos)."""
    for chave in (nome, f'{nome}[]'):
        for valor in post.getlist(chave):
            if (valor or '').strip():
                return True
    return False


def _transmissao_preenchida(post):
    transmitente = (
        _campo_preenchido(post, 'transmitente')
        or _campo_preenchido(post, 'transmitente_nome')
    )
    adquirente = (
        _campo_preenchido(post, 'adquirente')
        or _campo_preenchido(post, 'adquirente_nome')
    )
    return transmitente and adquirente


def _dedupe_por_motivo(avisos):
    """Deduplica pela identidade completa ``(motivo, rotulo)``.

    ``lido_sem_campo`` aparece VÁRIAS vezes no mesmo ato (CPF/RG, valor,
    data da origem...), cada um com o seu ``rotulo``. Deduplicar só pelo
    motivo engolia todos menos o primeiro.
    """
    vistos = set()
    resultado = []
    for aviso in avisos:
        identidade = (aviso.get('motivo'), aviso.get('rotulo'))
        if identidade in vistos:
            continue
        vistos.add(identidade)
        resultado.append(aviso)
    return resultado


def grupos_do_banner(prefill, extracao, indice, rascunho=None):
    """``{'bloqueios': [...], 'avisos': [...], 'avisos_documento': [...]}``.

    ``avisos_documento`` são os avisos do documento (fora do A3), comuns a
    todos os atos. O restante é do banner do ato ``indice``.

    Sem rascunho (GET): bloqueios do prefill (início sem origem/data) mais as
    pendências bloqueantes; avisos informativos do prefill mais
    ``revisao.avisos`` filtrados ao ato. Com rascunho (POST recusado ou
    sessão): só os bloqueios do POST — o que ainda falta para salvar.
    """
    indice = int(indice)
    if rascunho is None:
        pendencias = list(prefill.get('pendencias', ()))
        bloqueios = bloqueios_do_prefill(prefill)
        bloqueios.extend(
            item for item in pendencias if eh_bloqueante(item['motivo'])
        )
        avisos = avisos_do_formulario(prefill, extracao, indice)
    else:
        linhas = importacao._linhas_por_chave(extracao)
        bloqueios = bloqueios_do_post_itens(
            rascunho, extracao, indice, linhas,
        )
        avisos = avisos_do_formulario(prefill, extracao, indice, post=rascunho)
        avisos.extend(_area_descartada(prefill, rascunho))
        avisos = _dedupe_por_motivo(avisos)
    return {
        'bloqueios': bloqueios,
        'avisos': avisos,
        'avisos_documento': avisos_do_documento(extracao),
    }


def _area_descartada(prefill, post):
    """Checkbox da área preservado quando o rascunho já a descartou."""
    if not _descarte_efetivo(post):
        return []
    area = next(
        (item for item in prefill.get('pendencias', ())
         if item['motivo'] == 'unidade_area'),
        None,
    )
    if area is None:
        return []
    rotulo_descarte = area.get('rotulo_descarte', '')
    return [{
        'motivo': MOTIVO_AREA_DESCARTADA,
        'rotulo': area['rotulo'],
        'texto': rotulo_descarte,
        'rotulo_descarte': rotulo_descarte,
    }]


def _avisos_da_revisao(extracao, indice, post=None):
    """``revisao.avisos`` do ato, já descritos em texto de negócio.

    ``post`` descarta o ``requer_*`` que o revisor já preencheu — a mesma
    regra usada no snapshot persistido.
    """
    chave = f'/acts/{int(indice)}'
    resultado = []
    for aviso in revisao.avisos(extracao):
        chave_do_aviso = aviso.get('chave') or ''
        if chave_do_aviso != chave and not chave_do_aviso.startswith(
            f'{chave}/',
        ):
            continue
        if aviso_resolvido_no_post(aviso, post):
            continue
        descrito = revisao.descrever_aviso(aviso)
        resultado.append({
            'motivo': descrito['motivo'],
            'rotulo': descrito['rotulo'],
            'texto': descrito.get('local', ''),
        })
    return resultado
