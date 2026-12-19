from decimal import Decimal

from django import template

from dominial.utils.formatacao_utils import (
    normalizar_texto_opcional,
    abreviar_cartorio as _abreviar_cartorio,
    formatar_area_ha as _formatar_area_ha,
    formatar_numero_br as _formatar_numero_br,
    formatar_valor_monetario as _formatar_valor_monetario,
    formatar_origem_completa,
)
from dominial.services.observacoes_analise import (
    analises_marcadas as _analises_marcadas,
    nome_do_autor,
    remover_analises as _remover_analises,
)

register = template.Library()


@register.filter
def limpar_none(valor, padrao="-"):
    """Exibe o padrão para None, string 'None' ou texto vazio."""
    return normalizar_texto_opcional(valor, padrao)

@register.filter
def abreviar_cartorio(valor):
    """Troca o prefixo 'Cartório de Registro de Imóveis' pela sigla 'CRI' (só exportações)."""
    return _abreviar_cartorio(valor)

@register.filter
def area_ha(valor, padrao="S/I"):
    """Formata a área (ha) no padrão brasileiro; ausência aparece como S/I."""
    return _formatar_area_ha(valor, padrao)



@register.filter
def numero_br(valor, casas=2):
    """Formata valor/quantia no padrão BR, sem milhar."""
    return _formatar_numero_br(valor, casas)

@register.filter
def valor_monetario(valor):
    """Formata moeda em reais com milhar e padrão decimal brasileiro."""
    return _formatar_valor_monetario(valor)


@register.filter
def nome_autor(user):
    """Nome que o marcador de análise grava (#400): full_name, senão username.

    Espelha ``observacoes_analise.nome_do_autor`` — o preview do formulário não
    pode divergir do nome que vai para o banco.
    """
    return nome_do_autor(user) or ''


@register.filter
def texto_documental(observacoes):
    """Só o texto documental de ``observacoes`` (#400 v4).

    Usado no textarea do formulário (o bloco analítico tem área somente
    leitura própria) e nas exportações PDF/Excel.
    """
    return _remover_analises(observacoes)


@register.filter
def analises_marcadas(observacoes):
    """Blocos analíticos do campo, para exibição somente leitura (#400 v4)."""
    return _analises_marcadas(observacoes)

@register.filter
def get_item(dictionary, key):
    """Template filter para acessar valores de dicionário por chave"""
    return dictionary.get(key, 0)

@register.filter
def format_status(status):
    """Template filter para formatar status das fases das TIs"""
    if not status:
        return ''
    
    # Converter para lowercase e remover espaços para usar como classe CSS
    return status.lower().replace(' ', '-').replace('ã', 'a').replace('ç', 'c')

@register.filter
def split(value, arg):
    """Template filter para dividir uma string por um separador"""
    if not value:
        return []
    return [item.strip() for item in value.split(arg) if item.strip()]

@register.filter
def strip(value):
    """Template filter para remover espaços em branco"""
    if not value:
        return ''
    return value.strip()

@register.filter
def origem_cartorio(lancamento):
    """
    Template filter para formatar origem com cartório
    """
    if not lancamento.origem:
        return '-'
    
    origem = lancamento.origem.strip()
    
    # Se tem cartório de origem definido, adicionar ao lado
    if lancamento.cartorio_origem:
        return f"{origem} ({lancamento.cartorio_origem.nome})"
    
    return origem

@register.filter
def origem_formatada(lancamento):
    """
    Template filter para formatar origem de forma legível
    Para fim de cadeia, mostra apenas o tipo e sigla (se houver)
    """
    if not lancamento.origem:
        return '-'
    
    origem = lancamento.origem.strip()
    
    # Se for fim de cadeia (formato antigo), formatar de forma legível
    if 'FIM_CADEIA' in origem:
        origem_parts = origem.split(':')
        
        if len(origem_parts) >= 4:
            tipo_fim_cadeia = origem_parts[3] if len(origem_parts) > 3 else ''
            sigla_patrimonio = origem_parts[5] if len(origem_parts) > 5 else ''
            
            # Mapear tipos para nomes legíveis
            tipo_nomes = {
                'destacamento_publico': 'Destacamento Público',
                'outra': 'Outra',
                'sem_origem': 'Sem Origem'
            }
            
            tipo_legivel = tipo_nomes.get(tipo_fim_cadeia, tipo_fim_cadeia)
            
            # Se tem sigla do patrimônio público, adicionar
            if sigla_patrimonio and sigla_patrimonio.strip():
                return f"{tipo_legivel} : {sigla_patrimonio.strip()}"
            else:
                return tipo_legivel
    
    # Para origens normais, retornar como está
    return origem

