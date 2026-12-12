"""Guarda de identidade registral no CAMINHO DE GRAVAÇÃO do admin (#419, PR B).

``Documento.clean()`` roda na validação do formulário; duas requisições
concorrentes podem validar ambas antes de qualquer gravação e ambas salvar
(2 documentos com a mesma identidade). Este módulo serializa a gravação com
a mesma trava advisory do núcleo (``travar_identidade``) e REVALIDA a
identidade DENTRO dela: duplicata não grava e vira ``messages.error`` —
mesmo padrão que ``DocumentoAdmin.save_model`` já usa para a troca de
cartório (retornar sem salvar; levantar ``ValidationError`` aqui viraria 500).

Recusar, porém, NÃO encerra o fluxo do admin: ``messages.error`` + ``return``
dentro de ``save_model`` não impedem que o Django siga para
``log_addition``/``log_change`` e ``response_add``/``response_change``,
gravando ``LogEntry`` com ``object_id=None`` e respondendo sucesso
(correção r7). A recusa marca ``request._identidade_guard_recusou``; os
overrides de ``log_*``/``response_*`` do mixin checam a flag e cortam esse
fluxo — o usuário volta ao formulário e vê o erro, sem log nem mensagem de
sucesso.

Escopo: só o caminho de gravação do admin. ``Documento.save()``,
``bulk_create``, seeds e migrations continuam sem a guarda.
"""

from django.db import transaction
from django.http import HttpResponseRedirect

from dominial.utils.identidade_lock import travar_identidade


class IdentidadeGuardAdminMixin:
    """Serializa a gravação de ``Documento`` pela identidade registral.

    ``DocumentoAdmin.save_model`` delega a gravação final a
    ``_salvar_sob_guarda_de_identidade``, que adquire a trava advisory
    (tipo + número normalizado + cartório), revalida a duplicidade dentro
    dela e só então grava. Na recusa, marca a request e interrompe o fluxo
    de auditoria/resposta do admin (ver docstring do módulo).
    """

    #: flag na request entre ``save_model`` e ``log_*``/``response_*``.
    FLAG_RECUSA = '_identidade_guard_recusou'

    @staticmethod
    def _identidade_do_documento(obj):
        """``DocumentoIdentidade`` do objeto, ou ``None`` se não compõe uma.

        Prefixo contraditório e afins já foram recusados por
        ``Documento.clean()`` na validação do formulário; aqui ``None`` só
        evita bloquear a gravação de dados que a validação de campo aceita.
        """
        from dominial.utils.documento_identidade_utils import DocumentoIdentidade

        if obj.tipo_id is None or obj.cartorio_id is None or not obj.numero:
            return None
        tipo_nome = getattr(obj.tipo, 'tipo', None)
        if not tipo_nome:
            return None
        try:
            return DocumentoIdentidade(tipo_nome, obj.numero, obj.cartorio_id)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _identidade_duplicada(obj, identidade):
        """Existe OUTRO documento com a mesma identidade registral?"""
        from dominial.models import Documento

        return (
            Documento.objects
            .filter(
                tipo__tipo=identidade.tipo,
                numero_normalizado=identidade.numero_normalizado,
                cartorio_id=identidade.cartorio_id,
            )
            .exclude(pk=obj.pk)
            .exists()
        )

    @staticmethod
    def _identidade_mudou(obj, identidade):
        """Compara a identidade da instância com a identidade persistida."""
        from dominial.models import Documento

        persistida = (
            Documento.objects.filter(pk=obj.pk)
            .values('tipo_id', 'numero_normalizado', 'cartorio_id')
            .first()
        )
        if persistida is None:
            return True
        return (
            persistida['tipo_id'] != obj.tipo_id
            or persistida['cartorio_id'] != obj.cartorio_id
            or persistida['numero_normalizado'] != identidade.numero_normalizado
        )

    def _salvar_sob_guarda_de_identidade(self, request, obj, form, change):
        """Grava sob trava advisory revalidando a identidade dentro dela.

        Chamado no lugar de ``super().save_model`` pelo ``DocumentoAdmin``.
        Duplicata: não grava e devolve erro amigável ao usuário. A MESMA
        regra da Correção 3 vale aqui: na edição, a duplicidade só bloqueia
        quando a tripla de identidade mudou — edições inocentes (livro,
        folha, data, observações) de duplicatas legadas continuam salvando.
        """
        from django.contrib import messages

        # Zera a flag no início do método: nenhuma recusa de um ciclo
        # anterior vaza para ``log_*``/``response_*`` desta request.
        setattr(request, self.FLAG_RECUSA, False)
        identidade = self._identidade_do_documento(obj)
        if identidade is None:
            return super().save_model(request, obj, form, change)
        with transaction.atomic():
            with travar_identidade(
                identidade.tipo,
                identidade.numero_normalizado,
                identidade.cartorio_id,
            ):
                if (
                    (change and not self._identidade_mudou(obj, identidade))
                    or not self._identidade_duplicada(obj, identidade)
                ):
                    return super().save_model(request, obj, form, change)
                # Marca a request ANTES de voltar sem salvar: o Django vai
                # seguir para ``log_addition``/``log_change`` e
                # ``response_add``/``response_change``, e esses overrides
                # cortam esse fluxo (sem LogEntry, sem mensagem de sucesso).
                setattr(request, self.FLAG_RECUSA, True)
                messages.error(
                    request,
                    '❌ Já existe outro documento com esta identidade '
                    'registral (tipo, número e cartório). A gravação foi '
                    'cancelada para evitar uma cópia; edite o documento '
                    'existente em vez de criar outro.',
                )

    def _recusa_da_guarda(self, request):
        """Esta request teve a gravação recusada pela guarda de identidade?"""
        return bool(getattr(request, self.FLAG_RECUSA, False))

    def log_addition(self, request, obj, message=None):
        if self._recusa_da_guarda(request):
            return
        super().log_addition(request, obj, message)

    def log_change(self, request, obj, message=None):
        if self._recusa_da_guarda(request):
            return
        super().log_change(request, obj, message)

    def response_add(self, request, obj, post_url_continue=None):
        if self._recusa_da_guarda(request):
            # Volta ao formulário de criação; a mensagem de erro persiste
            # via messages. Sem changelist, sem ``/None/change/``.
            return HttpResponseRedirect(request.path)
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj):
        if self._recusa_da_guarda(request):
            return HttpResponseRedirect(request.path)
        return super().response_change(request, obj)
