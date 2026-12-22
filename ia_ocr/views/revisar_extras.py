"""Complementos da revisão por ato: importação da cadeia duplicada (#341).

A conclusão sem atos saiu deste módulo no MUST-FIX do review Codex da
#341: está em ``revisar_sem_atos`` (limite de 400 linhas), que importa
daqui só ``_url_documento``.
"""

import logging
import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from dominial.models import Documento, DocumentoDigital
from dominial.services.lancamento_duplicata_service import LancamentoDuplicataService

from .. import estados, importacao, revisao_ato, services, views
from .jobs import _contexto_job, _kwargs_job
from .resposta import _url_tela

logger = logging.getLogger(__name__)


class _DuplicataRecusada(Exception):
    """Interrompe a transação externa sem gravar importação parcial."""

    def __init__(self, mensagem=''):
        super().__init__(mensagem)
        self.mensagem = mensagem


class _AtoBloqueado(Exception):
    """Bloqueio de negócio do POST, ANTES de qualquer gravação/importação."""

    def __init__(self, mensagem):
        super().__init__(mensagem)
        self.mensagem = mensagem


def mostrar_duplicata(request, tis, imovel, documento, extracao, kwargs_job,
                       indice, duplicata_info):
    """Renderiza a confirmação e conserva o POST como rascunho do ato."""
    revisao_ato.guardar_rascunho(request, extracao, indice)
    dados = _dados_do_formulario(request.POST)
    return views.render(
        request, 'dominial/duplicata_importacao.html', {
            'tis': tis,
            'imovel': imovel,
            'documento': documento,
            'duplicata_info': LancamentoDuplicataService.obter_dados_duplicata_para_template(
                duplicata_info,
            ),
            'form_data': dados,
            'campos_preservados': _campos_preservados(request.POST),
            'extracao_id': extracao.pk,
            'url_importar_duplicata': reverse(
                'revisar_ato_duplicata_ocr', kwargs={**kwargs_job, 'indice': indice},
            ),
            'url_cancelar_duplicata': reverse(
                'revisar_ato_ocr', kwargs={**kwargs_job, 'indice': indice},
            ),
        },
    )


@login_required
@require_POST
def revisar_ato_duplicata_ocr(request, tis_id, imovel_id, documento_id, job_id,
                               indice):
    """Importa a cadeia duplicada e salva o ato como uma única operação."""
    tis, imovel, documento, job = _contexto_job(
        request, tis_id, imovel_id, documento_id, job_id,
    )
    kwargs_job = _kwargs_job(tis, imovel, documento, job)
    try:
        with transaction.atomic():
            DocumentoDigital.objects.select_for_update().get(pk=job.documento_digital_id)
            extracao = services._travar_extracao_revisao(job.extracao_vigente())
            if (request.POST.get('extracao_id') or '').strip() != str(extracao.pk):
                raise services.ExtracaoRecusada('extracao_nao_vigente')
            if extracao.ocr_job.status not in (estados.EXTRAIDO, estados.REVISADO):
                raise _DuplicataRecusada()
            ato = next(
                (item for item in revisao_ato.atos_da_revisao(extracao)
                 if item['indice'] == indice),
                None,
            )
            if ato and ato['estado'] == revisao_ato.ESTADO_IMPORTADO:
                raise _DuplicataRecusada('Este ato já foi salvo.')
            Documento.objects.select_for_update().get(pk=documento.pk)
            # Os MESMOS bloqueios do ``salvar_ato`` valem antes de importar:
            # a importação grava documentos e não pode rodar para um POST que
            # o salvamento recusaria depois (ex.: abertura sem data).
            bloqueios = revisao_ato.bloqueios_do_post(
                request.POST, extracao, indice,
                importacao._linhas_por_chave(extracao),
            )
            if bloqueios:
                raise _AtoBloqueado('\n'.join(bloqueios))
            resultado_importacao = (
                LancamentoDuplicataService.processar_importacao_duplicata(
                    request, documento, request.user,
                )
            )
            erros = resultado_importacao.get('erros') or ()
            if erros:
                raise _DuplicataRecusada('; '.join(erros))
            if not resultado_importacao.get('sucesso'):
                raise _DuplicataRecusada(
                    resultado_importacao.get('mensagem')
                    or resultado_importacao.get('erro') or '',
                )
            resultado = revisao_ato.salvar_ato(
                request, tis, imovel, documento, job, extracao, indice,
                apos_importacao=True,
            )
            if resultado.situacao == 'ja_salvo':
                raise _DuplicataRecusada(resultado.mensagem or 'Este ato já foi salvo.')
            if resultado.situacao != 'salvo':
                raise _DuplicataRecusada(resultado.mensagem)
    except services.ExtracaoRecusada:
        messages.warning(request, '⚠️ A extração deste documento mudou; recarregue a revisão.')
        return redirect(reverse('revisar_job_ocr', kwargs=kwargs_job))
    except _AtoBloqueado as erro:
        messages.error(request, erro.mensagem)
        return redirect(reverse('revisar_ato_ocr', kwargs={**kwargs_job, 'indice': indice}))
    except _DuplicataRecusada as erro:
        motivo = f' {erro.mensagem}' if erro.mensagem else ''
        messages.error(
            request,
            f'❌ Não foi possível importar a duplicata.{motivo} Nada foi gravado.',
        )
        return redirect(reverse('revisar_ato_ocr', kwargs={**kwargs_job, 'indice': indice}))
    except Exception:
        logger.exception('Erro ao importar duplicata da revisão (job=%s, ato=%s)', job.pk, indice)
        messages.error(request, '❌ Erro interno ao importar a duplicata. Nada foi gravado.')
        return redirect(reverse('revisar_ato_ocr', kwargs={**kwargs_job, 'indice': indice}))

    revisao_ato.limpar_rascunho(request, extracao, indice)
    messages.success(request, '✅ Cadeia duplicada importada e ato salvo como lançamento.')
    return redirect(reverse('revisar_job_ocr', kwargs=kwargs_job))


