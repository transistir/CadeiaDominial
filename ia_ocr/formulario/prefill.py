"""``input_do_campo`` e ``prefill_do_ato``: o contrato do formulário.

``prefill_do_ato`` é o que a revisão consome por ato (``views/revisar``);
``input_do_campo`` é o mapa chave-da-linha → input, compartilhado pelas
evidências de origem e de partes.
"""

from dominial.models import Cartorios, Pessoas

from .. import importacao, vocabulario
from ..classe_pendencia import eh_bloqueante
from .areas import _area_em_outra_unidade, area_para_input
from ..destinos import _normalizar
from .erros import AtoInexistente
from .forma_transacao import (
    MOTIVO_FORMA_TITULO_REINTERPRETADOS,
    ROTULO_FORMA_E_TITULO,
    TEXTO_FORMA_TITULO_REINTERPRETADOS,
    _data_transacao_do_instrumento,
    _forma_e_titulo,
)
from .maiusculas import frase
from .numeros import _numero_composto, _numero_simples
from ..revisao import _montar_dados
from ..rotulos import analisar_rotulo
from .texto import _como_texto, _evidencia, _nomes, data_do_raw

# Chave da linha (o padrão de ``destinos.DESTINOS``, índices como ``*``) →
# nome do input do formulário que a recebe. Fonte ÚNICA: o prefill escreve o
# valor no input e a evidência anexa o trecho ao MESMO input.
#
# Exceções resolvidas por ``input_do_campo``: a forma da AVERBAÇÃO vai para
# ``forma_averbacao`` (o serviço lê o nome conforme o tipo) e o nome da parte
# segue o papel. Os inputs de lista aparecem sem o ``[]``.
CHAVE_PARA_INPUT = {
    '/document/livro': 'livro_documento',
    '/document/folha': 'folha_documento',
    '/acts/*/tipo_sugerido': 'tipo_lancamento',
    '/acts/*/rotulo': 'numero_lancamento_simples',
    '/acts/*/numero_lancamento': 'numero_lancamento_simples',
    '/acts/*/data': 'data',
    '/acts/*/area': 'area',
    '/acts/*/descricao': 'descricao',
    '/acts/*/forma': 'forma_transacao',
    '/acts/*/titulo': 'titulo_transacao',
    '/acts/*/cartorio_transmissao': 'cartorio_transmissao_nome',
    '/acts/*/livro_transacao': 'livro_transacao',
    '/acts/*/folha_transacao': 'folha_transacao',
    '/acts/*/data_transacao': 'data_transacao',
    '/acts/*/origem/tipo_documento': 'tipo_origem',
    '/acts/*/origem/numero': 'numero_origem',
    '/acts/*/origem/cartorio': 'cartorio_origem_nome',
    '/acts/*/origem/livro': 'livro_origem',
    '/acts/*/origem/folha': 'folha_origem',
    '/acts/*/partes/*/nome': '{papel}_nome',
}

INPUT_FORMA_DA_AVERBACAO = 'forma_averbacao'

# O fallback do ``raw`` é visível: a tela ativa lê o grupo informativo do
# banner a partir de ``prefill['pendencias']``, então cada campo que caiu no
# texto lido sai com a sua própria pendência informativa. Nunca
# ``revisao_pendente`` aqui: aquela classe é BLOQUEANTE e o grupo bloqueante
# promete o que o próximo salvar recusaria.
MOTIVO_TEXTO_DO_RAW = 'texto_sugerido_do_raw'
TEXTO_TEXTO_DO_RAW = (
    'valor vem do texto lido no documento; confira antes de salvar'
)
ROTULO_DA_DESCRICAO = 'Descrição'
ROTULO_DO_TITULO = 'Título'

# Vocabulário pinado (#372): o casamento aproximado não é silencioso.
MOTIVO_FORMA_DO_VOCABULARIO = 'forma_ajustada_vocabulario'
ROTULO_DA_FORMA = 'Forma'
TEXTO_FORMA_DO_VOCABULARIO = (
    "Forma lida '{lido}' casou por aproximação com '{canonica}' do "
    "vocabulário congelado; confira o valor antes de salvar."
)


