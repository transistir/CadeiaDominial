import logging
import re
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.db.models import ProtectedError
from ..models import Documento, DocumentoTipo, Imovel, TIs, Cartorios, Lancamento
from ..managers import documentos_for_user
from ..forms import ImovelForm
from ..services.documento_form_service import DocumentoFormService
from ..services.documento_service import DocumentoService
from ..services.lancamento_documento_service import LancamentoDocumentoService
from ..services.lancamento_origem_leitura_service import LancamentoOrigemLeituraService
from ..services.cache_service import CacheService
from ..utils.documento_identidade_utils import normalizar_numero_documento
from ..utils.mensagens_erro import ERRO_INTERNO
import json

logger = logging.getLogger(__name__)


def _extrair_numero_simples(numero_lancamento):
    """
    Extrai o número simples do numero_lancamento para ordenação
    Ex: "R4M235" -> 4, "AV12M235" -> 12, "AV4 M2725" -> 4, "M235" -> 0 (início de matrícula)
    """
    if not numero_lancamento:
        return 0
    
    # Para início de matrícula, retornar 0 para ficar por último
    if not numero_lancamento.startswith(('R', 'AV')):
        return 0
    
    # Extrair número após R ou AV (com ou sem espaço)
    match = re.search(r'^(R|AV)(\d+)', numero_lancamento)
    if match:
        return int(match.group(2))
    
    return 0

@login_required
def documentos(request, tis_id, imovel_id):
    """Lista todos os documentos de um imóvel"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Otimização: usar select_related e prefetch_related
    documentos = Documento.objects.filter(imovel=imovel)\
        .annotate(data_exibicao_ordenacao=Documento.data_exibicao_expression())\
        .select_related('cartorio', 'tipo')\
        .prefetch_related('lancamentos')\
        .order_by('-data_exibicao_ordenacao', '-id')
    
    context = {
        'tis': tis,
        'imovel': imovel,
        'documentos': documentos,
    }
    
    return render(request, 'dominial/documentos.html', context)

@login_required
def novo_documento(request, tis_id, imovel_id):
    """Cria um novo documento"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    cartorios = Cartorios.objects.all().select_related().order_by('nome')
    tipos_documento = DocumentoTipo.objects.all().order_by('tipo')

    documento = None
    if request.method == 'POST':
        resultado = DocumentoFormService.criar_documento_do_form(request, imovel)
        if resultado.sucesso:
            messages.success(request, f'Documento "{resultado.documento.numero}" criado com sucesso!')
            CacheService.invalidate_documentos_imovel(imovel.id)
            CacheService.invalidate_tronco_principal(imovel.id)
            return redirect('documento_detalhado', tis_id=tis.id, imovel_id=imovel.id, documento_id=resultado.documento.pk)
        messages.error(request, resultado.erro)
        documento = resultado.rascunho

    context = {
        'tis': tis,
        'imovel': imovel,
        'documento': documento,
        'cartorios': cartorios,
        'tipos_documento': tipos_documento,
    }

    return render(request, 'dominial/documento_form.html', context)

@login_required
def editar_documento(request, tis_id, imovel_id, documento_id):
    """Edita um documento existente"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    documento = get_object_or_404(Documento, id=documento_id, imovel=imovel)
    
    # Otimização: usar select_related para cartórios
    cartorios = Cartorios.objects.all().select_related().order_by('nome')
    tipos_documento = DocumentoTipo.objects.all().order_by('tipo')
    
    if request.method == 'POST':
        sucesso, mensagem = DocumentoService.atualizar_documento(request, documento)
        
        if sucesso:
            messages.success(request, f'Documento "{mensagem}" atualizado com sucesso!')
            # Invalidar cache do imóvel
            CacheService.invalidate_documentos_imovel(imovel.id)
            CacheService.invalidate_tronco_principal(imovel.id)
            return redirect('documento_detalhado', tis_id=tis.id, imovel_id=imovel.id, documento_id=documento.id)
        else:
            messages.error(request, mensagem)
    
    context = {
        'tis': tis,
        'imovel': imovel,
        'documento': documento,
        'cartorios': cartorios,
        'tipos_documento': tipos_documento,
        'modo_edicao': True
    }
    
    return render(request, 'dominial/documento_form.html', context)

@login_required
def excluir_documento(request, tis_id, imovel_id, documento_id):
    """Exclui um documento"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    documento = get_object_or_404(Documento, id=documento_id, imovel=imovel)
    
    if request.method == 'POST':
        try:
            numero_documento = documento.numero
            documento.delete()
            messages.success(request, f'Documento "{numero_documento}" excluído com sucesso!')
            # Invalidar cache do imóvel
            CacheService.invalidate_documentos_imovel(imovel.id)
            CacheService.invalidate_tronco_principal(imovel.id)
            return redirect('cadeia_dominial', tis_id=tis.id, imovel_id=imovel.id)
        except ProtectedError as e:
            # Use apenas metadados dos models: objetos/exceção podem carregar PII
            # em suas representações textuais.
            protected_objects = list(e.protected_objects)
            tipos = sorted({
                str(obj._meta.verbose_name_plural)
                for obj in protected_objects
            }, key=str.casefold)
            tipos_log = ', '.join(tipos) or 'desconhecido'
            tem_ocr = any(
                obj._meta.label_lower == 'ia_ocr.ocrjob'
                for obj in protected_objects
            )
            logger.warning(
                'exclusao bloqueada por PROTECT: documento id=%s tipos=%s',
                documento_id,
                tipos_log,
            )
            if tem_ocr:
                messages.error(
                    request,
                    'Documento possui arquivo digital com processamento de OCR '
                    'vinculado e não pode ser excluído. Remova o processamento de '
                    'OCR antes de excluir o documento.',
                )
            else:
                detalhe_tipos = f' ({tipos_log.lower()})' if tipos else ''
                messages.error(
                    request,
                    'Documento possui vínculos que impedem a exclusão'
                    f'{detalhe_tipos}. Remova esses vínculos antes de excluir.',
                )
        except Exception:
            logger.exception('Erro ao excluir documento id=%s', documento_id)
            messages.error(request, 'Erro ao excluir documento.')
    
    return render(request, 'dominial/documento_confirm_delete.html', {
        'tis': tis,
        'imovel': imovel,
        'documento': documento
    })