def _url_documento(tis, imovel, documento):
    """URL da tela do documento — mesma forma do módulo ``revisar``."""
    return reverse('documento_detalhado', kwargs={
        'tis_id': tis.pk, 'imovel_id': imovel.pk, 'documento_id': documento.pk,
    })


def reextrair_do_banner(job, kwargs_job):
    """Dados do POST "Extrair novamente" do banner da revisão.

    O botão reaproveita a rota ``extrair_campos_ocr`` (POST, com confirmação
    no JS) e vale só nos estados em que a revisão existe E o serviço aceita
    a reextração — nos demais o banner nem renderiza (a entrada da revisão
    redireciona), mas a guarda fica aqui também. Sem URL quando não pode.
    """
    pode = job.status in estados.STATUS_REEXTRAIR
    return {
        'pode_reextrair': pode,
        'url_reextrair': (
            reverse('extrair_campos_ocr', kwargs=kwargs_job) if pode else ''
        ),
    }


def _fora_da_revisao(request, tis, imovel, documento, job, kwargs_job):
    """Redirect de quem chega em job que não está em revisão; ``None`` se está."""
    if job.status in (estados.EXTRAIDO, estados.REVISADO):
        return None
    if job.status == estados.IMPORTADO:
        messages.info(request, 'A revisão desta extração já foi concluída.')
        return redirect(_url_documento(tis, imovel, documento))
    messages.info(request, 'Extraia os campos antes de revisá-los.')
    return redirect(_url_tela(kwargs_job))


def _destino_da_navegacao(bruto, atos):
    """Índice pedido em ``_ir_para`` se for de um ato da revisão; senão ``None``."""
    if bruto is None or not re.fullmatch(r'[0-9]{1,6}', bruto):
        return None
    pedido = int(bruto)
    return pedido if any(ato['indice'] == pedido for ato in atos) else None


def _ordem_do_ato_no_a3(extracao, indice):
    """O ``ordem`` (1-based) do ato no A3 — a chave de ``origens_por_ato``.

    Mesma leitura de ``atos_da_revisao._ordem_dos_atos``: sem ``ordem`` no
    ato, vale a posição (índice + 1).
    """
    payload = extracao.payload_servico or extracao.payload or {}
    atos = payload.get('acts') if isinstance(payload, dict) else None
    ato = atos[indice] if isinstance(atos, list) and indice < len(atos) else {}
    ordem = ato.get('ordem') if isinstance(ato, dict) else None
    return ordem if type(ordem) is int else indice + 1


