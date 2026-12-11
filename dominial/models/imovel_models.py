from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

from ..managers import SegregacaoManager
from .identidade_expressions import numero_documento_normalizado_expression


class Imovel(models.Model):
    """
    Modelo de Imóvel.
    
    IMPORTANTE: A matrícula deve ser única por cartório, não globalmente.
    Isso permite que diferentes cartórios tenham imóveis com a mesma matrícula,
    o que é o comportamento correto no sistema de registro de imóveis brasileiro.
    """
    TIPO_DOCUMENTO_CHOICES = [
        ('matricula', 'Matrícula'),
        ('transcricao', 'Transcrição'),
    ]
    
    id = models.AutoField(primary_key=True)
    terra_indigena_id = models.ForeignKey('TIs', on_delete=models.PROTECT) 
    nome = models.CharField(max_length=100) # Obrigatório?
    proprietario = models.ForeignKey('Pessoas', on_delete=models.PROTECT) # Verificar 'on_delete'
    # Removido unique=True - a unicidade é garantida pela constraint (matricula, cartorio)
    matricula = models.CharField(max_length=50, help_text="Número da matrícula. Deve ser único por cartório.")
    matricula_normalizada = models.GeneratedField(
        expression=numero_documento_normalizado_expression('matricula'),
        output_field=models.CharField(max_length=50),
        db_persist=True,
        editable=False,
    )
    tipo_documento_principal = models.CharField(
        max_length=20,
        choices=TIPO_DOCUMENTO_CHOICES,
        default='matricula',
        verbose_name='Tipo do Documento Principal'
    )
    observacoes = models.TextField(null=True, blank=True) # Opcional, para observações adicionais
    cartorio = models.ForeignKey(
        'Cartorios',
        on_delete=models.PROTECT,
        help_text='Cartório obrigatório da identidade registral do imóvel.',
    )
    data_cadastro = models.DateField(auto_now_add=True) # Data de cadastro do imóvel
    arquivado = models.BooleanField(default=False, verbose_name="Arquivado") # Campo para arquivar imóveis

    # Segregação por usuário (#132): expõe Imovel.objects.for_user(user)
    objects = SegregacaoManager()

    class Meta:
        verbose_name = "Imóvel"
        verbose_name_plural = "Imóveis"
        # Constraint única: identidade registral completa (tipo + matrícula + cartório)
        constraints = [
            models.UniqueConstraint(
                fields=['tipo_documento_principal', 'matricula_normalizada', 'cartorio'],
                name='unique_imovel_identidade_registral',
            ),
        ]
        # Índice para melhorar performance de buscas
        indexes = [
            models.Index(fields=['matricula', 'cartorio'], name='dom_imovel_mat_cart_idx'),
        ]

    def __str__(self):
        return self.matricula

    def clean(self):
        if self.pk is None and not self.cartorio_id:
            raise ValidationError('Cartório é obrigatório para identificar o imóvel.')

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Exclusão do imóvel registrando o contexto de exclusão conjunta.

        As referências da própria cadeia (e as que apontam para imóveis já em
        exclusão) não bloqueiam — a guarda de ``Documento`` (#419) pula as
        referências cujo imóvel também está saindo (ver ``signals.py``).
        """
        # Import tardio: o __init__ de dominial.utils importa models (ciclo
        # com o init do pacote de models, onde este módulo é carregado).
        from ..utils.exclusao_contexto import registrar_imoveis_em_exclusao

        with registrar_imoveis_em_exclusao([self.pk]):
            return super().delete(*args, **kwargs)
    
    def get_sigla_formatada(self):
        """
        Retorna a sigla formatada baseada no tipo do documento
        M + número para matrícula, T + número para transcrição
        """
        if self.tipo_documento_principal == 'matricula':
            return f"M{self.matricula}"
        elif self.tipo_documento_principal == 'transcricao':
            return f"T{self.matricula}"
        else:
            return self.matricula


class UserImovel(models.Model):
    """
    Atribuição de um imóvel a um usuário (issue #132).

    Through model da M2M ``User ↔ Imovel``. A presença de uma linha aqui é o
    que autoriza um usuário comum a enxergar/editar o imóvel — e, por herança
    de FK, seus documentos e lançamentos. Superusers ignoram esta tabela.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='imoveis_atribuidos',
        verbose_name='Usuário',
    )
    imovel = models.ForeignKey(
        'Imovel',
        on_delete=models.CASCADE,
        related_name='usuarios_atribuidos',
        verbose_name='Imóvel',
    )
    data_atribuicao = models.DateTimeField(auto_now_add=True, verbose_name='Data da atribuição')
    atribuido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='atribuicoes_feitas',
        verbose_name='Atribuído por',
    )

    class Meta:
        unique_together = ('user', 'imovel')
        verbose_name = 'Atribuição de Imóvel'
        verbose_name_plural = 'Atribuições de Imóveis'
        ordering = ['user__username', 'imovel__matricula']

    def __str__(self):
        return f"{self.user} → {self.imovel}"


class Cartorios(models.Model):
    TIPO_CHOICES = [
        ('CRI', 'Cartório de Registro de Imóveis'),
        ('OUTRO', 'Outro'),
    ]
    
    nome = models.CharField(max_length=200)
    cns = models.CharField(max_length=20, unique=True)
    endereco = models.CharField(max_length=200, null=True, blank=True)
    telefone = models.CharField(max_length=20, null=True, blank=True)
    email = models.EmailField(null=True, blank=True)
    estado = models.CharField(max_length=2, null=True, blank=True)
    cidade = models.CharField(max_length=100, null=True, blank=True)
    tipo = models.CharField(
        max_length=10, 
        choices=TIPO_CHOICES, 
        default='CRI',
        verbose_name='Tipo de Cartório'
    )

    def __str__(self):
        return f"{self.nome} - {self.cidade}/{self.estado}" if self.cidade and self.estado else self.nome

    class Meta:
        verbose_name = 'Cartório'
        verbose_name_plural = 'Cartórios'
        ordering = ['tipo', 'estado', 'cidade', 'nome']


class ImportacaoCartorios(models.Model):
    estado = models.CharField(max_length=2)
    data_inicio = models.DateTimeField(auto_now_add=True)
    data_fim = models.DateTimeField(null=True, blank=True)
    total_cartorios = models.IntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[
            ('pendente', 'Pendente'),
            ('em_andamento', 'Em Andamento'),
            ('concluido', 'Concluído'),
            ('erro', 'Erro'),
        ],
        default='pendente'
    )
    erro = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name = 'Importação de Cartórios'
        verbose_name_plural = 'Importações de Cartórios'
        ordering = ['-data_inicio']

    def __str__(self):
        return f"Importação {self.estado} - {self.status}"
