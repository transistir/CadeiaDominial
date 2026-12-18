from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse, Http404
from django.utils.text import slugify
from ..models import Imovel, TIs, Documento, Lancamento, Cartorios, DocumentoTipo
from ..utils import normalizar_texto_opcional
from ..managers import documentos_for_user, usuario_tem_ti_inteira
from ..utils.mensagens_erro import ERRO_INTERNO
from ..utils.segregacao_utils import require_imovel_atribuido, MENSAGEM_TI_SEM_ACESSO
from ..utils.ordenacao_cadeia import chave_ordem_serializada
from ..services import HierarquiaService
from ..services.hierarquia_arvore_service import HierarquiaArvoreService
from ..services.cache_service import CacheService
from ..services.cadeia_dominial_tabela_service import CadeiaDominialTabelaService
from ..services.keyword_alerta_service import buscar_keyword
from ..services.exportacao_excel_service import (
    ULTIMA_COLUNA,
    ajustar_larguras_colunas,
    configurar_impressao,
    criar_estilos,
    criar_nome_aba_imovel,
    escrever_celula_segura,
    renderizar_planilha_imovel,
)
import json
import logging
import os
from datetime import date

from django.conf import settings
from django.template.loader import render_to_string
from openpyxl import Workbook
from weasyprint import HTML

logger = logging.getLogger(__name__)


def _buscar_keyword_prioritaria(lancamentos):
    keyword_doc = None
    for lancamento in lancamentos:
        observacoes = (
            lancamento.get('observacoes', '')
            if isinstance(lancamento, dict)
            else lancamento.observacoes
        )
        keyword = buscar_keyword(observacoes)
        if keyword and (
            keyword_doc is None
            or keyword['priority'] < keyword_doc['priority']
        ):
            keyword_doc = keyword
    return keyword_doc


@login_required
def cadeia_dominial(request, tis_id, imovel_id):
    # Otimização: usar select_related para reduzir queries
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Obter documentos seguindo a hierarquia correta (tronco principal)
    tronco_principal = HierarquiaService.obter_tronco_principal(
        imovel,
        user=request.user,
    )
    documentos = list(tronco_principal)  # Usar a ordem do tronco principal
    
    tem_documentos = len(documentos) > 0
    tem_apenas_matricula = len(documentos) == 1 and documentos[0].tipo.tipo == 'matricula' if tem_documentos else False
    
    # Otimização: usar exists() em vez de count() para verificar lançamentos
    tem_lancamentos = Lancamento.objects.filter(documento__imovel=imovel).exists() if tem_documentos else False
    mostrar_lancamentos = request.GET.get('lancamentos') == 'true'

    # Refatoração: delegar identificação de troncos para o service
    troncos_secundarios = []
    if tem_documentos:
        troncos_secundarios = HierarquiaService.obter_troncos_secundarios(
            imovel,
            user=request.user,
        )

    context = {
        'tis': tis,
        'imovel': imovel,
        'documentos': documentos,
        'tem_apenas_matricula': tem_apenas_matricula,
        'tem_lancamentos': tem_lancamentos,
        'mostrar_lancamentos': mostrar_lancamentos,
        'tronco_principal': tronco_principal,
        'troncos_secundarios': troncos_secundarios,
    }

    if mostrar_lancamentos:
        return render(request, 'dominial/cadeia_dominial.html', context)
    else:
        return render(request, 'dominial/cadeia_dominial_arvore.html', context)

@login_required
@require_imovel_atribuido
def cadeia_dominial_arvore(request, tis_id, imovel_id):
    """Retorna os dados da cadeia dominial em formato de árvore para o diagrama"""
    try:
        tis = get_object_or_404(TIs, id=tis_id)
        imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
        # Delegar a construção da árvore para um service/utilitário
        # criar_documentos_automaticos=False: não criar documentos fantasma ao
        # carregar a árvore (estanca a geração de ramos espúrios).
        arvore = HierarquiaArvoreService.construir_arvore_cadeia_dominial(
            imovel,
            criar_documentos_automaticos=False,
            documentos_queryset=documentos_for_user(request.user),
        )

        # Expor no JSON consumido pelo D3 a keyword de maior prioridade de
        # cada documento.
        documentos_por_id = {
            documento.id: documento
            for documento in documentos_for_user(request.user).filter(
                id__in=[
                    documento['id']
                    for documento in arvore.get('documentos', [])
                    if not documento.get('is_fim_cadeia')
                ]
            ).prefetch_related('lancamentos')
        }
        for documento_node in arvore.get('documentos', []):
            documento = documentos_por_id.get(documento_node['id'])
            documento_node['keyword_encontrada'] = (
                _buscar_keyword_prioritaria(documento.lancamentos.all())
                if documento
                else None
            )
        
        # Adicionar headers para evitar cache
        response = JsonResponse(arvore, safe=False)
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response
    except Exception:
        logger.exception('Erro ao gerar árvore dominial tis=%s imovel=%s', tis_id, imovel_id)
        return JsonResponse({'error': ERRO_INTERNO}, status=500)

