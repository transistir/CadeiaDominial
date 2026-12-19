"""Classe única de cada motivo de pendência (#332).

Módulo-folha: não importa nada de ``ia_ocr`` (evita ciclo). O mapa decide o
GRUPO do banner (bloqueios × avisos), NÃO o que o ``save`` recusa — essa
decisão continua nos services do lançamento. Motivo desconhecido falha
fechado: grupo bloqueante.
"""

BLOQUEANTE = True
INFORMATIVO = False

# Bloqueantes do ato (formulário de lançamento) + bloqueantes do motor
# legado (as mesmas linhas que ``revisao.pendencias`` já devolve).
CLASSE_DO_MOTIVO = {
    # Ato
    'unidade_area': BLOQUEANTE,
    'inicio_sem_origem': BLOQUEANTE,
    'inicio_sem_data': BLOQUEANTE,
    'cartorio_transmissao_nao_cadastrado': BLOQUEANTE,
    'cartorio_origem_nao_cadastrado': BLOQUEANTE,
    # Motor legado
    'nenhum_ato': BLOQUEANTE,
    'revisao_pendente': BLOQUEANTE,
    'escolha_pendente': BLOQUEANTE,
    'decisao_perdida': BLOQUEANTE,
    'criar_novo_sem_nome': BLOQUEANTE,
    'match_invalidado': BLOQUEANTE,
    'obrigatorio_ausente': BLOQUEANTE,
    'valor_incompativel_destino': BLOQUEANTE,
    'valor_acima_do_limite_destino': BLOQUEANTE,
    # Informativos do ato
    # No card ``fix/raw-text-sugestao``: o prefill exibiu o ``raw`` porque o
    # A3 não trouxe canônico. Não é bloqueio (o texto é a única leitura
    # disponível e o revisor decide na tela); os motivos acima descrevem
    # outra coisa — nenhum diz "o valor veio do texto lido no documento".
    'texto_sugerido_do_raw': INFORMATIVO,
    'lido_sem_campo': INFORMATIVO,
    'forma_ajustada_vocabulario': INFORMATIVO,
    'forma_titulo_reinterpretados': INFORMATIVO,
    'data_transacao_do_instrumento': INFORMATIVO,
    'area_descartada': INFORMATIVO,
    # Informativos de ``revisao.avisos``
    'livro_origem_nao_consta': INFORMATIVO,
    'folha_origem_nao_consta': INFORMATIVO,
    'origem_homonimo_outro_tipo': INFORMATIVO,
    'requer_forma': INFORMATIVO,
    # ``requer_observacao`` saiu do mapa COM o seu produtor (``revisao.avisos``):
    # a observação é do analista e nunca avisa (feedback pós-entrega).
    'requer_livro_origem': INFORMATIVO,
    'requer_folha_origem': INFORMATIVO,
    'requer_data_origem': INFORMATIVO,
    'requer_transmissao': INFORMATIVO,
}


def eh_bloqueante(motivo):
    """Classe do motivo; desconhecido bloqueia (falha fechada)."""
    return CLASSE_DO_MOTIVO.get(motivo, BLOQUEANTE)