def forma_do_vocabulario(forma):
    """``(valor, pendência)`` da forma; sem casamento, mantém o valor do A3.

    O dicionário é a cópia pinada do artefato do ocr-service (``vocabulario``)
    — nada de produção em runtime. Casar exato ou normalizado troca o valor
    sem aviso (é o mesmo nome canônico). O casamento aproximado (``fuzzy``)
    troca o valor E deixa uma pendência informativa, para o revisor ver que
    houve ajuste. Empate, baixa confiança ou valor vazio devolvem a forma
    original intacta: o vocabulário nunca inventa valor.

    Fail-open: se o JSON pinado não conferir (``VocabularioInvalido``), a
    tela continua com o valor do A3 — o loader segue estrito, mas o prefill
    não derruba a revisão.
    """
    try:
        casamento = vocabulario.casar(vocabulario.CAMPO_FORMA, forma)
    except vocabulario.VocabularioInvalido:
        return forma, None
    if not casamento.casa:
        return forma, None
    if casamento.metodo != vocabulario.FUZZY:
        return casamento.valor, None
    return casamento.valor, {
        'motivo': MOTIVO_FORMA_DO_VOCABULARIO,
        'rotulo': ROTULO_DA_FORMA,
        'texto': TEXTO_FORMA_DO_VOCABULARIO.format(
            lido=forma, canonica=casamento.valor,
        ),
        'bloqueante': eh_bloqueante(MOTIVO_FORMA_DO_VOCABULARIO),
    }


def input_do_campo(chave, tipo=None, papel=None):
    """Nome do input que recebe a linha ``chave``, ou ``None`` sem input.

    ``chave`` é o ponteiro concreto (``/acts/0/data``) ou o padrão
    (``/acts/*/data``). ``tipo`` (código do tipo do ato) desvia a forma da
    averbação; ``papel`` completa o nome da parte.
    """
    padrao = _normalizar(chave)
    if padrao == '/acts/*/forma' and tipo == 'averbacao':
        return INPUT_FORMA_DA_AVERBACAO
    nome = CHAVE_PARA_INPUT.get(padrao)
    return nome.format(papel=papel) if nome is not None else None


def _texto_com_raw(linhas, chave, valor):
    """``(texto_do_input, veio_do_raw)``: canônico do A3 ou sugestão.

    Só para campos de texto (forma/título/descrição). ``valor`` já vem de
    ``valor_final``/``normalized`` (``ato.forma``/``ato.titulo``/
    ``ato.descricao``); sem canônico (nulo ou vazio) e sem decisão humana,
    o ``raw`` (strip) preenche o input para o revisor decidir — a leitura
    do serviço nunca é descartada em silêncio. É só sugestão de tela: o
    prefill não grava ``valor_final``, a importação continua lendo só
    ``_valor_efetivo`` e o chamador acrescenta a pendência informativa que
    a tela ativa mostra (``MOTIVO_TEXTO_DO_RAW``). Linha descartada — ou já
    editada para vazio pelo revisor — não volta ao ``raw`` (mesmo guard do
    fallback da data).
    """
    if valor is not None and not (
        isinstance(valor, str) and not valor.strip()
    ):
        return valor, False
    campo = linhas.get(chave)
    if (
        campo is None
        or campo.status_revisao == 'descartado'
        or campo.valor_final is not None
    ):
        return valor, False
    raw = campo.raw
    if isinstance(raw, str) and raw.strip():
        return raw.strip(), True
    return valor, False


def _pendencia_do_texto_do_raw(rotulo):
    return {
        'motivo': MOTIVO_TEXTO_DO_RAW,
        'rotulo': rotulo,
        'texto': TEXTO_TEXTO_DO_RAW,
        'bloqueante': eh_bloqueante(MOTIVO_TEXTO_DO_RAW),
    }