@login_required
def tronco_principal(request, tis_id, imovel_id):
    """Exibe o tronco principal da cadeia dominial em formato de tabela.

    ``?escolhas={"<documento>":"documento:<origem>"}`` distingue homônimos.
    O valor legado ``"M123"`` continua válido quando houver uma única origem
    contextual com esse código.
    """
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Obter escolhas de origem da URL (se houver)
    escolhas_origem = None
    escolhas_param = request.GET.get('escolhas')
    if escolhas_param is not None:
        try:
            escolhas_decodificadas = json.loads(escolhas_param)
            if (
                isinstance(escolhas_decodificadas, dict)
                and all(
                    isinstance(chave, str) and isinstance(valor, str)
                    for chave, valor in escolhas_decodificadas.items()
                )
            ):
                escolhas_origem = escolhas_decodificadas
            else:
                escolhas_origem = {}
        except json.JSONDecodeError:
            escolhas_origem = {}
    
    # Obter cadeia em formato de tabela. O método completo combina as escolhas
    # persistidas na sessão com o override opcional recebido pela URL.
    service = CadeiaDominialTabelaService(user=request.user)
    result = service.get_cadeia_dominial_tabela(
        tis_id,
        imovel_id,
        request.session,
        escolhas_origem,
    )
    cadeia = result.get('cadeia', [])
    
    # Verificar se há lançamentos
    tem_lancamentos = False
    if cadeia:
        tem_lancamentos = any(len(item['lancamentos']) > 0 for item in cadeia)
    
    context = {
        'tis': tis,
        'imovel': imovel,
        'cadeia': cadeia,
        'tem_lancamentos': tem_lancamentos,
        'tipo_visualizacao': 'tabela',
    }
    
    return render(request, 'dominial/cadeia_dominial_tabela.html', context)

