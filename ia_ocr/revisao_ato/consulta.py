"""As abas da revisão: estado de cada ato e ordem de navegação."""

from dataclasses import dataclass, field

from dominial.models import Lancamento

from .. import importacao, revisao
from ..models import ImportacaoIA
from ..rotulos import analisar_rotulo, resolver_tipo
from . import casamento

ESTADO_PENDENTE = 'pendente'
ESTADO_IMPORTADO = 'importado'
ESTADO_DESCARTADO = 'descartado'

_PREFIXO_DA_ABA = {'registro': 'R', 'averbacao': 'Av'}


@dataclass
class Resultado:
    """O que aconteceu com o POST de salvar o ato.

    ``situacao``: ``salvo`` | ``invalido`` (o service recusou; nada gravado) |
    ``duplicata`` (origem já existe em outra cadeia; nada gravado) |
    ``ja_salvo`` (ato importado na extração vigente, ou casamento ambíguo de
    extração anterior — P7/RT §10.3, nada gravado) |
    ``recusado`` (job/ato fora da revisão).
    """

    situacao: str
    mensagem: str = ''
    mensagem_origens: str | None = None
    duplicata_info: dict | None = None
    lancamento: object = None
    lancamento_id: int | None = None
    # Índices dos atos que continuam pendentes depois deste POST, na ordem
    # da revisão. Vazio com ``salvo`` = a revisão acabou.
    restantes: list = field(default_factory=list)
    # #332: quantos avisos informativos ficaram gravados para correção
    # posterior na edição do lançamento.
    avisos_registrados: int = 0


# ---------------------------------------------------------------------------
# Atos e abas
# ---------------------------------------------------------------------------

def atos_da_revisao(extracao, dados=None, linhas=None):
    """As abas da revisão, na ordem do A3: ``[{indice, chave, posicao, rotulo,
    eh_inicio, estado, lancamento_id, pode_ja_salvo, aviso}]``.

    ``eh_inicio`` marca o ato de início de matrícula ("Abertura"): a sidebar
    o exibe por ÚLTIMO (regra do dono, #370, 21/11), em qualquer posição que
    ele ocupe no A3.

    O tipo que decide ``eh_inicio``/rótulo é o do ``Lancamento`` já gravado
    quando existe: o revisor pode MUDAR o tipo no formulário e salvar, e daí
    em diante a extração não manda mais (#370, review do PR #377). Sem
    lançamento, vale a precedência da importação (``resolver_tipo``).

    ``importado`` = existe ``ImportacaoIA`` de um lançamento ATUAL (não
    excluído) para a linha do ato NESTA extração, OU o ato casou com um
    lançamento salvo por uma extração ANTERIOR do mesmo job (P7 do RT §10.3:
    a reextração não pode duplicar ato já salvo — mesmo tipo efetivo e
    número, ou, sem número, a mesma posição entre os atos daquele tipo).
    Lançamento excluído depois deixa o rastro mas volta o ato a ``pendente``
    — o revisor pode salvá-lo de novo. Empate no casamento não casa
    automático: o ato segue ``pendente`` com ``pode_ja_salvo``/``aviso``
    (regra 3 do RT — salvar de novo é recusado). Só lê o banco.

    ``descartado`` (ajustes pós-entrega: "não lançar") = a LINHA RAIZ
    ``/acts/N`` está com ``status_revisao='descartado'`` (``aplicar_linha``
    com ``incluir=False``, sem coluna nova). O ato descartado CONTINUA na
    lista — a sidebar o mostra como "não lançar" — mas sai do casamento da
    reextração (a decisão do revisor nesta extração vence; o P7 não o
    ressuscita) e não é ``pendente`` nem ``importado``: não conta para
    ``proximo_pendente`` nem para ``_restantes``. Em ``pendencias``/``dados
    _revisados`` ele já não aparece (``_contexto_revisao`` exclui o ramo).
    """
    dados = dados if dados is not None else revisao._montar_dados(extracao)
    linhas = linhas if linhas is not None else importacao._linhas_por_chave(extracao)
    vinculos = list(
        ImportacaoIA.objects.filter(
            ocr_job_id=extracao.ocr_job_id, modelo='Lancamento',
            campo__isnull=False, lancamento__isnull=False,
        ).values_list('campo__chave', 'campo__extracao_id', 'lancamento_id')
    )
    salvos = {
        chave: lancamento_id
        for chave, extracao_id, lancamento_id in vinculos
        if extracao_id == extracao.pk
    }
    # Uma leitura em lote para todos os atos — nunca uma por ato (N+1). Valem
    # para o vínculo direto (tipo da aba) e para o casamento da reextração.
    lancamentos = {
        lancamento_id: (tipo, numero)
        for lancamento_id, tipo, numero in Lancamento.objects.filter(
            pk__in={lancamento_id for _, _, lancamento_id in vinculos},
        ).values_list('id', 'tipo__tipo', 'numero_lancamento')
    }
    descartados = {
        campo.chave for campo in linhas.values()
        if campo.tipo_valor == 'ato' and campo.status_revisao == 'descartado'
    }
    # O tipo do descartado usa o MESMO resolvedor da tela (``resolucoes_de
    # _tipo``), que resolve no contexto que ignora só o descarte do próprio
    # ato — uma leitura única de ``extracao.campos``, só quando há descarte.
    resolucoes = revisao.resolucoes_de_tipo(extracao) if descartados else {}
    por_dados = {ato.chave: ato for ato in dados.atos}
    montados = []
    for posicao, bruto in enumerate(_ordem_dos_atos(extracao, linhas), start=1):
        chave = bruto.chave
        indice = int(chave.rsplit('/', 1)[1])
        lancamento_id = salvos.get(chave)
        analisado = analisar_rotulo(
            (revisao.rotulo_efetivo(chave, linhas) or '').strip(),
        )
        if chave in descartados:
            tipo = resolucoes.get(chave, (None, None))[0]
        else:
            tipo = _tipo_efetivo(
                por_dados[chave], analisado,
                (lancamentos.get(lancamento_id) or (None, None))[0],
            )
        montados.append({
            'posicao': posicao,
            'indice': indice,
            'chave': chave,
            'analisado': analisado,
            'tipo': tipo,
            'lancamento_id': None if chave in descartados else lancamento_id,
            'ato': por_dados.get(chave),
            'descartado': chave in descartados,
        })
    casados, avisos = casamento.casar_com_anteriores(
        extracao, vinculos, lancamentos,
        [
            (
                item['indice'],
                item['tipo'],
                None if item['descartado'] else _numero_do_ato(item),
                # Descarte NÃO apaga posição (P1 Greptile): o ato descartado
                # entra na contagem de ordinais (mesma régua do lado salvo,
                # que conta todos os atos do documento) e sai do casamento
                # pelo mesmo atalho do vínculo direto — não reivindica
                # candidato nem gera aviso, e os índices seguintes não
                # escorregam de posição.
                item['descartado'] or item['lancamento_id'] is not None,
            )
            for item in montados
        ],
    )
    atos = []
    for item in montados:
        indice = item['indice']
        lancamento_id = (
            None if item['descartado']
            else item['lancamento_id'] or casados.get(indice)
        )
        aviso = avisos.get(indice, '')
        atos.append({
            'indice': indice,
            'chave': item['chave'],
            'posicao': item['posicao'],
            'rotulo': _rotulo_da_aba(item['analisado'], indice, item['tipo']),
            'eh_inicio': item['tipo'] == 'inicio_matricula',
            'estado': (
                ESTADO_DESCARTADO if item['descartado']
                else ESTADO_IMPORTADO if lancamento_id else ESTADO_PENDENTE
            ),
            'lancamento_id': lancamento_id,
            'pode_ja_salvo': bool(aviso),
            'aviso': aviso,
        })
    return atos