def origens_adicionais_do_ato(extracao, ato):
    """As origens lidas do documento para ESTE ato, da 2ª em diante.

    O ``origens_por_ato`` da fase 3.5 traz TODAS as origens do ato; o A3 só
    modela a PRIMEIRA (linha 0 do formulário, pelo prefill), então aqui segue
    só o que ele não modela — e só para o ato de início de matrícula, casado
    pelo ``ordem_ato`` do envelope com o ``ordem`` do ato no A3. Os itens já
    chegam sanitizados na persistência, com ``None`` guardando a posição dos
    inválidos (a 1ª é a que o A3 modela — os placeholders são ignorados, sem
    deslocar as seguintes); fora do formato esperado (ou sem segunda origem),
    nada é entregue. Nunca cria CampoSugerido nem pendência: o JSON vai ao
    template para o JS montar as linhas do formulário manual.
    """
    if not ato.get('eh_inicio'):
        return []
    meta = (extracao.payload or {}).get('meta')
    entradas = meta.get('origens_por_ato') if isinstance(meta, dict) else None
    if not isinstance(entradas, list):
        return []
    ordem = _ordem_do_ato_no_a3(extracao, ato['indice'])
    entrada = next((
        item for item in entradas
        if isinstance(item, dict) and item.get('ordem_ato') == ordem
    ), None)
    origens = entrada.get('origens') if isinstance(entrada, dict) else None
    if not isinstance(origens, list) or len(origens) < 2:
        return []
    return [origem for origem in origens[1:] if isinstance(origem, dict)]


def origens_adicionais_do_contexto(extracao, ato, rascunho):
    """``origens_adicionais`` + a flag do aviso para o contexto ``revisao_ia``.

    O aviso ("origens adicionais lidas do documento") existe quando a
    EXTRAÇÃO traz mais de uma origem para este ato de início de matrícula —
    não quando um rascunho tem origens à mão num documento 3.4 (sem
    ``origens_por_ato``), que nada foi lido. Com rascunho as linhas do POST
    já estão na tela: as extras não voltam ao JSON/JS (duplicariam linha) e
    o aviso fica só pela flag.
    """
    extras = origens_adicionais_do_ato(extracao, ato)
    return {
        'origens_adicionais': [] if rascunho is not None else extras,
        'avisar_origens_adicionais': bool(extras),
    }


def _dados_do_formulario(post):
    """Formato histórico da tela de duplicata, preenchido pelo POST original."""
    simples = (
        'tipo_lancamento', 'numero_lancamento', 'numero_lancamento_simples',
        'data', 'observacoes', 'livro_documento', 'folha_documento', 'cartorio',
        'cartorio_nome', 'area', 'descricao', 'forma_transacao', 'titulo_transacao',
        'cartorio_transmissao', 'cartorio_transmissao_nome', 'livro_transacao',
        'folha_transacao', 'data_transacao',
    )
    listas = (
        'origem_completa', 'cartorio_origem', 'cartorio_origem_nome',
        'livro_origem', 'folha_origem', 'transmitente', 'transmitente_nome',
        'adquirente', 'adquirente_nome', 'fim_cadeia', 'tipo_fim_cadeia',
        'classificacao_fim_cadeia', 'sigla_patrimonio_publico',
        'info_adicional_fim_cadeia', 'especificacao_fim_cadeia',
    )
    dados = {nome: post.get(nome) for nome in simples}
    dados.update({nome: post.getlist(f'{nome}[]') for nome in listas})
    return dados


def _campos_preservados(post):
    """Pares nome/valor do POST para a confirmação, sem seus próprios campos.

    O ``cartorio_origem[]`` vazio é resolvido pelo MESMO fallback de nome da
    duplicata antes de virar hidden: assim o segundo POST chega com o ID (o
    salvamento manual não aceita cartório de origem só por nome) sem perder
    o nome original, que segue preservado.
    """
    excluidos = {
        'csrfmiddlewaretoken', 'extracao_id', 'documento_origem_id',
        'documentos_importaveis[]',
    }
    nomes = post.getlist('cartorio_origem_nome[]')
    campos = []
    for nome, valores in post.lists():
        if nome in excluidos:
            continue
        if nome == 'cartorio_origem[]':
            valores = [
                LancamentoDuplicataService._resolver_cartorio_origem(
                    valor, nomes[i] if i < len(nomes) else None,
                ) or ''
                for i, valor in enumerate(valores)
            ]
        campos.extend((nome, valor) for valor in valores)
    return campos
