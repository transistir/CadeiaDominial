"""Casamento da reextração (P7 do RT §10.3): ato já salvo não duplica.

Depois de uma reextração, os vínculos ``ImportacaoIA`` dos lançamentos
salvos apontam para as chaves da extração ANTIGA — os mesmos atos lidos de
novo na extração vigente voltavam a parecer ``pendente`` e o revisor podia
salvar um SEGUNDO lançamento. Regras do RT (§10.3, P7):

1. mesmo tipo efetivo (o do ``Lancamento`` gravado) e mesmo número
   normalizado, quando o ato da extração vigente tem número;
2. sem número (averbação de transcrição): mesmo tipo efetivo e mesma
   posição entre os atos daquele tipo na extração;
3. empate (dois candidatos, ou dois atos reclamando o mesmo lançamento):
   NÃO casa automático — o ato segue pendente com aviso de que pode já
   estar salvo e o salvar recusa ``ja_salvo`` sem gravar nada. Nunca cria
   duplicata em silêncio.

Só lê o banco: o casamento não grava vínculo novo (sem campo/coluna nova).
O lado salvo sempre tem número (``numero_lancamento`` é obrigatório no
lançamento); o "sem número" da regra 2 é o lado da extração vigente. O
casamento é 1:1 — um lançamento salvo não importa dois atos novos.
"""

from collections import defaultdict

from .. import importacao, revisao
from ..models import ExtracaoSugerida
from ..rotulos import analisar_rotulo, normalizar_numero_lancamento, resolver_tipo

MENSAGEM_PODE_JA_SALVO = (
    'Este ato pode já estar salvo como lançamento de uma extração anterior '
    'deste documento. Nada foi gravado; confira os lançamentos existentes '
    'antes de prosseguir.'
)


def casar_com_anteriores(extracao, vinculos, lancamentos, atos_em_ordem):
    """Casa os atos da extração vigente com lançamentos de extrações anteriores.

    ``vinculos`` são TODOS os vínculos de ``Lancamento`` do job
    (``(chave, extracao_id, lancamento_id)``) com campo e lançamento vivos;
    ``lancamentos`` mapeia ``id → (tipo__tipo, numero_lancamento)`` e
    ``atos_em_ordem`` traz os atos da vigente no A3 como
    ``(indice, tipo, numero, tem_vinculo_direto)`` — o vínculo DIRETO da
    extração vigente vence e o ato nem entra no casamento.

    Devolve ``(casados, avisos)``: ``casados`` mapeia ``indice →
    lancamento_id`` do casamento 1:1; ``avisos`` mapeia ``indice → aviso``
    dos atos que têm candidato mas ficaram SEM casamento único (regra 3).
    Sem vínculos de extrações anteriores, nada é consultado além do que o
    chamador já leu.
    """
    anteriores = defaultdict(list)
    for chave, extracao_id, lancamento_id in vinculos:
        if extracao_id != extracao.pk:
            anteriores[extracao_id].append((chave, lancamento_id))
    if not anteriores:
        return {}, {}

    candidatos = []
    for extracao_id, pares in anteriores.items():
        anterior = ExtracaoSugerida.objects.filter(pk=extracao_id).first()
        if anterior is None:
            continue
        salvos = {
            int(chave.rsplit('/', 1)[1]): lancamento_id
            for chave, lancamento_id in pares
        }
        candidatos.extend(_candidatos_da_extracao(anterior, salvos, lancamentos))
    if not candidatos:
        return {}, {}

    ordinais = _ordinais(atos_em_ordem)
    candidatos_por_ato = {}
    reclamados = defaultdict(set)
    for indice, tipo, numero, direto in atos_em_ordem:
        if direto:
            continue
        achados = set(_candidatos_do_ato(
            candidatos, tipo, numero, ordinais.get((tipo, indice)),
        ))
        if not achados:
            continue
        candidatos_por_ato[indice] = achados
        for lancamento_id in achados:
            reclamados[lancamento_id].add(indice)

    casados = {}
    avisos = {}
    for indice, achados in candidatos_por_ato.items():
        if len(achados) == 1:
            lancamento_id = next(iter(achados))
            if len(reclamados[lancamento_id]) == 1:
                casados[indice] = lancamento_id
                continue
        # Regra 3: o ato ou o lançamento tem mais de uma reivindicação.
        avisos[indice] = MENSAGEM_PODE_JA_SALVO
    return casados, avisos