@login_required
def cadeia_dominial_dados(request, tis_id, imovel_id):
    """Retorna os dados da cadeia dominial em formato JSON para o diagrama de árvore"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Obter documentos seguindo a hierarquia correta (tronco principal)
    tronco_principal = HierarquiaService.obter_tronco_principal(
        imovel,
        user=request.user,
    )
    documentos = list(tronco_principal)  # Usar a ordem do tronco principal
    
    # Estrutura para o diagrama de árvore
    tree_data = {
        'name': f'Imóvel: {imovel.matricula}',
        'children': []
    }
    
    for idx, documento in enumerate(documentos):
        is_primeiro = idx == 0
        doc_node = {
            'name': f'{documento.tipo.get_tipo_display()}: {documento.numero}',
            'data': {
                'tipo': 'documento',
                'id': documento.id,
                'numero': documento.numero,
                'data': documento.data_exibicao.strftime('%d/%m/%Y') if is_primeiro else None,
                'label_data': 'Análise iniciada em:' if is_primeiro else '',
                'cartorio': documento.cartorio.nome,
                'livro': documento.livro,
                'folha': documento.folha,
                'origem': normalizar_texto_opcional(documento.origem, ''),
                'tipo_documento': documento.tipo.tipo,  # Adicionar tipo do documento
                'classificacao_fim_cadeia': documento.classificacao_fim_cadeia,
                'sigla_patrimonio_publico': documento.sigla_patrimonio_publico,  # Adicionar classificação de fim de cadeia
                'sigla_patrimonio_publico': documento.sigla_patrimonio_publico  # Adicionar sigla do patrimônio público
            },
            'children': []
        }
        
        # Adicionar lançamentos como filhos do documento
        # Otimização: usar a lista já pré-carregada
        lancamentos = list(documento.lancamentos.all())
        lancamentos.sort(key=lambda x: x.id)  # Ordenar por ID
        
        for lancamento in lancamentos:
            lanc_node = {
                'name': f'{lancamento.tipo.get_tipo_display()}: {lancamento.data.strftime("%d/%m/%Y")}',
                'data': {
                    'tipo': 'lancamento',
                    'id': lancamento.id,
                    'tipo_lancamento': lancamento.tipo.tipo,
                    'data': lancamento.data.strftime('%d/%m/%Y'),
                    'eh_inicio_matricula': lancamento.eh_inicio_matricula,
                    'forma': normalizar_texto_opcional(lancamento.forma, ''),
                    'descricao': normalizar_texto_opcional(lancamento.descricao, ''),
                    'titulo': normalizar_texto_opcional(lancamento.titulo, ''),
                    'observacoes': normalizar_texto_opcional(lancamento.observacoes, ''),
                    'numero_lancamento': normalizar_texto_opcional(lancamento.numero_lancamento, ''),
                    'livro_transacao': normalizar_texto_opcional(lancamento.livro_transacao, ''),
                    'folha_transacao': normalizar_texto_opcional(lancamento.folha_transacao, '')
                }
            }
            doc_node['children'].append(lanc_node)
        
        tree_data['children'].append(doc_node)
    
    return JsonResponse(tree_data, safe=False)

@login_required
@require_imovel_atribuido
def cadeia_dominial_tabela(request, tis_id, imovel_id):
    """
    View para visualização de tabela da cadeia dominial
    """
    # NOVO: processar escolha de origem
    origem_escolhida = request.GET.get('origem')
    documento_id = request.GET.get('documento_id')
    if origem_escolhida and documento_id:
        get_object_or_404(
            documentos_for_user(request.user),
            id=documento_id,
            imovel_id=imovel_id,
            imovel__terra_indigena_id_id=tis_id,
        )
        request.session[f'origem_documento_{documento_id}'] = origem_escolhida

    service = CadeiaDominialTabelaService(user=request.user)
    context = service.get_cadeia_dominial_tabela(tis_id, imovel_id, request.session)

    # Adicionar estatísticas
    if context['cadeia']:
        context['estatisticas'] = service.get_estatisticas_cadeia(context['cadeia'])

    return render(request, 'dominial/cadeia_dominial_tabela.html', context)

@login_required
def cadeia_dominial_d3(request, tis_id, imovel_id):
    """Nova visualização D3.js da árvore da cadeia dominial"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    documentos = Documento.objects.filter(imovel=imovel)\
        .select_related('cartorio', 'tipo')\
        .prefetch_related('lancamentos', 'lancamentos__tipo')\
        .order_by('data')
    tem_documentos = documentos.exists()
    tem_apenas_matricula = documentos.count() == 1 and documentos.first().tipo.tipo == 'matricula' if tem_documentos else False
    tem_lancamentos = Lancamento.objects.filter(documento__imovel=imovel).exists() if tem_documentos else False
    context = {
        'tis': tis,
        'imovel': imovel,
        'documentos': documentos,
        'tem_apenas_matricula': tem_apenas_matricula,
        'tem_lancamentos': tem_lancamentos,
    }
    return render(request, 'dominial/cadeia_dominial_d3.html', context) 

