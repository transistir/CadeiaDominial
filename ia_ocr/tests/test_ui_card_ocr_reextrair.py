"""Card "Extrair novamente" no upload digital (renderizado server-side).

Quando o último job do arquivo está em ``extraido`` ou ``revisado``, o card
do arquivo oferece o POST de reextração — a MESMA rota ``extrair_campos_ocr``
— com a MESMA confirmação do banner da revisão. O confirm é inline porque
esta página não carrega o JS da revisão; o polling do card (ocr_card.js)
só roda em pendente/em_execucao, então o form estático não conflita.
"""

from django.urls import reverse

from ia_ocr import estados
from ia_ocr.models import OcrJob

from .factories import criar_job_concluido
from .test_ui_card_ocr_base import CardOcrUploadBase, _atributos, _elementos
from .test_revisao_formulario_reextrair import MENSAGEM_REEXTRAIR

ONSUBMIT = (
    f"if (!confirm('{MENSAGEM_REEXTRAIR}')) return false; "
    "var b = this.querySelector('button'); "
    "if (b) { b.disabled = true; b.textContent = 'Extraindo…'; }"
)


class ReextrairNoCardUploadTest(CardOcrUploadBase):
    def setUp(self):
        self.job = criar_job_concluido(
            self.arquivo, textos=['Texto sintético da página 1'],
            criado_por=self.dono,
        )

    def _status(self, status):
        OcrJob.objects.filter(pk=self.job.pk).update(status=status)

    def _forms_reextrair(self, conteudo):
        """Forms cuja action é a rota de extração do job."""
        forms = _elementos(conteudo, 'form', presentes=('action',))
        return [
            form for form in forms
            if 'texto/extrair-campos/' in _atributos(form).get('action', '')
        ]

    def _url_extrair(self):
        return reverse('extrair_campos_ocr', kwargs={
            'tis_id': self.ti.pk, 'imovel_id': self.imovel.pk,
            'documento_id': self.documento.pk, 'job_id': self.job.job_id,
        })

    def _reextrair_em(self, status):
        self._status(status)
        conteudo = self.pagina().content.decode()

        forms = self._forms_reextrair(conteudo)

        self.assertEqual(len(forms), 1)
        atributos = _atributos(forms[0])
        self.assertEqual(atributos.get('method'), 'post')
        self.assertEqual(atributos.get('action'), self._url_extrair())
        self.assertEqual(atributos.get('onsubmit'), ONSUBMIT)
        self.assertIn('Extrair novamente', conteudo)
        self.assertIn('name="csrfmiddlewaretoken"', conteudo)

    def test_card_mostra_reextrair_em_extraido(self):
        self._reextrair_em(estados.EXTRAIDO)

    def test_card_mostra_reextrair_em_revisado(self):
        self._reextrair_em(estados.REVISADO)

    def test_onsubmit_desabilita_o_botao_somente_depois_do_confirm(self):
        # Cancelar sai com `return false` ANTES de qualquer desabilitar; o
        # botão só fica "Extraindo…" no caminho aceito (duplo clique não
        # reenvia o POST de reextração).
        self._status(estados.EXTRAIDO)
        conteudo = self.pagina().content.decode()

        forms = self._forms_reextrair(conteudo)

        self.assertEqual(len(forms), 1)
        onsubmit = _atributos(forms[0]).get('onsubmit', '')
        self.assertLess(onsubmit.index('!confirm('), onsubmit.index('return false;'))
        self.assertLess(onsubmit.index('return false;'), onsubmit.index('disabled = true'))
        self.assertLess(onsubmit.index('disabled = true'), onsubmit.index('textContent'))

    def test_card_sem_reextrair_fora_de_extraido_e_revisado(self):
        casos = (estados.CONCLUIDO, estados.FALHOU, estados.IMPORTADO)
        for status in casos:
            with self.subTest(status=status):
                self._status(status)
                conteudo = self.pagina().content.decode()

                self.assertEqual(self._forms_reextrair(conteudo), [])
                self.assertNotIn('Extrair novamente', conteudo)

    def test_card_sem_job_nao_tem_reextrair(self):
        self.job.delete()

        conteudo = self.pagina().content.decode()

        self.assertEqual(self._forms_reextrair(conteudo), [])
        self.assertNotIn('Extrair novamente', conteudo)
