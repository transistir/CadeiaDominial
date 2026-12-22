"""Card "Extrair novamente" no upload digital (renderizado server-side).

Quando o último job do arquivo está em ``extraido`` ou ``revisado``, o card
do arquivo oferece o POST de reextração — a MESMA rota ``extrair_campos_ocr``
— com a MESMA confirmação do banner da revisão. O confirm é inline porque
esta página não carrega o JS da revisão; o polling do card (ocr_card.js)
só roda em pendente/em_execucao, então o form estático não conflita.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from django.urls import reverse

from ia_ocr import estados
from ia_ocr.models import OcrJob

from .factories import criar_job_concluido
from .test_ui_card_ocr_base import CardOcrUploadBase, _atributos, _elementos
from .test_revisao_formulario_reextrair import MENSAGEM_REEXTRAIR

ONSUBMIT = (
    "var b = this.querySelector('button'); "
    "if (b && b.disabled) return false; "
    f"if (!confirm('{MENSAGEM_REEXTRAIR}')) return false; "
    "if (b) { b.disabled = true; b.textContent = 'Extraindo…'; }"
)

# Harness Node que EXECUTA o onsubmit renderizado (chegado pelo stdin).
HARNESS_ONSUBMIT = (
    Path(__file__).resolve().parent / 'js' / 'ocr_card_reextrair_onsubmit.test.js'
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
        # O botão é conferido ANTES do confirm: segundo envio com ele já
        # desabilitado sai sem reabrir o confirm nem reenviar; cancelar sai
        # com `return false` ANTES de qualquer desabilitar; o botão só fica
        # "Extraindo…" no caminho aceito (duplo clique não reenvia o POST).
        self._status(estados.EXTRAIDO)
        conteudo = self.pagina().content.decode()

        forms = self._forms_reextrair(conteudo)

        self.assertEqual(len(forms), 1)
        onsubmit = _atributos(forms[0]).get('onsubmit', '')
        self.assertIn('if (b && b.disabled) return false;', onsubmit)
        self.assertLess(onsubmit.index('b.disabled)'), onsubmit.index('!confirm('))
        self.assertLess(onsubmit.index('!confirm('), onsubmit.index('disabled = true'))
        self.assertLess(onsubmit.index('disabled = true'), onsubmit.index('textContent'))

    def test_onsubmit_renderizado_se_comporta_como_prometido(self):
        # O comportamento prometido pelo atributo, EXECUTADO: o harness Node
        # recebe o onsubmit renderizado pelo stdin e o roda contra um DOM à
        # mão nos caminhos em voo / cancelado / aceito.
        self._status(estados.EXTRAIDO)
        conteudo = self.pagina().content.decode()

        forms = self._forms_reextrair(conteudo)

        self.assertEqual(len(forms), 1)
        onsubmit = _atributos(forms[0]).get('onsubmit', '')

        if shutil.which('node') is None:
            print('AVISO: node ausente no PATH — harness do onsubmit PULADO',
                  file=sys.stderr)
            self.skipTest('AVISO: node ausente no PATH')
        resultado = subprocess.run(
            ['node', str(HARNESS_ONSUBMIT)],
            input=onsubmit,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(
            resultado.returncode,
            0,
            'harness Node falhou (rc=%s)\n--- stdout ---\n%s\n'
            '--- stderr ---\n%s' % (
                resultado.returncode,
                resultado.stdout,
                resultado.stderr,
            ),
        )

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
