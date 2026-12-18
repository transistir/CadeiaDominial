"""Regressão P7: candidato de ato ambíguo não pode casar com outro ato."""

from dominial.models import Lancamento
from ia_ocr import revisao_ato

from .payloads_extracao import payload_averbacao
from .test_revisao_formulario_reextracao_p7 import MARCADOR_AVISO, P7Base
from .test_revisao_formulario_view_base import post_do_html


class ConflitoComAtoAmbiguoTest(P7Base):
    def setUp(self):
        super().setUp()
        self.job.extracoes.all().delete()

        primeira = self._aberta(self._payload_de_transcricao((
            'construção de casa sede',
        )))
        self._importar_direto(primeira, self.tipo_averbacao, 'AV1 M237')

        segunda = self._aberta(self._payload_de_transcricao((
            'construção de casa sede',
        )))
        self._importar_direto(segunda, self.tipo_averbacao, 'AV2 M237')

        payload = self._payload_de_transcricao(('construção de casa sede',))
        ato_rotulado = payload_averbacao(self.job.job_id)['acts'][0]
        ato_rotulado['ordem'] = 2
        payload['acts'].append(ato_rotulado)
        self.extracao = self._aberta(payload)

    def test_av1_reivindicado_por_ato_ambiguo_nao_casa_com_av1_rotulado(self):
        atos = revisao_ato.atos_da_revisao(self.extracao)

        self.assertEqual(
            [(ato['estado'], ato['lancamento_id'], ato['pode_ja_salvo'])
             for ato in atos],
            [('pendente', None, True), ('pendente', None, True)],
        )
        self.assertEqual(
            [ato['aviso'] for ato in atos],
            [revisao_ato.MENSAGEM_PODE_JA_SALVO] * 2,
        )

        pagina = self.client.get(self.url_ato(1))
        antes = self.contagens()
        resposta = self.client.post(self.url_ato(1), post_do_html(pagina))

        self.assertIn(MARCADOR_AVISO, ' '.join(self.mensagens(resposta)))
        self.assertEqual(self.contagens(), antes)
        self.assertEqual(Lancamento.objects.count(), 2)
