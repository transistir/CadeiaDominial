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
from ..services.documento_identidade_service import DocumentoIdentidadeService
from ..utils.documento_identidade_utils import (
    PREFIXOS_POR_TIPO,
    normalizar_numero_documento,
)
from ..utils.identidade_lock import travar_identidade

# D1/D3 (#132): mensagem genérica para identidade registral existente FORA do
# escopo do usuário — sem IDs, números, imóveis ou TIs (não vaza existência).
ERRO_IDENTIDADE_EM_OUTRO_ESCOPO = (
    'Já existe um documento com esta identidade registral em outro escopo '
    'de acesso. Solicite ao administrador.'
)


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
    def criar_documento_matricula_automatico(imovel, user=None, documentos_queryset=None):
        """Garante o documento principal do imóvel, adotando-o se já existir (#419).

        O documento é do tipo declarado em ``Imovel.tipo_documento_principal``
        (matrícula ou transcrição); se o tipo estiver ausente ou for inválido,
        cai no default ``'matricula'``. ``Imovel.matricula`` é o campo genérico
        do número — o prefixo (``M``/``T``) é acrescentado aqui quando
        necessário, usando ``normalizar_numero_documento``.

        Antes de criar, resolve a identidade registral (tipo + número +
        cartório) com ``DocumentoIdentidadeService`` dentro de uma trava
        advisory. A trava serializa apenas ESTE caminho
        (``criar_documento_matricula_automatico``): os demais caminhos de
        criação/resolução de documento são do PR B e a constraint global de
        identidade é do PR D — a garantia é parcial até ambos existirem.
        Se um documento com a mesma identidade já existir:
        - do próprio imóvel → devolvido sem alterações (idempotente);
        - matrícula atual de outro imóvel → ``ValidationError``;
        - em outra TI → ``ValidationError`` (não há adoção cross-TI);
        - ancestral de outra cadeia da MESMA TI → adotado: muda o imóvel
          dono, registra ``DocumentoImportado`` da cadeia de origem e
          invalida os caches dos dois imóveis no commit da transação.
          Lançamentos, pessoas, origens, PDFs e os campos de conteúdo do
          documento não mudam.
        Só cria um documento novo quando a identidade não existe — e, se a
        criação colidir (corrida), re-resolve uma vez e adota. Se a
        identidade existe FORA do escopo do usuário (D1/D3 do #132, checagem
        booleana global antes de criar e no re-resolve da corrida), bloqueia
        com mensagem genérica em vez de criar uma cópia cross-TI.

        ``DocumentoImportado`` é criado como RASTRO do reaproveitamento: não
        concede acesso ao imóvel de origem nem participa da guarda de
        exclusão de documentos (ver ``signals.py``).

        Args:
            imovel: Imóvel para garantir o documento principal
            user: usuário para escopo de segregação e autoria do rastro
            documentos_queryset: escopo explícito (vence sobre ``user``)

        Returns:
            Documento: documento principal do imóvel (criado ou adotado)

        Raises:
            ValidationError: quando ``imovel.cartorio_id`` está ausente (#114),
                quando a identidade está ambígua, quando o documento é a
                matrícula atual de outro imóvel, está em outra TI, existe
                fora do escopo do usuário (mensagem genérica, sem IDs),
                quando haveria usuários com acesso direto legado ao imóvel
                de origem que perderiam o acesso, ou quando a criação colide
                sem documento resolvível.
            ValueError: quando o número é vazio, contradiz o prefixo do tipo
                ou contém apenas o prefixo. A exceção sobe sem captura —
                callers que precisam tratar devem envolvê-la em ``try``.
        """
        from ..models import DocumentoTipo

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

        # Normaliza o número (strip + validação de prefixo) e acrescenta
        # o prefixo do tipo. ValueError de número vazio, prefixo
        # contraditório ou só prefixo sobem sem captura.
        numero_normalizado = normalizar_numero_documento(imovel.matricula, tipo)
        numero_documento = f'{PREFIXOS_POR_TIPO[tipo]}{numero_normalizado}'

        tipo_obj = DocumentoTipo.objects.get_or_create(tipo=tipo)[0]
        rotulo = tipo_obj.get_tipo_display()

        escopo = LancamentoDocumentoService._resolver_escopo(
            user=user, documentos_queryset=documentos_queryset,
        )

        with transaction.atomic():
            with travar_identidade(tipo, numero_normalizado, imovel.cartorio_id):
                resultado = DocumentoIdentidadeService.resolver_por_dados(
                    tipo=tipo,
                    numero=numero_normalizado,
                    cartorio_id=imovel.cartorio_id,
                    queryset=escopo,
                )

                if resultado.status == 'ambiguo':
                    raise ValidationError(
                        f'Existem {len(resultado.candidatos)} documentos com esta '
                        'identidade registral (tipo, número e cartório). A '
                        'operação foi interrompida para evitar ambiguidade.'
                    )
                if resultado.status == 'encontrado':
                    return LancamentoDocumentoService._adotar_documento_existente(
                        resultado.documento, imovel, user,
                        tipo, numero_normalizado,
                    )

                # nao_encontrado no escopo: pode ser "não existe" ou
                # "existe FORA do escopo do usuário" (ex.: documento em
                # outra TI). D1/D3 do #132 — sem a checagem global booleana,
                # o serviço criaria uma cópia cross-TI que a constraint
                # por-imóvel de produção aceita (mecanismo do bug #419).
                if identidade_existe_fora_do_escopo(
                    escopo,
                    tipo=tipo,
                    numero_normalizado=numero_normalizado,
                    cartorio_id=imovel.cartorio_id,
                ):
                    raise ValidationError(ERRO_IDENTIDADE_EM_OUTRO_ESCOPO)

                # Origem realmente inexistente: cria como sempre criou
                # (#230/#120). A cópia pode colidir com a constraint de
                # identidade em uma corrida — nesse caso re-resolve uma vez
                # e adota.
                try:
                    with transaction.atomic():
                        return LancamentoDocumentoService._criar_documento(
                            imovel, tipo_obj, numero_documento, rotulo,
                        )
                except IntegrityError:
                    resultado = DocumentoIdentidadeService.resolver_por_dados(
                        tipo=tipo,
                        numero=numero_normalizado,
                        cartorio_id=imovel.cartorio_id,
                        queryset=escopo,
                    )
                    if resultado.status == 'encontrado':
                        return LancamentoDocumentoService._adotar_documento_existente(
                            resultado.documento, imovel, user,
                            tipo, numero_normalizado,
                        )
                    # A corrida pode ter sido com outra TI: a re-resolução
                    # no escopo não encontra, e a cópia criada colidiu.
                    if identidade_existe_fora_do_escopo(
                        escopo,
                        tipo=tipo,
                        numero_normalizado=numero_normalizado,
                        cartorio_id=imovel.cartorio_id,
                    ):
                        raise ValidationError(ERRO_IDENTIDADE_EM_OUTRO_ESCOPO)
                    raise ValidationError(
                        'Não foi possível criar o documento principal: a '
                        'identidade registral já está em uso.'
                    )

    @staticmethod
    def _criar_documento(imovel, tipo_obj, numero_documento, rotulo):
        """Criação legada do documento principal (#230/#120) — campos intactos."""
        return Documento.objects.create(
            imovel=imovel,
            tipo=tipo_obj,
            numero=numero_documento,
            data=timezone.localdate(),
            data_presumida=True,
            cartorio_id=imovel.cartorio_id,
            livro='0',  # Valor padrão, será atualizado pelo primeiro lançamento
            folha='0',  # Valor padrão, será atualizado pelo primeiro lançamento
            origem=f'{rotulo} atual do imóvel',
            observacoes=(
                f'Documento de {rotulo.lower()} criado automaticamente '
                'para iniciar a cadeia dominial'
            ),
        )

    @staticmethod
    def _adotar_documento_existente(documento, imovel, user, tipo, numero_normalizado):
        """Revalida sob trava e adota (ou recusa) o documento encontrado (#419)."""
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
            or documento.cartorio_id != imovel.cartorio_id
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
