"""Início de matrícula não requer "forma" (ajustes pós-entrega dos analistas).

A configuração semeada ligava ``requer_forma`` para os três tipos; no início
de matrícula o campo não se aplica (não há transmissão) e o aviso informativo
"Campo recomendado não preenchido" saía sempre no banner da revisão. Os
comandos de seed (``criar_tipos_lancamento`` e
``criar_tipos_documento_lancamento``) foram corrigidos para instalações
novas; ESTA migração alinha as linhas já existentes — dado de CONFIGURAÇÃO,
não de conteúdo. ``requer_observacao`` não é tocado aqui: o aviso dele deixou
de ser produzido em código (``ia_ocr/revisao/avisos.py``).
"""
from django.db import migrations


def desligar_forma_do_inicio(apps, schema_editor):
    LancamentoTipo = apps.get_model('dominial', 'LancamentoTipo')
    LancamentoTipo.objects.filter(
        tipo='inicio_matricula', requer_forma=True,
    ).update(requer_forma=False)


def religar_forma_do_inicio(apps, schema_editor):
    """Reverso honesto do seed anterior (as linhas nasciam com o flag True)."""
    LancamentoTipo = apps.get_model('dominial', 'LancamentoTipo')
    LancamentoTipo.objects.filter(
        tipo='inicio_matricula', requer_forma=False,
    ).update(requer_forma=True)


class Migration(migrations.Migration):
    dependencies = [
        ('dominial', '0061_grupoacesso_acesso_todas_tis_and_more'),
    ]

    operations = [
        migrations.RunPython(
            desligar_forma_do_inicio, religar_forma_do_inicio,
        ),
    ]