def _ordem_dos_atos(extracao, linhas):
    """Os campos-raiz de ato, na MESMA ordem de ``dados.atos``.

    ``_montar_dados`` ordena por ``(ordem do A3, índice)``; os descartados
    não estão lá (o ramo sai de ``_contexto_revisao``), então a ordem é
    refeita aqui pela MESMA chave lida do payload — a posição de cada ato,
    descartado inclusive, segue a do documento.
    """
    payload = extracao.payload_servico or extracao.payload
    atos_payload = payload.get('acts') or []

    def ordem(campo):
        indice = int(campo.chave.rsplit('/', 1)[1])
        metadados = atos_payload[indice] if indice < len(atos_payload) else {}
        return (metadados.get('ordem', indice + 1), indice)

    return sorted(
        (campo for campo in linhas.values() if campo.tipo_valor == 'ato'),
        key=ordem,
    )


def _numero_do_ato(item):
    """Número do ato na extração vigente: o do rótulo R/Av ou, sem ele, o
    número puro do campo revisado — a MESMA leitura do pré-preenchimento e
    da gravação (``formulario._numero_simples``)."""
    analisado = item['analisado']
    if analisado.reconhecido and not analisado.eh_matricula and analisado.numero:
        return analisado.numero
    return importacao._numero_de_ato_do_campo(item['ato'].numero_lancamento)


def _tipo_efetivo(ato, analisado, tipo_salvo):
    """Tipo da aba: o ``Lancamento.tipo`` gravado vence; senão a extração.

    ``ato.tipo`` é ``valor(tipo_sugerido) or tipo_resolvido`` — a sugestão
    crua do OCR vence e um ``R-5`` com ``tipo_sugerido=inicio_matricula``
    iria para o fim da sidebar, embora a importação grave ``registro``.
    Quem decide é ``resolver_tipo`` (explícito → rótulo R/Av → sugestão),
    a regra de ``importacao/ato_documento.py`` e de ``_tipos_efetivos``.

    Depois de salvo, é o banco que manda: o revisor pode trocar o tipo no
    formulário e gravar.
    """
    if tipo_salvo:
        return tipo_salvo
    tipo, _divergencia, _origem = resolver_tipo(
        ato.tipo_explicito, analisado, ato.tipo_sugerido,
    )
    return tipo


def _rotulo_da_aba(analisado, indice, tipo):
    """``R5``/``Av3``/``Abertura`` — o mesmo tipo efetivo que decide a ordem.

    ``inicio_matricula`` responde ANTES do ramo R/Av: um ``Av-1`` convertido
    em abertura continua sendo abertura (#370, review do PR #377).
    """
    if tipo == 'inicio_matricula':
        return 'Abertura'
    if analisado.reconhecido and not analisado.eh_matricula and analisado.numero:
        prefixo = _PREFIXO_DA_ABA.get(analisado.tipo)
        if prefixo:
            return f'{prefixo}{analisado.numero}'
    return f'Ato {indice + 1}'


def proximo_pendente(atos, depois_de=None):
    """Primeiro ato pendente depois do ``depois_de`` (índice), com volta ao início.

    ``None`` quando não resta nenhum. Sem ``depois_de``, o primeiro pendente.
    """
    pendentes = [ato for ato in atos if ato['estado'] == ESTADO_PENDENTE]
    if not pendentes:
        return None
    if depois_de is not None:
        posicoes = {ato['indice']: ato['posicao'] for ato in atos}
        a_partir = posicoes.get(depois_de)
        if a_partir is not None:
            for ato in pendentes:
                if ato['posicao'] > a_partir:
                    return ato
    return pendentes[0]