def prefill_do_ato(extracao, indice, documento, *, documentos_queryset=None):
    """O que o formulário de lançamento recebe para o ato ``indice``.

    ``extracao`` é a extração da revisão (em qualquer estado), ``indice`` o
    ``N`` de ``/acts/N`` e ``documento`` o ``Documento`` que recebe o
    lançamento. ``documentos_queryset`` limita a busca de documentos de
    origem ao escopo permitido ao revisor; sem ele, nenhum cadastro de origem
    é consultado. Só lê o banco. Levanta ``AtoInexistente`` quando o índice
    não é de um ato incluído (descartado inclusive).

    Devolve ``{form_data, origens_separadas, transmitentes, adquirentes,
    evidencias, pendencias}`` (ver o docstring do módulo).
    """
    # Importação tardia: ``dominial.views`` já importa ``ia_ocr`` e
    # ``ia_ocr.views`` deve consumir este módulo (fase 2) — no topo, ciclo.
    from dominial.views.lancamento_views import _flags_livro_folha_definidos

    indice = int(indice)
    chave = f'/acts/{indice}'
    dados = _montar_dados(extracao)
    ato = next((item for item in dados.atos if item.chave == chave), None)
    if ato is None:
        raise AtoInexistente(chave)
    linhas = importacao._linhas_por_chave(extracao)

    # Tipo: a MESMA resolução da gravação (escolha explícita > rótulo >
    # sugestão). O formulário recebe o número composto calculado abaixo pelo
    # mesmo gerador usado no POST manual.
    rotulo = analisar_rotulo(importacao._rotulo_efetivo(chave, linhas))
    tipo, _composto, _avisos = importacao._resolver_tipo_e_numero(
        ato, rotulo, documento,
    )
    tipo_codigo = tipo.tipo if tipo is not None else None

    ids_pessoas = {
        parte.pessoa_id for parte in ato.partes if parte.pessoa_id is not None
    }
    ids_cartorios = {
        cartorio_id for cartorio_id in (
            ato.cartorio_transmissao_id,
            (ato.origem or {}).get('cartorio_id'),
        ) if cartorio_id is not None
    }
    nomes_pessoas = _nomes(Pessoas, ids_pessoas)
    nomes_cartorios = _nomes(Cartorios, ids_cartorios)

    form_data = {}
    evidencias = {}
    sugestoes_do_raw = []

    def colocar(chave_da_linha, valor, chave_da_evidencia=None):
        """Escreve ``valor`` no input da linha e anexa a evidência dela."""
        texto = _como_texto(valor)
        if texto is None:
            return
        nome = input_do_campo(chave_da_linha, tipo_codigo)
        form_data[nome] = texto
        evidencia = _evidencia(
            linhas, chave_da_evidencia or chave_da_linha,
        )
        if evidencia is not None:
            evidencias[nome] = evidencia

    def colocar_texto(chave_da_linha, valor, rotulo, normalizar=None):
        """Input de texto com o fallback do ``raw`` MARCADO para a tela.

        ``normalizar`` é a apresentação do input (homologação: ``frase`` na
        forma/título), aplicada ao que vai ao input — canônico ou ``raw``;
        o que a evidência e as pendências descrevem segue sendo o valor lido.
        """
        texto, veio_do_raw = _texto_com_raw(linhas, chave_da_linha, valor)
        if normalizar is not None:
            texto = normalizar(texto)
        colocar(chave_da_linha, texto)
        if veio_do_raw:
            sugestoes_do_raw.append(_pendencia_do_texto_do_raw(rotulo))

    # Livro/folha do documento: só quando ele ainda não os tem — o
    # formulário trava o que já está definido (#218).
    flags = _flags_livro_folha_definidos(documento)
    if not flags['doc_livro_definido']:
        colocar('/document/livro', dados.documento.livro)
    if not flags['doc_folha_definida']:
        colocar('/document/folha', dados.documento.folha)

    colocar(f'{chave}/tipo_sugerido', str(tipo.pk) if tipo is not None else None)
    chave_do_numero, numero = _numero_simples(chave, rotulo, ato)
    colocar(chave_do_numero, numero)
    composto = _numero_composto(tipo, numero, documento)
    if composto is not None:
        form_data['numero_lancamento'] = composto
    # O A3 pode trazer ``normalized: null`` com ``raw`` numérico: o ``raw``
    # só vira data quando casa 100% com um formato determinístico (nada é
    # inventado). Texto ambíguo/por extenso fica sem data.
    data = ato.data
    if data is None:
        # Linha descartada na revisão não volta a decidir: ``_montar_dados``
        # já a excluiu, então o fallback do ``raw`` também precisa respeitar
        # o ``status_revisao`` (nada de ressuscitar o valor descartado).
        campo_data = linhas.get(f'{chave}/data')
        if campo_data is not None and campo_data.status_revisao != 'descartado':
            data = data_do_raw(campo_data.raw)
    colocar(f'{chave}/data', data)
    # M3: área em m²/alqueires/ares não entra no input em hectares.
    area_em_outra_unidade = _area_em_outra_unidade(extracao, indice, linhas, chave)
    if area_em_outra_unidade is None:
        # #396: sempre 4 casas — `74.675` seria lido como ambíguo.
        colocar(f'{chave}/area', area_para_input(ato.area))
    colocar_texto(f'{chave}/descricao', ato.descricao, ROTULO_DA_DESCRICAO)
    (
        forma_lida, titulo_lido, instrumento, houve_swap, chave_do_instrumento,
    ) = _forma_e_titulo(ato.forma, ato.titulo)
    forma, aviso_da_forma = forma_do_vocabulario(forma_lida)
    if houve_swap:
        # Mesma apresentação do input: caixa mista no que vai aos campos —
        # a pendência e a data do instrumento seguem no valor original.
        colocar(f'{chave}/forma', frase(forma), f'{chave}/titulo')
        colocar(f'{chave}/titulo', frase(titulo_lido), f'{chave}/forma')
    else:
        # Sem canônico, o ``raw`` é só a sugestão do input: swap, vocabulário
        # e data do instrumento seguem lendo o canônico do A3. Caixa mista na
        # apresentação (só conversa com valor inteiro em maiúsculas).
        colocar_texto(f'{chave}/forma', forma, ROTULO_DA_FORMA, normalizar=frase)
        colocar_texto(
            f'{chave}/titulo', titulo_lido, ROTULO_DO_TITULO, normalizar=frase,
        )

    id_transmissao, nome_transmissao = _cartorio(
        ato.cartorio_transmissao_id, ato.cartorio_transmissao_nome,
        nomes_cartorios,
    )
    if id_transmissao:
        form_data['cartorio_transmissao'] = id_transmissao
    colocar(f'{chave}/cartorio_transmissao', nome_transmissao)
    colocar(f'{chave}/livro_transacao', ato.livro_transacao)
    colocar(f'{chave}/folha_transacao', ato.folha_transacao)
    data_transacao, pendencia_data, data_derivada = (
        _data_transacao_do_instrumento(instrumento, ato.data_transacao)
    )
    # A evidência acompanha o input que DEU ORIGEM ao valor: quando a data
    # vem do instrumento, é a evidência de forma/título, não a do
    # ``data_transacao`` do A3 que foi substituído.
    evidencia_da_data = (
        f'{chave}/{chave_do_instrumento}'
        if data_derivada and chave_do_instrumento else None
    )
    colocar(f'{chave}/data_transacao', data_transacao, evidencia_da_data)

    origens_separadas = _origens_separadas(
        ato, linhas, nomes_cartorios, evidencias, documentos_queryset,
    )
    transmitentes, adquirentes = _partes(ato, linhas, nomes_pessoas, evidencias)

    pendencias = _lidos_sem_campo(extracao, indice, ato)
    if area_em_outra_unidade is not None:
        # Antes dos avisos informativos: é a única que pede decisão.
        pendencias.insert(0, area_em_outra_unidade)
    if aviso_da_forma is not None:
        pendencias.append(aviso_da_forma)
    if houve_swap:
        pendencias.append({
            'motivo': MOTIVO_FORMA_TITULO_REINTERPRETADOS,
            'rotulo': ROTULO_FORMA_E_TITULO,
            'texto': TEXTO_FORMA_TITULO_REINTERPRETADOS.format(
                instrumento=titulo_lido, natureza=forma,
            ),
            'bloqueante': eh_bloqueante(MOTIVO_FORMA_TITULO_REINTERPRETADOS),
        })
    if pendencia_data is not None:
        pendencias.append(pendencia_data)
    # Um item por campo que caiu no texto lido, sem repetir a identidade
    # (motivo, rótulo) que já esteja na lista — o banner deduplica pelo par,
    # mas a tela não pode receber a mesma sugestão duas vezes.
    identidades = {
        (item['motivo'], item.get('rotulo')) for item in pendencias
    }
    for sugestao in sugestoes_do_raw:
        identidade = (sugestao['motivo'], sugestao['rotulo'])
        if identidade not in identidades:
            identidades.add(identidade)
            pendencias.append(sugestao)

    return {
        'form_data': form_data,
        'origens_separadas': origens_separadas,
        'transmitentes': transmitentes,
        'adquirentes': adquirentes,
        'evidencias': evidencias,
        'pendencias': pendencias,
    }


# Ciclo: ``origens``/``partes`` chamam ``input_do_campo`` (definido acima) e
# ``prefill_do_ato`` usa as funções deles. O import no FIM do módulo quebra
# o ciclo sem tocar nos corpos — e o ``__init__`` importa ``prefill`` antes
# de ``origens``/``partes``.
from .origens import _cartorio, _lidos_sem_campo, _origens_separadas  # noqa: E402
from .partes import _partes  # noqa: E402