@login_required
def documento_detalhado(request, tis_id, imovel_id, documento_id):
    """
    View para visualização detalhada de um documento específico
    Baseada na cadeia dominial tabela, mas mostra apenas um documento
    Suporta documentos importados de outras cadeias dominiais
    """
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Buscar o documento - pode estar em outro imóvel se for importado
    documento = None
    is_importado = False
    cadeias_dominiais = []
    
    # Primeiro, tentar encontrar no imóvel atual
    try:
        documento = Documento.objects.get(id=documento_id, imovel=imovel)
    except Documento.DoesNotExist:
        # Se não encontrou no imóvel atual, pode ser um documento importado
        try:
            documento = documentos_for_user(request.user).get(id=documento_id)
            is_importado = True
            
            # Histórico de adoção: só imóveis de origem que o usuário pode abrir (#431)
            from ..models import DocumentoImportado
            importacoes = DocumentoImportado.objects.filter(documento=documento, imovel_origem_id__in=Imovel.objects.for_user(request.user).values('pk'))
            for importacao in importacoes:
                cadeias_dominiais.append({
                    'imovel_id': importacao.imovel_origem.id,
                    'imovel_matricula': importacao.imovel_origem.matricula,
                    'imovel_nome': importacao.imovel_origem.nome,
                    'data_importacao': importacao.data_importacao.strftime('%d/%m/%Y'),
                    'importado_por': importacao.importado_por.username if importacao.importado_por else 'Sistema'
                })
        except Documento.DoesNotExist:
            # Documento não existe
            from django.http import Http404
            raise Http404("Documento não encontrado")
    
    # Carregar lançamentos do documento
    lancamentos = documento.lancamentos.select_related('tipo').prefetch_related(
        'pessoas__pessoa'
    ).order_by('id')
    
    # Aplicar ordenação personalizada por número simples (decrescente)
    from ..services.lancamento_consulta_service import LancamentoConsultaService
    lancamentos_list = list(lancamentos)
    lancamentos_list.sort(key=lambda x: (
        -LancamentoConsultaService._extrair_numero_simples(x.numero_lancamento),
        x.id
    ))
    for lanc in lancamentos_list:
        lanc.keyword_encontrada = buscar_keyword(lanc.observacoes)
    lancamentos = lancamentos_list

    # Avisar na exclusão de lançamento quando o documento é compartilhado: seja
    # porque estamos vendo-o por um imóvel importador (is_importado), seja porque
    # outras cadeias o importaram e a exclusão vaza para elas (issue #152).
    from ..models import DocumentoImportado
    documento_compartilhado = is_importado or DocumentoImportado.objects.filter(
        documento=documento
    ).exists()

    context = {
        'tis': tis,
        'imovel': imovel,
        'documento': documento,
        'lancamentos': lancamentos,
        'tipo_visualizacao': 'documento_unico',
        'tem_lancamentos': len(lancamentos) > 0,
        'is_importado': is_importado,
        'cadeias_dominiais': cadeias_dominiais,
        'total_cadeias': len(cadeias_dominiais),
        'arquivos_digitais': documento.arquivos_digitais.all(),
        'documento_compartilhado': documento_compartilhado,
    }
    
    return render(request, 'dominial/documento_detalhado.html', context) 

@login_required
@require_imovel_atribuido
def exportar_cadeia_dominial_pdf(request, tis_id, imovel_id):
    """
    Exporta a cadeia dominial em formato PDF
    """
    try:
        tis = get_object_or_404(TIs, id=tis_id)
        imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
        
        # Obter dados da cadeia dominial
        service = CadeiaDominialTabelaService(user=request.user)
        context = service.get_cadeia_dominial_tabela(tis_id, imovel_id, request.session)
        
        # Adicionar estatísticas
        if context['cadeia']:
            context['estatisticas'] = service.get_estatisticas_cadeia(context['cadeia'])
        
        # Renderizar template HTML para PDF
        html_string = render_to_string('dominial/cadeia_dominial_pdf.html', context)
        
        # Configurar CSS para PDF
        css_path = os.path.join(settings.STATIC_ROOT, 'dominial', 'css', 'cadeia_dominial_pdf.css')
        if not os.path.exists(css_path):
            css_path = os.path.join(settings.STATICFILES_DIRS[0], 'dominial', 'css', 'cadeia_dominial_pdf.css')
        
        # Gerar PDF
        pdf = HTML(string=html_string, base_url=request.build_absolute_uri('/')).write_pdf(
            stylesheets=[css_path] if os.path.exists(css_path) else None
        )
        
        # Configurar resposta HTTP
        response = HttpResponse(pdf, content_type='application/pdf')
        filename = f"cadeia_dominial_{imovel.matricula}_{date.today().strftime('%Y%m%d')}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
        
    except Exception as e:
        logger.exception("Erro ao gerar PDF da cadeia dominial")
        error_html = """
        <html>
        <head><title>Erro na Geração do PDF</title></head>
        <body>
            <h1>Erro na Geração do PDF</h1>
            <p>Ocorreu um erro ao gerar o PDF da cadeia dominial.</p>
            <p><a href="javascript:history.back()">Voltar</a></p>
        </body>
        </html>
        """
        return HttpResponse(error_html, content_type='text/html')

