"""D9 (#427): observações são do analista, nunca da extração.

Exercita payload novo, linhas legadas e o POST do formulário renderizado,
sem substituir o prefill nem o serviço que grava o lançamento.
"""

from dominial.models import Lancamento
from ia_ocr.destinos import DESTINOS
from ia_ocr.formulario import prefill_do_ato
from ia_ocr.formulario.prefill import CHAVE_PARA_INPUT
from ia_ocr.models import CampoSugerido
from ia_ocr.revisao import _montar_dados, linha_ignorada, pendencias

from .test_revisao_formulario_view_base import (
    RevisaoFormularioBase, post_do_html,
)


class ObservacoesDoAnalistaTest(RevisaoFormularioBase):
    TEXTO_EXTRAIDO = 'Área remanescente de 55 ha'
    CHAVE = '/acts/0/observacoes'

    def _payload_de_tres_atos(self):
        payload = super()._payload_de_tres_atos()
        payload['acts'][0]['observacoes'] = self._campo(self.TEXTO_EXTRAIDO)
        return payload

    def _linha_legada(self):
        CampoSugerido.objects.update_or_create(
            extracao=self.extracao, chave=self.CHAVE,
            defaults={
                'raw': self.TEXTO_EXTRAIDO,
                'normalized': self.TEXTO_EXTRAIDO,
                'requer_revisao': True,
                'motivos_revisao': ['baixa_confianca'],
            },
        )

    def test_prefill_nao_recebe_observacoes_extraidas(self):
        prefill = prefill_do_ato(self.extracao, 0, self.documento)

        self.assertNotIn('observacoes', prefill['form_data'])
        self.assertNotIn('observacoes', prefill['evidencias'])

    def test_payload_nao_cria_linha_nem_pendencia_de_observacoes(self):
        self.assertFalse(self.extracao.campos.filter(chave=self.CHAVE).exists())
        self.assertFalse(any(
            item['chave'] == self.CHAVE for item in pendencias(self.extracao)
        ))

    def test_ignora_apenas_a_folha_de_observacoes_do_ato(self):
        for chave in (self.CHAVE, '/acts/12/observacoes', '/acts/*/observacoes'):
            with self.subTest(chave=chave):
                self.assertTrue(linha_ignorada(chave))
        for chave in ('/document/observacoes', '/acts/0/partes/0/observacoes'):
            with self.subTest(chave=chave):
                self.assertFalse(linha_ignorada(chave))
        self.assertNotIn('/acts/*/observacoes', DESTINOS)
        self.assertNotIn('/acts/*/observacoes', CHAVE_PARA_INPUT)

    def test_linha_legada_nao_entra_nos_dados_nem_gera_pendencia(self):
        self._linha_legada()

        self.assertIsNone(_montar_dados(self.extracao).atos[0].observacoes)
        self.assertFalse(any(
            item['chave'] == self.CHAVE for item in pendencias(self.extracao)
        ))
        self.assertNotIn(
            'observacoes',
            prefill_do_ato(self.extracao, 0, self.documento)['form_data'],
        )

    def test_input_manual_continua_presente_e_vazio(self):
        pagina = self.client.get(self.url_ato(0))

        self.assertEqual(pagina.status_code, 200)
        self.assertEqual(post_do_html(pagina)['observacoes'], [''])

    def test_salvar_sem_digitacao_nao_grava_observacoes_extraidas(self):
        resposta = self.salvar(0)

        self.assertRedirects(resposta, self.url_ato(1), fetch_redirect_response=False)
        lancamento = Lancamento.objects.get(documento=self.documento)
        self.assertEqual(lancamento.observacoes, '')

    def test_linha_legada_nao_bloqueia_salvar_nem_grava_observacoes(self):
        self._linha_legada()

        resposta = self.salvar(0)

        self.assertRedirects(resposta, self.url_ato(1), fetch_redirect_response=False)
        lancamento = Lancamento.objects.get(documento=self.documento)
        self.assertEqual(lancamento.observacoes, '')

    def test_salvar_preserva_observacao_digitada_pelo_analista(self):
        texto = 'Conferir a área com a matrícula anterior.'

        resposta = self.salvar(0, observacoes=texto)

        self.assertRedirects(resposta, self.url_ato(1), fetch_redirect_response=False)
        lancamento = Lancamento.objects.get(documento=self.documento)
        self.assertEqual(lancamento.observacoes, texto)