@login_required
def documento_lancamentos(request, tis_id, imovel_id, documento_id):
    """Visualiza os lançamentos de um documento específico"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    documento = get_object_or_404(Documento, id=documento_id, imovel=imovel)
    
    # Otimização: usar select_related e prefetch_related
    lancamentos = documento.lancamentos.all()\
        .select_related('tipo', 'transmitente', 'adquirente')\
        .prefetch_related('pessoas')\
        .order_by('id')
    
    # Ordenar por número simples (decrescente), com início de matrícula por último
    lancamentos_list = list(lancamentos)
    lancamentos_list.sort(key=lambda x: (
        -_extrair_numero_simples(x.numero_lancamento),
        x.id
    ))
    lancamentos = lancamentos_list
    
    # Verificar se o usuário é admin para permitir edição
    pode_editar = request.user.is_staff or request.user.is_superuser
    
    context = {
        'tis': tis,
        'imovel': imovel,
        'documento': documento,
        'lancamentos': lancamentos,
        'pode_editar': pode_editar,
    }
    
    return render(request, 'dominial/documento_lancamentos.html', context)

@login_required
def selecionar_documento_lancamento(request, tis_id, imovel_id):
    """Página para selecionar em qual documento adicionar um novo lançamento"""
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Otimização: usar select_related e prefetch_related
    documentos = Documento.objects.filter(imovel=imovel)\
        .annotate(data_exibicao_ordenacao=Documento.data_exibicao_expression())\
        .select_related('cartorio', 'tipo')\
        .prefetch_related('lancamentos')\
        .order_by('-data_exibicao_ordenacao', '-id')
    
    context = {
        'tis': tis,
        'imovel': imovel,
        'documentos': documentos,
    }
    
    return render(request, 'dominial/selecionar_documento_lancamento.html', context)

@login_required
def criar_documento_automatico(request, tis_id, imovel_id, codigo_origem):
    """
    Cria um documento automaticamente baseado no código de origem fornecido.
    CORREÇÃO: Não usar cartório da matrícula atual, mas determinar baseado no contexto
    """
    tis = get_object_or_404(TIs, id=tis_id)
    imovel = get_object_or_404(Imovel.objects.for_user(request.user), id=imovel_id, terra_indigena_id=tis)
    
    # Determinar o tipo baseado no prefixo
    if codigo_origem.upper().startswith('M'):
        tipo_documento = 'matricula'
    elif codigo_origem.upper().startswith('T'):
        tipo_documento = 'transcricao'
    else:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': f'Código de origem "{codigo_origem}" não é válido.'}, status=400)
        messages.error(request, f'Código de origem "{codigo_origem}" não é válido.')
        return redirect('cadeia_dominial', tis_id=tis_id, imovel_id=imovel_id)
    
    try:
        # Determinar o cartório pelo leitor canônico das origens do
        # lançamento — nunca por ``icontains`` nem por "qualquer lançamento
        # com cartório de origem" (#419, PR B): a origem estruturada carrega
        # o cartório da PRÓPRIA origem, que é o único que pode criar o
        # documento com a identidade correta.
        cartorio_documento = None

        # Normaliza UMA vez; a matrícula atual casa pela identidade normalizada (#419, PR B).
        try:
            numero_normalizado = normalizar_numero_documento(codigo_origem, tipo_documento)
        except (TypeError, ValueError):
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': f'Código de origem "{codigo_origem}" não é válido.'}, status=400)
            messages.error(request, f'Código de origem "{codigo_origem}" não é válido.')
            return redirect('cadeia_dominial', tis_id=tis_id, imovel_id=imovel_id)
        # Primeiro documento da cadeia (matrícula atual) → cartório do imóvel.
        if tipo_documento == imovel.tipo_documento_principal and numero_normalizado == imovel.matricula_normalizada:
            cartorio_documento = imovel.cartorio
        else:
            prefixo = 'M' if tipo_documento == 'matricula' else 'T'
            codigo_canonico = prefixo + numero_normalizado
            lancamentos = Lancamento.objects.filter(
                documento__imovel=imovel,
            ).prefetch_related(
                LancamentoOrigemLeituraService.prefetch_linhas(),
            ).order_by('id')

            cartorios = {}
            for lancamento in lancamentos:
                for origem in LancamentoOrigemLeituraService.obter_origens(lancamento):
                    if origem.codigo == codigo_canonico and origem.cartorio_id is not None:
                        cartorios[origem.cartorio_id] = origem.cartorio

            # Exatamente um cartório distinto para a identidade → usa; zero ou
            # mais de um → recusa (nunca adivinhar).
            if len(cartorios) == 1:
                cartorio_documento = next(iter(cartorios.values()))

        if not cartorio_documento:
            erro = (
                f'Não foi possível determinar o cartório do documento "{codigo_origem}" '
                'a partir do contexto da cadeia dominial. Informe a origem novamente '
                'com o cartório correto antes de criar o documento.'
            )
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': erro}, status=400)
            messages.error(request, erro)
            return redirect('cadeia_dominial', tis_id=tis_id, imovel_id=imovel_id)

        # Reaproveita ou cria pela identidade registral GLOBAL (#419, PR B):
        # o primitivo resolve (tipo + número normalizado + cartório) sob a
        # trava de identidade e reaproveita sem duplicar e sem mover
        # ``Documento.imovel`` quando a identidade já existe no escopo.
        try:
            documento, reaproveitado = LancamentoDocumentoService.obter_ou_criar_documento_card(
                imovel, tipo_documento, codigo_origem, cartorio_documento, request.user,
            )
        except ValidationError as erro:
            mensagem = '; '.join(erro.messages)
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': mensagem}, status=400)
            messages.error(request, mensagem)
            return redirect('cadeia_dominial', tis_id=tis_id, imovel_id=imovel_id)
        except ValueError:
            mensagem = 'Número de documento inválido.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': mensagem}, status=400)
            messages.error(request, mensagem)
            return redirect('cadeia_dominial', tis_id=tis_id, imovel_id=imovel_id)

        mensagem = (
            f'Documento "{codigo_origem}" já existia e foi reaproveitado.' if reaproveitado
            else f'Documento "{codigo_origem}" criado com sucesso!'
        )
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'reaproveitado': reaproveitado,
                'message': mensagem,
                'documento_id': documento.id,
            })
        (messages.info if reaproveitado else messages.success)(request, mensagem)
        return redirect('documento_detalhado', tis_id=tis_id, imovel_id=imovel_id, documento_id=documento.id)

    except Exception:
        logger.exception('Erro ao criar documento imovel=%s', imovel_id)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': 'Erro ao criar documento.'}, status=500)
        messages.error(request, 'Erro ao criar documento.')
        return redirect('cadeia_dominial', tis_id=tis_id, imovel_id=imovel_id)

@login_required
@require_POST
def ajustar_nivel_documento(request, documento_id):
    """
    Ajusta o nível manual de um documento via AJAX
    """
    # Fora do try: o 404 de documento fora do escopo do usuário não pode ser
    # convertido em 500 pelo except genérico abaixo.
    documento = get_object_or_404(documentos_for_user(request.user), id=documento_id)

    try:
        
        # Verificar se o usuário tem permissão para editar este documento
        if not (request.user.is_staff or request.user.is_superuser):
            return JsonResponse({'error': 'Permissão negada'}, status=403)
        
        # Parsear dados JSON
        data = json.loads(request.body)
        nivel_manual = data.get('nivel_manual')
        
        # Validar nível
        if nivel_manual is not None:
            try:
                nivel_manual = int(nivel_manual)
                if nivel_manual < 0 or nivel_manual > 10:
                    return JsonResponse({'error': 'Nível deve estar entre 0 e 10'}, status=400)
            except (ValueError, TypeError):
                return JsonResponse({'error': 'Nível deve ser um número válido'}, status=400)
        
        # Salvar nível manual no documento
        documento.nivel_manual = nivel_manual
        documento.save()
        
        # Invalidar cache do imóvel
        CacheService.invalidate_documentos_imovel(documento.imovel.id)
        CacheService.invalidate_tronco_principal(documento.imovel.id)
        
        return JsonResponse({
            'success': True,
            'message': f'Nível do documento {documento.numero} ajustado para {nivel_manual if nivel_manual is not None else "automático"}'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Dados JSON inválidos'}, status=400)
    except Exception:
        logger.exception('Erro ao ajustar nível do documento')
        return JsonResponse({'error': ERRO_INTERNO}, status=500)