@login_required
@require_imovel_atribuido
def exportar_cadeia_completa_pdf(request, tis_id, imovel_id):
    try:
        tis = get_object_or_404(TIs, id=tis_id)
        imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
        
        # Verificar se há sequência personalizada
        sequencia_ids = request.GET.get('sequencia')
        
        from ..services.cadeia_completa_service import CadeiaCompletaService
        service = CadeiaCompletaService(user=request.user)
        
        if sequencia_ids:
            # Usar sequência personalizada
            context = service.get_cadeia_completa_com_sequencia_personalizada(tis_id, imovel_id, sequencia_ids)
        else:
            # Usar sequência padrão
            context = service.get_cadeia_completa(tis_id, imovel_id)
        
        html_string = render_to_string('dominial/cadeia_completa_pdf.html', context)
        css_path = os.path.join(settings.STATIC_ROOT, 'dominial', 'css', 'cadeia_completa_pdf.css')
        if not os.path.exists(css_path):
            css_path = os.path.join(settings.STATICFILES_DIRS[0], 'dominial', 'css', 'cadeia_completa_pdf.css')
        pdf = HTML(string=html_string, base_url=request.build_absolute_uri('/')).write_pdf(
            stylesheets=[css_path] if os.path.exists(css_path) else None
        )
        response = HttpResponse(pdf, content_type='application/pdf')
        filename = f"cadeia_completa_{imovel.matricula}_{date.today().strftime('%Y%m%d')}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    except Exception as e:
        logger.exception(
            "Erro ao gerar PDF da cadeia completa (tis_id=%s, imovel_id=%s)",
            tis_id, imovel_id
        )
        error_html = """
        <html>
        <head><title>Erro na Geração do PDF</title></head>
        <body style="font-family: Arial, sans-serif; padding: 20px; background-color: #f8f9fa;">
            <div style="max-width: 600px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
                <h1 style="color: #dc3545; margin-bottom: 20px;">Erro na Geração do PDF</h1>
                <p style="color: #6c757d; margin-bottom: 15px;">Ocorreu um erro ao gerar o PDF da cadeia dominial completa.</p>
                <div style="margin-top: 20px;">
                    <a href="javascript:history.back()" style="background-color: #007bff; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px;">Voltar</a>
                </div>
            </div>
        </body>
        </html>
        """
        return HttpResponse(error_html, content_type='text/html')

@login_required
@require_imovel_atribuido
def exportar_cadeia_dominial_excel(request, tis_id, imovel_id):
    """
    Exporta a cadeia dominial geral em formato Excel (mesma estrutura da página ver-cadeia-dominial)
    """
    try:
        tis = get_object_or_404(TIs, id=tis_id)
        imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
        
        # Usar o CadeiaCompletaService (mesmo do PDF) para incluir TODOS os documentos
        from ..services.cadeia_completa_service import CadeiaCompletaService
        service = CadeiaCompletaService(user=request.user)
        context = service.get_cadeia_completa(tis_id, imovel_id)

        # Criar workbook Excel
        wb = Workbook()
        ws = wb.active
        ws.title = "Cadeia Dominial Geral"

        renderizar_planilha_imovel(
            ws, tis, imovel, context['cadeia_completa']
        )

        # Configurar resposta HTTP
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        slug = slugify(imovel.matricula) or imovel.id
        filename = f"cadeia_dominial_geral_{slug}_{date.today().strftime('%Y%m%d')}.xlsx"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        # Salvar workbook
        wb.save(response)
        return response

    except Exception as e:
        # Em caso de erro, retornar uma resposta de erro
        logger.exception(
            "Erro ao gerar Excel da cadeia dominial (tis_id=%s, imovel_id=%s)",
            tis_id, imovel_id
        )
        error_response = HttpResponse(
            "Erro ao gerar Excel. Tente novamente; se persistir, contate o administrador.",
            content_type='text/plain'
        )
        error_response.status_code = 500
        return error_response