def _candidatos_do_ato(candidatos, tipo, numero, ordinal):
    """Lançamentos salvos que casam com o ato da vigente, pela regra 1 ou 2.

    Com número, vale a regra 1 (tipo + número normalizado); sem número do
    lado da extração, a regra 2 (tipo + posição entre os atos daquele tipo).
    """
    return [
        lancamento_id
        for tipo_salvo, numero_salvo, ordinal_salvo, lancamento_id in candidatos
        if tipo_salvo == tipo
        and (
            (numero is not None and numero_salvo == numero)
            or (numero is None and ordinal_salvo == ordinal)
        )
    ]


def _ordinais(atos_em_ordem):
    """Posição de cada ato entre os atos do MESMO tipo, na ordem do A3."""
    contagem = defaultdict(int)
    ordinais = {}
    for indice, tipo, _numero, _direto in atos_em_ordem:
        contagem[tipo] += 1
        ordinais[(tipo, indice)] = contagem[tipo]
    return ordinais


def _atos_raiz_em_ordem(anterior, linhas):
    """Raízes de ato na ordem A3, inclusive as descartadas."""
    payload = anterior.payload_servico or anterior.payload
    atos_payload = payload.get('acts') or []

    def ordem(campo):
        indice = int(campo.chave.rsplit('/', 1)[1])
        metadados = atos_payload[indice] if indice < len(atos_payload) else {}
        return (metadados.get('ordem', indice + 1), indice)

    return sorted(
        (campo for campo in linhas.values() if campo.tipo_valor == 'ato'),
        key=ordem,
    )


def _candidatos_da_extracao(anterior, salvos, lancamentos):
    """``(tipo, número normalizado, ordinal, lancamento_id)`` de cada ato
    salvo da extração ``anterior``.

    Percorre todos os atos raiz, inclusive os descartados, na ordem do A3.
    O tipo é o do ``Lancamento`` gravado (o revisor pode ter mudado o tipo
    no formulário); para os demais, é o tipo resolvido pela extração. A
    posição vale entre os atos DAQUELE tipo na extração dela, na mesma régua
    do lado da vigente, então a regra 2 sobrevive à reordenação entre as duas.
    """
    dados = revisao._montar_dados(anterior)
    linhas = importacao._linhas_por_chave(anterior)
    por_chave = {ato.chave: ato for ato in dados.atos}
    descartados = {
        campo.chave for campo in linhas.values()
        if campo.tipo_valor == 'ato' and campo.status_revisao == 'descartado'
    }
    resolucoes = revisao.resolucoes_de_tipo(anterior) if descartados else {}
    ordinais = {}
    contagem = defaultdict(int)
    for linha in _atos_raiz_em_ordem(anterior, linhas):
        chave = linha.chave
        indice = int(chave.rsplit('/', 1)[1])
        lancamento_id = salvos.get(indice)
        if chave in descartados:
            tipo = resolucoes.get(chave, (None, None))[0]
        elif lancamento_id is not None:
            tipo = (lancamentos.get(lancamento_id) or (None, None))[0]
        else:
            ato = por_chave[chave]
            analisado = analisar_rotulo(
                (revisao.rotulo_efetivo(chave, linhas) or '').strip(),
            )
            tipo, _divergencia, _origem = resolver_tipo(
                ato.tipo_explicito, analisado, ato.tipo_sugerido,
            )
        contagem[tipo] += 1
        if lancamento_id is not None:
            ordinais[indice] = contagem[tipo]
    candidatos = []
    for indice, lancamento_id in salvos.items():
        informacoes = lancamentos.get(lancamento_id)
        if informacoes is None:
            continue
        tipo, numero = informacoes
        candidatos.append((
            tipo,
            normalizar_numero_lancamento(numero),
            ordinais.get(indice),
            lancamento_id,
        ))
    return candidatos
