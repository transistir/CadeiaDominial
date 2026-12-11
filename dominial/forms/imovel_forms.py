from django import forms
from django.db import transaction
from ..models import Documento, Imovel, Cartorios
from ..services.documento_identidade_service import DocumentoIdentidadeService
from ..services.imovel_documento_service import ImovelDocumentoService
from ..services.lancamento_documento_service import LancamentoDocumentoService
from ..utils.documento_identidade_utils import normalizar_numero_documento
from ..utils.segregacao_utils import MENSAGEM_CARTORIO_SO_SUPERUSER
from ..managers import documentos_for_user, usuario_ve_tudo


class ImovelForm(forms.ModelForm):
    proprietario_nome = forms.CharField(
        label='Nome do Proprietário',
        required=False,  # Agora opcional, pois você vai validar manualmente depois
        max_length=255,  # Limite máximo para o nome
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'id': 'id_proprietario_nome',
            'maxlength': '255',
            'placeholder': 'Digite o nome completo do proprietário'
        })
    )
    proprietario = forms.CharField(
        required=False,
        widget=forms.HiddenInput()
    )

    estado = forms.ChoiceField(
        choices=[('', 'Selecione um estado')] + [
            ('AC', 'Acre'), ('AL', 'Alagoas'), ('AM', 'Amazonas'), ('AP', 'Amapá'),
            ('BA', 'Bahia'), ('CE', 'Ceará'), ('DF', 'Distrito Federal'),
            ('ES', 'Espírito Santo'), ('GO', 'Goiás'), ('MA', 'Maranhão'),
            ('MG', 'Minas Gerais'), ('MS', 'Mato Grosso do Sul'), ('MT', 'Mato Grosso'),
            ('PA', 'Pará'), ('PB', 'Paraíba'), ('PE', 'Pernambuco'), ('PI', 'Piauí'),
            ('PR', 'Paraná'), ('RJ', 'Rio de Janeiro'), ('RN', 'Rio Grande do Norte'),
            ('RO', 'Rondônia'), ('RR', 'Roraima'), ('RS', 'Rio Grande do Sul'),
            ('SC', 'Santa Catarina'), ('SE', 'Sergipe'), ('SP', 'São Paulo'),
            ('TO', 'Tocantins')
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    cidade = forms.CharField(
        required=True,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    cartorio = forms.ModelChoiceField(
        queryset=Cartorios.objects.all(),
        required=True,
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Imovel
        fields = ['nome', 'matricula', 'tipo_documento_principal', 'observacoes', 'cartorio']
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control'}),
            'matricula': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo_documento_principal': forms.Select(attrs={'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        nome = cleaned_data.get('proprietario_nome')
        proprietario = cleaned_data.get('proprietario')

        # Se usuário digitou nome mas não selecionou uma pessoa existente
        if not proprietario:
            # Validação extra se quiser
            if not nome:
                raise forms.ValidationError('É obrigatório informar o nome do proprietário.')

        # A identidade registral completa é tipo + matrícula (número) + cartório.
        # A mesma matrícula pode existir em cartórios diferentes ou com tipos
        # diferentes no mesmo cartório; só a identidade completa deve ser única.
        matricula = cleaned_data.get('matricula')
        cartorio = cleaned_data.get('cartorio')
        tipo_documento_principal = cleaned_data.get('tipo_documento_principal')

        if matricula and cartorio and tipo_documento_principal:
            try:
                matricula_normalizada = normalizar_numero_documento(
                    matricula,
                    tipo_documento_principal,
                )
            except (TypeError, ValueError) as erro:
                self.add_error('matricula', str(erro))
                return cleaned_data

            queryset = Imovel.objects.filter(
                matricula_normalizada=matricula_normalizada,
                cartorio=cartorio,
                tipo_documento_principal=tipo_documento_principal,
            )
            if self.instance and self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                self.add_error(
                    'matricula',
                    f'Já existe um imóvel com esta identidade (tipo, matrícula e '
                    f'cartório) no cartório "{cartorio.nome}".'
                )

            # Identidade de DOCUMENTO existente (#419): um documento com a
            # mesma identidade registral pode já pertencer a outra cadeia.
            # A criação avisa (o service adota o documento); a edição que
            # muda a identidade para um documento de outro imóvel é recusada.
            self.aviso_reaproveitamento = None
            if not self.has_error('matricula'):
                self._validar_documento_existente(
                    matricula_normalizada, cartorio, tipo_documento_principal,
                )

        # Sincronização de cartório com o documento principal (#210): só se
        # aplica à edição de um imóvel existente cujo cartório mudou.
        self.cartorio_mudou = False
        if self.instance and self.instance.pk and cartorio:
            cartorio_mudou = cartorio.pk != self.instance.cartorio_id
            # D4 (#132, C7): alteração de cartório restrita ao superuser
            if cartorio_mudou and not usuario_ve_tudo(self.user):
                self.add_error('cartorio', MENSAGEM_CARTORIO_SO_SUPERUSER)
                return cleaned_data
            matricula_mudou = matricula is not None and matricula != self.instance.matricula
            tipo_mudou = (
                tipo_documento_principal is not None
                and tipo_documento_principal != self.instance.tipo_documento_principal
            )
            if cartorio_mudou and (matricula_mudou or tipo_mudou):
                raise forms.ValidationError(
                    'Não é possível trocar o cartório e editar a matrícula ou o '
                    'tipo do documento principal na mesma edição. Troque o '
                    'cartório separadamente da matrícula/tipo do documento.'
                )
            if cartorio_mudou:
                self.cartorio_mudou = True
                ImovelDocumentoService.validar_troca_cartorio(self.instance, cartorio)

        return cleaned_data

    def _escopo_documentos(self):
        if self.user is not None:
            return documentos_for_user(self.user)
        return Documento.objects.all()

    def _identidade_nao_mudou(self, tipo_documento_principal, matricula_normalizada, cartorio):
        instance = self.instance
        if not (instance and instance.pk):
            return False
        if (
            instance.tipo_documento_principal != tipo_documento_principal
            or instance.cartorio_id != cartorio.pk
        ):
            return False
        try:
            matricula_instancia = normalizar_numero_documento(
                instance.matricula, instance.tipo_documento_principal,
            )
        except (TypeError, ValueError):
            return False
        return matricula_instancia == matricula_normalizada

    def _validar_documento_existente(
        self, matricula_normalizada, cartorio, tipo_documento_principal,
    ):
        """#419: compara a identidade informada com documentos existentes.

        Criação: documento ancestral de outra cadeia não bloqueia — só expõe
        ``aviso_reaproveitamento`` (o service adota o documento). Documento
        que é matrícula atual de outro imóvel, ou identidade ambígua, bloqueia.
        Edição: bloqueia quando a identidade MUDOU para um documento de outro
        imóvel (ou ambígua); sem mudança de identidade, não bloqueia (#212).
        """
        resultado = DocumentoIdentidadeService.resolver_por_dados(
            tipo=tipo_documento_principal,
            numero=matricula_normalizada,
            cartorio_id=cartorio.pk,
            queryset=self._escopo_documentos(),
        )
        if resultado.status == 'nao_encontrado':
            return

        if resultado.status == 'ambiguo':
            if not self._identidade_nao_mudou(
                tipo_documento_principal, matricula_normalizada, cartorio,
            ):
                self.add_error(
                    'matricula',
                    f'Existem {len(resultado.candidatos)} documentos com esta '
                    'identidade registral (tipo, matrícula e cartório); não é '
                    'possível salvar com essa ambiguidade.',
                )
            return

        documento = resultado.documento
        eh_criacao = not (self.instance and self.instance.pk)
        identidade_nao_mudou = self._identidade_nao_mudou(
            tipo_documento_principal, matricula_normalizada, cartorio,
        )

        if eh_criacao:
            if LancamentoDocumentoService._eh_matricula_atual_do_imovel(documento):
                self.add_error(
                    'matricula',
                    'Já existe um imóvel com esta matrícula/documento.',
                )
                return
            total_lancamentos = documento.lancamentos.count()
            plural = '' if total_lancamentos == 1 else 's'
            self.aviso_reaproveitamento = (
                f'O documento {documento.numero} já existe na cadeia do imóvel '
                f'"{documento.imovel.nome}" e será reaproveitado com '
                f'{total_lancamentos} lançamento{plural}.'
            )
            return

        # Edição: só bloqueia quando a identidade mudou para um documento
        # que pertence a outro imóvel (sem mudança, não piora #212).
        if identidade_nao_mudou:
            return
        if documento.imovel_id != self.instance.pk:
            self.add_error(
                'matricula',
                f'O documento {documento.numero} já pertence ao imóvel '
                f'"{documento.imovel.nome}"; não é possível adotar esta '
                'identidade de documento para este imóvel.',
            )

    def save(self, commit=True):
        # `save(commit=False)` seguido de um save manual do `instance` PULA
        # a sincronização abaixo. Quem fizer isso precisa chamar
        # `ImovelDocumentoService.sincronizar_cartorio_documento_principal`
        # na mesma transação do save (é o que as views fazem hoje).
        instance = super().save(commit=False)
        self.sincronizacao_aviso = None
        if commit:
            with transaction.atomic():
                instance.save()
                if getattr(self, 'cartorio_mudou', False):
                    self.sincronizacao_aviso = (
                        ImovelDocumentoService.sincronizar_cartorio_documento_principal(
                            instance, user=self.user
                        )
                    )
        return instance

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        
        # Preencher campos customizados
        instance = kwargs.get('instance')
        if instance:
            if instance.proprietario:
                self.fields['proprietario_nome'].initial = instance.proprietario.nome
            if hasattr(instance, 'cartorio') and instance.cartorio:
                self.fields['cartorio'].initial = instance.cartorio
            # Estado e cidade
            if hasattr(instance, 'cartorio') and instance.cartorio:
                if instance.cartorio.estado:
                    self.fields['estado'].initial = instance.cartorio.estado
                    # Popular cidades do estado
                    cidades_estado = Cartorios.objects.filter(
                        estado=instance.cartorio.estado
                    ).values_list('cidade', 'cidade').distinct().order_by('cidade')
                    self.fields['cidade'].choices = [('', 'Selecione uma cidade')] + list(cidades_estado)
                if instance.cartorio.cidade:
                    self.fields['cidade'].initial = instance.cartorio.cidade
                    # Filtrar cartórios pela cidade
                    cartorios_cidade = Cartorios.objects.filter(
                        estado=instance.cartorio.estado,
                        cidade=instance.cartorio.cidade
                    ).order_by('nome')
                    self.fields['cartorio'].queryset = cartorios_cidade
        
        # Se há dados do POST (formulário com erro), carregar choices da cidade
        if self.data:  # Se há dados do POST
            estado_post = self.data.get('estado')
            if estado_post:
                # Popular cidades do estado do POST
                cidades_estado = Cartorios.objects.filter(
                    estado=estado_post
                ).values_list('cidade', 'cidade').distinct().order_by('cidade')
                self.fields['cidade'].choices = [('', 'Selecione uma cidade')] + list(cidades_estado)
                
                # Se há cidade no POST, filtrar cartórios
                cidade_post = self.data.get('cidade')
                if cidade_post:
                    cartorios_cidade = Cartorios.objects.filter(
                        estado=estado_post,
                        cidade=cidade_post
                    ).order_by('nome')
                    self.fields['cartorio'].queryset = cartorios_cidade