@login_required
def exportar_cadeia_dominial_excel_tis(request, tis_id):
    """
    Issue #179: exporta em um ÚNICO arquivo Excel a cadeia dominial completa
    de TODOS os imóveis de uma Terra Indígena. A primeira aba traz o resumo;
    cada aba seguinte contém um imóvel no mesmo layout do export individual,
    reaproveitando via `renderizar_planilha_imovel` para não haver divergência.
    """
    # D5 (#132, S1/#179): verificar acesso à TI inteira FORA do try (A4)
    if not usuario_tem_ti_inteira(request.user, tis_id):
        raise Http404(MENSAGEM_TI_SEM_ACESSO)
    
    tis = get_object_or_404(TIs, id=tis_id)
    
    # Import local, igual ao da view por imóvel: `CadeiaCompletaService`
    # guarda `imovel_atual` como estado de instância, por isso cada imóvel
    # do laço abaixo usa uma instância NOVA do service.
    from ..services.cadeia_completa_service import CadeiaCompletaService
    try:

        # Mesma ordenação por matrícula da listagem de imóveis da TI, com `id`
        # apenas como desempate determinístico para matrículas repetidas, e o
        # MESMO universo: sem filtrar `arquivado`, portanto inclui imóveis
        # arquivados, assim como a listagem também os inclui.
        imoveis = list(
            Imovel.objects.for_user(request.user).filter(
                terra_indigena_id=tis
            ).select_related('cartorio', 'proprietario').order_by('matricula', 'id')
        )

        wb = Workbook()
        resumo = wb.active
        resumo.title = "Resumo"
        estilos = criar_estilos()

        nomes_usados = {resumo.title}
        abas_imoveis = []
        for indice_imovel, imovel in enumerate(imoveis, start=1):
            nome_aba = criar_nome_aba_imovel(
                imovel.matricula,
                nomes_usados,
                indice_imovel=indice_imovel,
            )
            nomes_usados.add(nome_aba)
            abas_imoveis.append((imovel, nome_aba))

        resumo.merge_cells(f'A1:{ULTIMA_COLUNA}1')
        titulo = escrever_celula_segura(
            resumo, 1, 1, f"CADEIA DOMINIAL CONSOLIDADA - {tis.nome}"
        )
        titulo.font = estilos['title_font']
        # O título ocupa A:P e deve permanecer em uma única linha. Wrap junto
        # da altura fixa de 24 pontos ocultava nomes longos de TIs.
        titulo.alignment = estilos['title_alignment']
        resumo.row_dimensions[1].height = estilos['title_row_height']

        informacoes_resumo = (
            ("TI:", tis.nome),
            ("Total de imóveis:", len(imoveis)),
            ("Data de Exportação:", date.today().strftime('%d/%m/%Y')),
        )
        for linha, (rotulo, valor) in enumerate(informacoes_resumo, start=3):
            celula_rotulo = escrever_celula_segura(resumo, linha, 1, rotulo)
            celula_rotulo.font = estilos['label_font']
            celula_rotulo.fill = estilos['header_fill']
            celula_valor = escrever_celula_segura(resumo, linha, 2, valor)
            for celula in (celula_rotulo, celula_valor):
                celula.border = estilos['border']
                # Mesmo comportamento do bloco informativo nas abas dos
                # imóveis: sem wrap nem altura fixa, permitindo que nomes
                # longos transbordem pelas células vazias seguintes.
                celula.alignment = estilos['body_alignment']

        for coluna, cabecalho in enumerate(
            ("Matrícula", "Aba", "Nome do imóvel"), start=1
        ):
            celula_cabecalho = escrever_celula_segura(
                resumo, 7, coluna, cabecalho
            )
            celula_cabecalho.font = estilos['label_font']
            celula_cabecalho.fill = estilos['header_fill']
            celula_cabecalho.border = estilos['border']
            celula_cabecalho.alignment = estilos['body_alignment']
        resumo.row_dimensions[7].height = estilos['body_row_height']

        for linha, (imovel, nome_aba) in enumerate(abas_imoveis, start=8):
            for coluna, valor in enumerate(
                (imovel.matricula, nome_aba, imovel.nome), start=1
            ):
                celula = escrever_celula_segura(resumo, linha, coluna, valor)
                celula.border = estilos['border']
                celula.alignment = estilos['data_alignment']

        ajustar_larguras_colunas(resumo)
        resumo.column_dimensions['A'].width = 30
        resumo.column_dimensions['B'].width = 31
        resumo.column_dimensions['C'].width = 40
        configurar_impressao(resumo)

        for imovel, nome_aba in abas_imoveis:
            ws_imovel = wb.create_sheet(title=nome_aba)
            try:
                contexto = CadeiaCompletaService(user=request.user).get_cadeia_completa(tis.id, imovel.id)
                renderizar_planilha_imovel(
                    ws_imovel,
                    tis,
                    imovel,
                    contexto['cadeia_completa'],
                    estilos,
                    usar_cri_abreviado=True,
                )
            except Exception:
                logger.exception(
                    "Erro ao montar a aba do imóvel %s no XLS consolidado da TI %s",
                    imovel.id, tis_id
                )
                linha_erro = max(ws_imovel.max_row + 1, 11)
                ws_imovel.merge_cells(
                    f'A{linha_erro}:{ULTIMA_COLUNA}{linha_erro}'
                )
                erro = escrever_celula_segura(
                    ws_imovel, linha_erro, 1, "Erro ao exportar este imóvel."
                )
                erro.alignment = estilos['data_alignment']
                ws_imovel.row_dimensions[linha_erro].height = estilos[
                    'body_row_height'
                ]
                ajustar_larguras_colunas(ws_imovel)
                configurar_impressao(ws_imovel)

        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        # slugify: o nome da TI tem acentos e espaços, não pode ir cru no
        # header Content-Disposition.
        slug = slugify(tis.nome) or tis.id
        filename = f"cadeia_dominial_consolidada_{slug}_{date.today().strftime('%Y%m%d')}.xlsx"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        wb.save(response)
        return response

    except Exception:
        logger.exception(
            "Erro ao gerar Excel consolidado da cadeia dominial da TI (tis_id=%s)",
            tis_id
        )
        error_response = HttpResponse(
            'Erro ao gerar Excel. Tente novamente; se persistir, contate o administrador.',
            content_type='text/plain'
        )
        error_response.status_code = 500
        return error_response