@register.filter
def origem_formatada_completa(lancamento):
    """
    Template filter para formatar origem completa: M123(Cartório); Destacamento Público:INCRA:Origem Lídima
    """
    return formatar_origem_completa(
        lancamento, separador='<br>', escapar_html=True
    )

@register.filter
def numero_documento_criado(lancamento):
    """
    Template filter para gerar sigla composta: TipoLançamento + Número + TipoDocumento + NúmeroDocumento
    Formato: R1 M123, AV1 M123, M123 (para início de matrícula)
    """
    # Obter tipo de lançamento
    tipo_lancamento = lancamento.tipo.tipo if lancamento.tipo else ''
    
    # Extrair apenas o número do lançamento (remover prefixos como R, AV, etc.)
    numero_lancamento_completo = lancamento.numero_lancamento or ''
    numero_lancamento = numero_lancamento_completo
    
    # Extrair apenas o número puro do lançamento
    # Se o numero_lancamento tem formato como "R6M6726", extrair apenas "6"
    # Se tem formato como "AV3M6726", extrair apenas "3"
    # Se tem formato como "M6726", extrair apenas "6726"
    # Se tem formato como "14125", usar "14125"
    
    if numero_lancamento_completo.startswith('R'):
        # Formato: R6M6726 -> extrair "6"
        numero_lancamento = numero_lancamento_completo[1:]  # Remove o 'R'
        # Se ainda tem letras, extrair apenas os dígitos no início
        import re
        match = re.match(r'^(\d+)', numero_lancamento)
        if match:
            numero_lancamento = match.group(1)
    elif numero_lancamento_completo.startswith('AV'):
        # Formato: AV3M6726 -> extrair "3"
        numero_lancamento = numero_lancamento_completo[2:]  # Remove o 'AV'
        # Se ainda tem letras, extrair apenas os dígitos no início
        import re
        match = re.match(r'^(\d+)', numero_lancamento)
        if match:
            numero_lancamento = match.group(1)
    elif numero_lancamento_completo.startswith('M'):
        # Formato: M6726 -> extrair "6726"
        numero_lancamento = numero_lancamento_completo[1:]  # Remove o 'M'
    else:
        # Formato: 14125 -> usar "14125"
        numero_lancamento = numero_lancamento_completo
    
    # Obter sigla do tipo de documento e número do documento
    tipo_documento = lancamento.documento.tipo.tipo if lancamento.documento.tipo else ''
    numero_documento = lancamento.documento.numero or ''
    
    # Mapear tipo de documento para sigla
    sigla_documento = ''
    if tipo_documento == 'matricula':
        sigla_documento = 'M'
    elif tipo_documento == 'transcricao':
        sigla_documento = 'T'
    else:
        sigla_documento = tipo_documento.upper()[:1]  # Primeira letra em maiúscula
    
    # Gerar sigla baseada no tipo de lançamento
    if tipo_lancamento == 'registro':
        return f"R{numero_lancamento} {numero_documento}"
    elif tipo_lancamento == 'averbacao':
        return f"AV{numero_lancamento} {numero_documento}"
    elif tipo_lancamento == 'inicio_matricula':
        return f"{numero_documento}"
    else:
        # Fallback para outros tipos
        return f"{tipo_lancamento.upper()}{numero_lancamento} {numero_documento}"


@register.filter
def area_input(valor):
    """Preenche um input de área sem interpretar texto digitado.

    Valores persistidos são canônicos e podem receber a formatação brasileira.
    Strings podem ser o texto bruto de um POST, portanto voltam exatamente como
    chegaram. A ausência fica vazia para não virar ``S/I`` no input.
    """
    if valor is None:
        return ''
    if isinstance(valor, str):
        return valor
    if isinstance(valor, (Decimal, int, float)) and not isinstance(valor, bool):
        return _formatar_area_ha(valor, '')
    return ''
