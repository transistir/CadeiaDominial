"""
Service especializado para operações com documentos relacionados a lançamentos
"""

from functools import partial

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..managers import (
    documentos_for_user,
    documentos_no_escopo,
    identidade_existe_fora_do_escopo,
)
from ..models import Documento, DocumentoImportado, Imovel, UserImovel
from ..services.cache_service import CacheService
from ..services.documento_identidade_service import (
    DocumentoIdentidadeService,
    IdentidadeAmbiguaError,
    IdentidadeForaDoEscopoError,
)
from ..utils.documento_identidade_utils import (
    PREFIXOS_POR_TIPO,
    DocumentoIdentidade,
    normalizar_numero_documento,
)
from ..utils.identidade_lock import travar_identidade

class LancamentoDocumentoService:
    """
    Service para operações com documentos relacionados a lançamentos
    """

    @staticmethod
    def obter_documento_ativo(imovel, documento_id=None):
        """
        Obtém o documento ativo do imóvel

        Args:
            imovel: Imóvel para buscar o documento
            documento_id: ID específico do documento (opcional)

        Returns:
            Documento: Documento ativo ou None se não encontrado
        """
        if documento_id:
            return Documento.objects.get(id=documento_id, imovel=imovel)
        # Retorna o documento mais recente como ativo
        return imovel.documentos.order_by('-data', '-id').first()

    @staticmethod
    def _resolver_escopo(user=None, documentos_queryset=None):
        """Resolve o escopo de documentos da criação automática (#419).

        Queryset explícito vence; senão ``documentos_for_user(user)``; sem
        nenhum dos dois, escopo global (assinatura legada, sem segregação).
        """
        if documentos_queryset is not None:
            return documentos_no_escopo(documentos_queryset)
        if user is not None:
            return documentos_for_user(user)
        return Documento.objects.all()

    @staticmethod
    def _eh_matricula_atual_do_imovel(documento):
        """True se o documento carrega a identidade registral atual do imóvel
        em que está (tipo + número + cartório = matrícula atual do imóvel).

        Requer ``documento.tipo`` e ``documento.imovel`` carregados (o
        resolvedor já traz os dois via ``select_related``).
        """
        imovel = documento.imovel
        if imovel is None or imovel.pk is None:
            return False
        return (
            documento.tipo.tipo == imovel.tipo_documento_principal
            and documento.numero_normalizado == imovel.matricula_normalizada
            and documento.cartorio_id == imovel.cartorio_id
        )

    @staticmethod
    def obter_ou_criar_documento(
        imovel, tipo, numero, cartorio, *, user=None,
        documentos_queryset=None, adotar_como_matricula_atual=False,
        dados_criacao=None,
    ):
        """Primitivo único de obtenção/criação pela identidade registral (#419, PR B).

        Resolve (tipo + número normalizado + cartório) sob a trava advisory
        de identidade e, se não existir, cria um documento com os campos
        atuais, aceitando extras em ``dados_criacao`` (ex.: livro/folha/
        origem/observacoes). Nunca duplica a identidade e nunca cria uma
        cópia cross-TI (D1/D3 do #132).

        - ``numero``: número CRU (com ou sem prefixo M/T); normalizado aqui.
        - ``cartorio``: instância de ``Cartorios`` (usa ``cartorio.pk``).
        - ``adotar_como_matricula_atual=True`` → encontrado ADOTA (move
          ``Documento.imovel``) como no PR A; ``False`` → reaproveita SEM
          mover (compartilhamento do documento entre cadeias).

        Devolve o ``Documento`` (criado, adotado ou reaproveitado).

        Raises:
            ValidationError: identidade ambígua, existe fora do escopo do
                usuário, criação colide sem documento resolvível, ou (na
                adoção) os bloqueios do PR A.
            ValueError: número inválido (vazio, prefixo contraditório ou só
                prefixo). Sobe sem captura.
        """
        try:
            return LancamentoDocumentoService._obter_ou_criar_documento(imovel, tipo, numero, cartorio, user=user, documentos_queryset=documentos_queryset, adotar_como_matricula_atual=adotar_como_matricula_atual, dados_criacao=dados_criacao)
        except (IdentidadeAmbiguaError, IdentidadeForaDoEscopoError) as exc_identidade:
            raise ValidationError(*exc_identidade.args)

    @staticmethod
    def _obter_ou_criar_documento(
        imovel, tipo, numero, cartorio, *, user=None,
        documentos_queryset=None, adotar_como_matricula_atual=False,
        dados_criacao=None, criar=None, retornar_criado=False,
    ):
        """Núcleo: resolve + trava + checa escopo + cria + retry (#419, PR B).

        ``criar`` injeta a criação (default ``_criar_documento``);
        ``retornar_criado`` devolve ``(documento, criado)``. Levanta
        ``IdentidadeAmbiguaError``/``IdentidadeForaDoEscopoError``.
        """
        from ..models import DocumentoTipo

        identidade = DocumentoIdentidade(tipo, numero, cartorio.pk)
        numero_normalizado = identidade.numero_normalizado
        if numero_normalizado[:1].upper() in ('M', 'T'):
            raise ValueError('Número de documento inválido.')

        numero_documento = f'{PREFIXOS_POR_TIPO[tipo]}{numero_normalizado}'

        tipo_obj = DocumentoTipo.objects.get_or_create(tipo=tipo)[0]
        rotulo = tipo_obj.get_tipo_display()

        if criar is None:
            criar = LancamentoDocumentoService._criar_documento

        escopo = LancamentoDocumentoService._resolver_escopo(user=user, documentos_queryset=documentos_queryset)

        def _devolver(documento, criado):
            return (documento, criado) if retornar_criado else documento

        with transaction.atomic():
            with travar_identidade(tipo, numero_normalizado, identidade.cartorio_id):
                resultado = DocumentoIdentidadeService.resolver(identidade, queryset=escopo)

                if resultado.status == 'ambiguo':
                    raise IdentidadeAmbiguaError(
                        f'Existem {len(resultado.candidatos)} documentos com esta '
                        'identidade registral (tipo, número e cartório). A '
                        'operação foi interrompida para evitar ambiguidade.'
                    )
                if resultado.status == 'encontrado':
                    if adotar_como_matricula_atual:
                        return _devolver(LancamentoDocumentoService._adotar_documento_existente(resultado.documento, imovel, user, tipo, numero_normalizado, cartorio), False)
                    # Compartilhamento: reaproveita SEM mover ``Documento.imovel``.
                    return _devolver(resultado.documento, False)

                # nao_encontrado no escopo: "não existe" ou "existe FORA do
                # escopo do usuário" (D1/D3 do #132).
                if identidade_existe_fora_do_escopo(escopo, tipo=tipo, numero_normalizado=numero_normalizado, cartorio_id=identidade.cartorio_id):
                    raise IdentidadeForaDoEscopoError()

                try:
                    with transaction.atomic():
                        return _devolver(criar(imovel, tipo_obj, numero_documento, rotulo, cartorio, dados_criacao), True)
                except IntegrityError:
                    resultado = DocumentoIdentidadeService.resolver(identidade, queryset=escopo)
                    if resultado.status == 'encontrado':
                        if adotar_como_matricula_atual:
                            return _devolver(LancamentoDocumentoService._adotar_documento_existente(resultado.documento, imovel, user, tipo, numero_normalizado, cartorio), False)
                        return _devolver(resultado.documento, False)
                    if identidade_existe_fora_do_escopo(escopo, tipo=tipo, numero_normalizado=numero_normalizado, cartorio_id=identidade.cartorio_id):
                        raise IdentidadeForaDoEscopoError()
                    raise ValidationError(
                        'Não foi possível criar o documento principal: a '
                        'identidade registral já está em uso.'
                    )

    @staticmethod
    def obter_ou_criar_documento_card(imovel, tipo, numero, cartorio, user):
        """Card da cadeia: obtém/cria e informa se reaproveitou (#419, PR B).

        Devolve ``(documento, reaproveitado)``. Quando a identidade do card é
        a matrícula atual do imóvel (tipo + número normalizado + cartório do
        imóvel), o card ADOTA pelo mecanismo do PR A — move
        ``Documento.imovel`` e devolve ``reaproveitado=False`` (o imóvel
        ganhou seu documento principal). Documento ancestral continua
        reaproveitando SEM mover (``reaproveitado=True``). Os campos de
        criação do card (livro/folha/origem/observações) ficam aqui.
        """
        dados_criacao = {
            'livro': '1',
            'folha': '1',
            'origem': f'Criado automaticamente a partir de origem: {numero}',
            'observacoes': (
                f'Documento criado automaticamente ao clicar no card de origem '
                f'"{numero}". Cartório determinado baseado na posição na cadeia '
                f'dominial: {"primeiro documento (matrícula atual)" if numero == imovel.matricula else "documento subsequente (origem do início da matrícula)"}.'
            ),
        }
        adotar_como_matricula_atual = (
            tipo == imovel.tipo_documento_principal
            and normalizar_numero_documento(numero, tipo) == imovel.matricula_normalizada
            and cartorio.pk == imovel.cartorio_id
        )
        try:
            documento, criado = LancamentoDocumentoService._obter_ou_criar_documento(
                imovel, tipo, numero, cartorio, user=user,
                adotar_como_matricula_atual=adotar_como_matricula_atual,
                dados_criacao=dados_criacao,
                retornar_criado=True,
            )
        except IdentidadeAmbiguaError as exc_ambigua:
            raise ValidationError(*exc_ambigua.args)
        except IdentidadeForaDoEscopoError as exc_fora:
            raise ValidationError(*exc_fora.args)
        return documento, (not criado) and (not adotar_como_matricula_atual)

    @staticmethod
    def criar_documento_matricula_automatico(imovel, user=None, documentos_queryset=None):
        """Garante o documento principal do imóvel, adotando-o se já existir (#419).

        Delega ao primitivo único ``obter_ou_criar_documento`` com
        ``adotar_como_matricula_atual=True``, preservando a adoção do PR A
        (move ``Documento.imovel`` quando o documento é ancestral de outra
        cadeia da mesma TI) e as mensagens/erros atuais.
        """
        # Guard #114: ler SOMENTE ``cartorio_id`` — nunca ``imovel.cartorio``
        # (RelatedObjectDoesNotExist herda de AttributeError e seria engolida
        # por getattr/hasattr).
        if not imovel.cartorio_id:
            raise ValidationError(
                'Cartório é obrigatório para criar o documento principal do imóvel.'
            )

        # Tipo do documento: se o declarado estiver em PREFIXOS_POR_TIPO,
        # usa-o; senão, cai no default 'matricula'.
        tipo_declarado = imovel.tipo_documento_principal
        tipo = tipo_declarado if tipo_declarado in PREFIXOS_POR_TIPO else 'matricula'

        return LancamentoDocumentoService.obter_ou_criar_documento(
            imovel, tipo, imovel.matricula, imovel.cartorio,
            user=user,
            documentos_queryset=documentos_queryset,
            adotar_como_matricula_atual=True,
        )

    @staticmethod
    def _criar_documento(imovel, tipo_obj, numero_documento, rotulo,
                         cartorio=None, dados_criacao=None):
        """Criação legada do documento principal (#230/#120) — campos intactos.

        ``cartorio`` (opcional) substitui ``imovel.cartorio_id`` como cartório
        do documento; ``dados_criacao`` (opcional) sobrescreve campos extras
        (ex.: livro/folha/origem/observacoes) usados pelo card e pela origem.
        """
        invalidos = set(dados_criacao or {}) - {
            'livro', 'folha', 'origem', 'observacoes', 'data',
            'data_presumida', 'classificacao_fim_cadeia', 'sigla_patrimonio_publico',
        }
        if invalidos:
            raise ValueError(f'Campo(s) inválido(s) em dados_criacao: {", ".join(sorted(invalidos))}.')
        campos = {
            'imovel': imovel,
            'tipo': tipo_obj,
            'numero': numero_documento,
            'data': timezone.localdate(),
            'data_presumida': True,
            'cartorio_id': cartorio.pk if cartorio is not None else imovel.cartorio_id,
            'livro': '0',  # Valor padrão, será atualizado pelo primeiro lançamento
            'folha': '0',  # Valor padrão, será atualizado pelo primeiro lançamento
            'origem': f'{rotulo} atual do imóvel',
            'observacoes': (
                f'Documento de {rotulo.lower()} criado automaticamente '
                'para iniciar a cadeia dominial'
            ),
        }
        if dados_criacao:
            campos.update(dados_criacao)
        return Documento.objects.create(**campos)

    @staticmethod
    def _adotar_documento_existente(documento, imovel, user, tipo, numero_normalizado, cartorio):
        """Revalida sob trava e adota (ou recusa) o documento encontrado (#419)."""
        # Adoção como matrícula atual exige o cartório do próprio imóvel
        # (#419, PR B): a identidade da matrícula atual é (tipo, número,
        # cartório do imóvel) — cartório diferente é violação de contrato,
        # não "identidade mudou".
        if cartorio.pk != imovel.cartorio_id:
            raise ValidationError(
                'A matrícula atual do imóvel deve usar o cartório do imóvel.'
            )
        # Lock da linha + revalidação: sob a trava advisory nenhuma outra
        # transação de identidade pode ter mudado este documento, mas o
        # snapshot do resolvedor pode ser anterior à nossa trava.
        documento = (
            Documento.objects.select_for_update()
            .select_related('tipo', 'imovel', 'cartorio')
            .get(pk=documento.pk)
        )
        if (
            documento.tipo.tipo != tipo
            or documento.numero_normalizado != numero_normalizado
            or documento.cartorio_id != cartorio.pk
        ):
            raise ValidationError(
                'A identidade do documento mudou durante a operação; '
                'nenhuma alteração foi feita.'
            )

        if documento.imovel_id == imovel.pk:
            return documento  # já é o documento deste imóvel (idempotente)

        if LancamentoDocumentoService._eh_matricula_atual_do_imovel(documento):
            raise ValidationError(
                'Já existe um imóvel com esta matrícula/documento; o documento '
                'atual de outro imóvel não pode ser reaproveitado.'
            )

        if documento.imovel.terra_indigena_id_id != imovel.terra_indigena_id_id:
            raise ValidationError(
                'Documento existe em outra TI; o reaproveitamento automático '
                'só é permitido dentro da mesma Terra Indígena.'
            )

        # Perda de acesso legado (#419): usuários atribuídos diretamente ao
        # imóvel de origem por UserImovel (legado temporário, sem TI) que não
        # tenham acesso ao imóvel de destino perderiam a visibilidade do
        # documento com a mudança de dono. A adoção é recusada sem mover nada.
        vinculos = (
            UserImovel.objects.filter(imovel=documento.imovel)
            .exclude(user__is_superuser=True)
            .select_related('user')
        )
        for vinculo in vinculos:
            if not Imovel.objects.for_user(vinculo.user).filter(pk=imovel.pk).exists():
                raise ValidationError(
                    'Há usuários com acesso direto ao imóvel de origem que perderiam '
                    'o acesso ao documento. Ajuste as atribuições de acesso antes de '
                    'reaproveitar.'
                )

        imovel_origem = documento.imovel
        documento.imovel = imovel
        documento.save(update_fields=['imovel'])
        # Rastro do reaproveitamento: não concede acesso ao imóvel de origem
        # nem participa da guarda de exclusão de documentos (signals.py).
        DocumentoImportado.objects.get_or_create(
            documento=documento,
            imovel_origem=imovel_origem,
            defaults={
                'importado_por': user if getattr(user, 'is_authenticated', False) else None,
            },
        )
        # Invalidar no COMMIT: invalidar antes do commit recarregaria o cache
        # com o estado pré-adoção se a transação rolasse back.
        transaction.on_commit(partial(LancamentoDocumentoService._invalidar_caches, imovel_origem.pk))
        transaction.on_commit(partial(LancamentoDocumentoService._invalidar_caches, imovel.pk))
        return documento

    @staticmethod
    def _invalidar_caches(imovel_id):
        """Invalida os caches derivados do imóvel (documentos e tronco)."""
        CacheService.invalidate_documentos_imovel(imovel_id)
        CacheService.invalidate_tronco_principal(imovel_id)

    @staticmethod
    def obter_documentos_por_imovel(imovel):
        """
        Obtém todos os documentos de um imóvel

        Args:
            imovel: Imóvel para buscar os documentos

        Returns:
            QuerySet: Documentos do imóvel
        """
        return imovel.documentos.all().order_by('-data', 'tipo', 'numero', '-id')