@login_required
@require_imovel_atribuido
def obter_arvore_cadeia_dominial(request, tis_id, imovel_id):
    """Retorna os dados da árvore da cadeia dominial para o modal de seleção de sequência"""
    try:
        tis = get_object_or_404(TIs, id=tis_id)
        imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
        
        # 1. Primeiro obter o tronco principal na sequência correta
        tronco_principal = HierarquiaService.obter_tronco_principal(
            imovel,
            user=request.user,
        )
        
        # 2. Obter todos os documentos da árvore
        arvore = HierarquiaService.construir_arvore_cadeia_dominial(
            imovel,
            user=request.user,
        )
        
        # 3. Organizar documentos: tronco principal primeiro, depois o resto
        documentos_organizados = []
        documentos_processados_ids = set()
        
        # Primeiro, adicionar tronco principal
        for idx, documento in enumerate(tronco_principal):
            is_primeiro = idx == 0
            documento_processado = {
                'id': documento.id,
                'numero': documento.numero,
                'tipo': documento.tipo.tipo,
                'tipo_display': documento.tipo.get_tipo_display(),
                'data': documento.data_exibicao.strftime('%d/%m/%Y') if is_primeiro else None,
                'label_data': 'Análise iniciada em:' if is_primeiro else '',
                'cartorio': documento.cartorio.nome,
                'livro': documento.livro or '',
                'folha': documento.folha or '',
                'origem': '',  # Tronco principal não tem origem específica
                'nivel': 0,  # Considerar tronco principal como nível 0
                'is_importado': documento.imovel != imovel,
                'is_compartilhado': False,
                'lancamentos_count': documento.lancamentos.count(),
                'detalhes': f"{documento.data_exibicao.strftime('%d/%m/%Y')} - {documento.cartorio.nome}" if is_primeiro else documento.cartorio.nome,
                'classificacao_fim_cadeia': documento.classificacao_fim_cadeia,
                'sigla_patrimonio_publico': documento.sigla_patrimonio_publico
            }
            documentos_organizados.append(documento_processado)
            documentos_processados_ids.add(documento.id)
        
        # Depois, organizar outros documentos seguindo lógica hierárquica
        outros_documentos = []
        for doc in arvore['documentos']:
            if doc['id'] not in documentos_processados_ids:
                documento_processado = {
                    'id': doc['id'],
                    'numero': doc['numero'],
                    'tipo': doc['tipo'],
                    'tipo_display': doc['tipo_display'],
                    'data': doc['data'],
                    'cartorio': doc['cartorio'],
                    'livro': doc['livro'],
                    'folha': doc['folha'],
                    'origem': doc['origem'],
                    'nivel': doc['nivel'],
                    'is_importado': doc.get('is_importado', False),
                    'is_compartilhado': doc.get('is_compartilhado', False),
                    'lancamentos_count': len(doc.get('lancamentos', [])),
                    'detalhes': f"{doc['data']} - {doc['cartorio']}",
                    'classificacao_fim_cadeia': doc.get('classificacao_fim_cadeia', None)
                }
                outros_documentos.append(documento_processado)
        
        # Organizar outros documentos seguindo lógica hierárquica
        outros_organizados = organizar_documentos_hierarquicamente(outros_documentos, arvore)
        
        # Adicionar outros documentos após o tronco principal
        documentos_organizados.extend(outros_organizados)
        
        response_data = {
            'success': True,
            'documentos': documentos_organizados,
            'total_documentos': len(documentos_organizados),
            'tronco_principal_count': len(tronco_principal),
            'imovel': {
                'id': imovel.id,
                'nome': imovel.nome,
                'matricula': imovel.matricula
            }
        }
        
        return JsonResponse(response_data)
        
    except Exception:
        logger.exception('Erro ao buscar dados do imóvel tis=%s imovel=%s', tis_id, imovel_id)
        return JsonResponse({
            'success': False,
            'error': ERRO_INTERNO
        }, status=500)

