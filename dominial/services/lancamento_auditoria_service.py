"""Consulta somente leitura da procedência de um lançamento importado."""

from django.db.models import Q
from django.urls import reverse

from ia_ocr.models import ImportacaoIA

from ..models import DocumentoDigital


def obter_auditoria_ia(lancamento, tis_id, imovel_id):
    importacao = (
        ImportacaoIA.objects.filter(modelo='Lancamento')
        .filter(
            Q(lancamento=lancamento)
            | Q(lancamento__isnull=True, objeto_id=lancamento.pk)
        )
        .select_related('criado_por', 'ocr_job')
        .order_by('-criado_em', '-pk')
        .first()
    )
    if importacao is None:
        return None

    url_pdf = None
    if DocumentoDigital.objects.filter(
        pk=importacao.documento_digital_id, documento_id=lancamento.documento_id,
    ).exists():
        url_pdf = reverse('servir_documento_digital', kwargs={
            'tis_id': tis_id, 'imovel_id': imovel_id,
            'documento_id': lancamento.documento_id,
            'arquivo_id': importacao.documento_digital_id,
        })
        if importacao.pagina:
            url_pdf += f'#page={importacao.pagina}'

    return {'importacao': importacao, 'url_pdf': url_pdf}