def organizar_documentos_hierarquicamente(documentos, arvore):
    """
    Organiza documentos seguindo lógica hierárquica:
    1. Primeiro documento do menor nível na ordem canônica da cadeia
       (matrícula antes de transcrição, número maior antes de menor)
    2. Expandir origens do documento, na mesma ordem
    3. Repetir até incluir todos os documentos
    """
    if not documentos:
        return []
    
    # Criar mapa de documentos por ID para facilitar busca
    docs_por_id = {doc['id']: doc for doc in documentos}
    
    # Criar mapa de conexões pai-filho
    conexoes = {}
    for con in arvore.get('conexoes', []):
        if con['from'] in docs_por_id and con['to'] in docs_por_id:
            if con['to'] not in conexoes:
                conexoes[con['to']] = []
            conexoes[con['to']].append(con['from'])
    
    # Organizar documentos por nível
    docs_por_nivel = {}
    for doc in documentos:
        nivel = doc['nivel']
        if nivel not in docs_por_nivel:
            docs_por_nivel[nivel] = []
        docs_por_nivel[nivel].append(doc)
    
    # Ordenar documentos em cada nível na ordem canônica da cadeia, a mesma da
    # tabela (matrícula antes de transcrição, número maior antes de menor)
    for nivel in docs_por_nivel:
        docs_por_nivel[nivel].sort(key=chave_ordem_serializada)
    
    # Algoritmo de organização hierárquica
    documentos_organizados = []
    visitados = set()
    
    # Processar por níveis, do menor para o maior
    niveis_ordenados = sorted(docs_por_nivel.keys())
    
    for nivel in niveis_ordenados:
        docs_nivel = docs_por_nivel[nivel]
        
        for doc in docs_nivel:
            if doc['id'] not in visitados:
                # Adicionar documento atual
                documentos_organizados.append(doc)
                visitados.add(doc['id'])
                
                # Expandir origens deste documento
                expandir_origens_hierarquicamente(doc, conexoes, docs_por_id, documentos_organizados, visitados)
    
    return documentos_organizados

def expandir_origens_hierarquicamente(documento, conexoes, docs_por_id, documentos_organizados, visitados):
    """
    Expande origens de um documento seguindo lógica hierárquica
    """
    if documento['id'] not in conexoes:
        return
    
    # Obter origens do documento
    origens_ids = conexoes[documento['id']]
    origens = [docs_por_id[origem_id] for origem_id in origens_ids if origem_id in docs_por_id]
    
    # Ordenar origens na ordem canônica da cadeia
    origens.sort(key=chave_ordem_serializada)
    
    # Adicionar origens na ordem
    for origem in origens:
        if origem['id'] not in visitados:
            documentos_organizados.append(origem)
            visitados.add(origem['id'])
            
            # Recursivamente expandir origens desta origem
            expandir_origens_hierarquicamente(origem, conexoes, docs_por_id, documentos_organizados, visitados)
