""""Não lançar este ato" na revisão (ajustes pós-entrega dos analistas).

O mecanismo é o de LINHA, sem coluna nova: ``aplicar_linha(incluir=False)``
na raiz ``/acts/N`` (``revisao_ato.descarte``), as MESMAS travas do
``salvar_ato``. Contratos travados aqui:

- o ato descartado sai das pendências e da importação (``_contexto_revisao``
  já exclui o ramo), mas CONTINUA na sidebar com estado próprio ("não
  lançar"), fora de ``proximo_pendente`` e de ``_restantes``;
- descartado o ÚLTIMO pendente, o job fecha IMPORTADO como no salvar;
- salvar ato descartado é RECUSADO (reabrir é ação própria, na página dele);
- descartar ato importado — vínculo direto OU casado de extração anterior
  (P7) — é recusado: "não lançar" não apaga gravado; descartar descartado é
  idempotente; descartar ato em empate de casamento (pode_ja_salvo) vale —
  e o ato segue descartado, não ressuscitado pelo casamento;
- reabrir devolve a linha a ``sugerido`` e o ato volta a pendente.
"""

from datetime import date

from ia_ocr import revisao_ato
from ia_ocr.models import CampoSugerido, ImportacaoIA, OcrJobTransicao
from ia_ocr.revisao import pendencias
from ia_ocr.revisao_ato import (
    CHAVE_SESSAO,
    MENSAGEM_ATO_DESCARTADO,
    MENSAGEM_DESCARTE_DE_IMPORTADO,
    MENSAGEM_REABRIR_NAO_DESCARTADO,
)

from dominial.models import Lancamento

from .test_revisao_formulario_reextracao_p7 import P7Base
from .test_revisao_formulario_view_base import post_do_html


class DescarteAtoBase(P7Base):
    """Helpers do "não lançar" (nenhum teste)."""

    def _descartar(self, indice, **trocas):
        """POST do formulário do ato com o checkbox "não lançar" marcado."""
        pagina = self.client.get(self.url_ato(indice))
        self.assertEqual(pagina.status_code, 200)
        return self.client.post(
            self.url_ato(indice),
            post_do_html(pagina, _descartar_ato='1', **trocas),
        )

    def _estado_da_raiz(self, indice):
        return CampoSugerido.objects.get(
            extracao=self.extracao, chave=f'/acts/{indice}',
        ).status_revisao

    def _estados(self, extracao=None):
        return [
            (ato['indice'], ato['estado'], ato['posicao'])
            for ato in revisao_ato.atos_da_revisao(extracao or self.extracao)
        ]

    def _sem_rascunho(self, indice):
        guardados = (self.client.session.get(CHAVE_SESSAO) or {}).get(
            str(self.extracao.pk), {},
        )
        return str(indice) not in guardados


class DescartarAtoTest(DescarteAtoBase):
    """O POST do checkbox descarta a linha raiz e atualiza abas/pendências."""

    def test_descarte_marcara_a_raiz_e_leva_ao_proximo_pendente(self):
        resposta = self._descartar(1)

        self.assertEqual(self._estado_da_raiz(1), 'descartado')
        self.assertRedirects(resposta, self.url_ato(0), fetch_redirect_response=False)
        self.assertIn(
            'foi marcado como "não lançar"', ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(
            self._estados(),
            [(0, 'pendente', 1), (1, 'descartado', 2), (2, 'pendente', 3)],
        )
        # A decisão é do nível de linha: nenhum lançamento/vínculo nasceu.
        self.assertEqual(Lancamento.objects.count(), 0)
        self.assertFalse(
            ImportacaoIA.objects.filter(modelo='Lancamento').exists(),
        )

    def test_descartar_ato_raiz_nao_gera_keyerror_em_atos_da_revisao(self):
        """Revisão P1-2: descartada a linha raiz, o ato sai de ``dados.atos``
        (``_contexto_revisao`` exclui o ramo) — a listagem da revisão NÃO
        pode indexar ``por_dados`` pela chave descartada.

        O ato raiz (índice 0) é o caso extremo: ele é o dono do ramo que
        desapareceu de ``dados.atos``.
        """
        self._descartar(0)

        atos = revisao_ato.atos_da_revisao(self.extracao)

        self.assertEqual(
            [(ato['indice'], ato['estado']) for ato in atos],
            [(0, 'descartado'), (1, 'pendente'), (2, 'pendente')],
        )
        self.assertIsNone(atos[0]['lancamento_id'])

    def test_descartar_ultimo_ato_nao_gera_keyerror_em_atos_da_revisao(self):
        """P1-2, outro extremo: descartar o último ato (o job fecha
        IMPORTADO) — a listagem continua sem KeyError."""
        self._descartar(2)

        atos = revisao_ato.atos_da_revisao(self.extracao)

        self.assertEqual(
            [(ato['indice'], ato['estado']) for ato in atos],
            [(0, 'pendente'), (1, 'pendente'), (2, 'descartado')],
        )

    def test_descartado_sai_das_pendencias_e_da_sidebar_continua(self):
        self._descartar(1)

        for pendencia in pendencias(self.extracao):
            self.assertFalse(pendencia['chave'].startswith('/acts/1'))

        html = self.client.get(self.url_ato(0)).content.decode()
        self.assertIn('ia-ato-descartado', html)
        self.assertIn('não lançar', html)
        self.assertIn('>2. Av1', html)  # posição verdadeira, não compactada
        self.assertIn('_descartar_ato', html)  # o checkbox do ato em edição

    def test_posicoes_ficam_verdadeiras_com_o_primeiro_ato_descartado(self):
        self._descartar(0)

        self.assertEqual(
            self._estados(),
            [(0, 'descartado', 1), (1, 'pendente', 2), (2, 'pendente', 3)],
        )

    def test_entrada_da_revisao_pula_o_descartado(self):
        self._descartar(1)

        resposta = self.client.get(self.url_entrada())

        self.assertRedirects(resposta, self.url_ato(0), fetch_redirect_response=False)

    def test_proximo_pendente_e_restantes_ignoram_descartado(self):
        self._descartar(1)
        atos = revisao_ato.atos_da_revisao(self.extracao)

        self.assertEqual(revisao_ato.proximo_pendente(atos)['indice'], 0)
        # Fluxo real (_depois_de_salvar): salvo o ato 0, o próximo pendente é
        # o 2 — o descartado 1 não entra na contagem.
        self.assertEqual(revisao_ato.proximo_pendente(atos, depois_de=0)['indice'], 2)

    def test_job_vai_a_revisado_no_primeiro_descarte(self):
        self._descartar(1)

        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'revisado')

    def test_descarte_do_ultimo_pendente_fecha_importado(self):
        self.salvar(0)
        self.salvar(2)
        self._descartar(1)

        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'importado')
        self.assertEqual(Lancamento.objects.count(), 2)
        motivos = [
            (transicao.de_status, transicao.para_status)
            for transicao in OcrJobTransicao.objects.order_by('id')
            if transicao.motivo == 'revisao_formulario'
        ]
        self.assertIn(('revisado', 'importado'), motivos)

    def test_descarte_com_rascunho_limpa_o_rascunho_do_ato(self):
        pagina = self.client.get(self.url_ato(1))
        self.client.post(self.url_ato(1), post_do_html(pagina, _ir_para='0'))
        self.assertFalse(self._sem_rascunho(1))

        self._descartar(1)

        self.assertTrue(self._sem_rascunho(1))

    def test_descarte_duplo_e_idempotente(self):
        self._descartar(1)
        # Aba velha/clique duplo: POST direto na página do descartado.
        resposta = self.client.post(self.url_ato(1), {
            'extracao_id': str(self.extracao.pk), '_descartar_ato': '1',
        })

        self.assertEqual(self._estado_da_raiz(1), 'descartado')
        self.assertRedirects(resposta, self.url_ato(0), fetch_redirect_response=False)
        self.assertIn(
            'foi marcado como "não lançar"', ' '.join(self.mensagens(resposta)),
        )


class RecusasDoDescarteTest(DescarteAtoBase):
    """Ato importado não descarta; salvar descartado não salva."""

    def test_descartar_ato_importado_e_recusado(self):
        self.salvar(0)
        antes = self.contagens()

        resposta = self.client.post(self.url_ato(0), {
            'extracao_id': str(self.extracao.pk), '_descartar_ato': '1',
        })

        self.assertIn(
            MENSAGEM_DESCARTE_DE_IMPORTADO,
            ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(self.contagens(), antes)
        self.assertEqual(self._estado_da_raiz(0), 'importado')

    def test_descartar_ato_casado_de_extracao_anterior_e_recusado(self):
        """P7: o casamento torna o ato "gravado" — "não lançar" não o apaga."""
        self.job.extracoes.all().delete()
        primeira = self._aberta(
            self._payload_de_transcricao(('construção de casa sede',)),
        )
        self._importar_direto(primeira, self.tipo_averbacao, 'AV1 M237')
        nova = self._reextrair(self._payload_de_transcricao(
            ('construção de casa sede',),
        ))
        atos = revisao_ato.atos_da_revisao(nova)
        self.assertEqual(atos[0]['estado'], 'importado')  # controle: casou
        antes = self.contagens()

        resposta = self.client.post(self.url_ato(0), {
            'extracao_id': str(nova.pk), '_descartar_ato': '1',
        })

        self.assertIn(
            MENSAGEM_DESCARTE_DE_IMPORTADO,
            ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(self.contagens(), antes)
        self.assertEqual(
            revisao_ato.atos_da_revisao(nova)[0]['estado'], 'importado',
        )

    def test_salvar_ato_descartado_e_recusado_sem_gravar(self):
        self._descartar(1)
        antes = self.contagens()

        resposta = self.client.post(self.url_ato(1), {
            'extracao_id': str(self.extracao.pk),
        })

        self.assertIn(
            MENSAGEM_ATO_DESCARTADO, ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(self.contagens(), antes)


class ReabrirAtoTest(DescarteAtoBase):
    """A página do descartado: reincluir devolve o ato a pendente."""

    def test_get_do_descartado_mostra_a_pagina_de_reinclusao(self):
        self._descartar(1)

        resposta = self.client.get(self.url_ato(1))

        self.assertEqual(resposta.status_code, 200)
        html = resposta.content.decode()
        self.assertIn('não será lançado', html)
        self.assertIn('Reincluir este ato', html)
        self.assertIn('_reabrir_ato', html)
        self.assertNotIn('name="tipo_lancamento"', html)  # sem formulário do ato

    def test_reabrir_devolve_a_raiz_a_pendente(self):
        self._descartar(1)

        resposta = self.client.post(self.url_ato(1), {
            'extracao_id': str(self.extracao.pk), '_reabrir_ato': '1',
        })

        self.assertRedirects(resposta, self.url_ato(1), fetch_redirect_response=False)
        self.assertIn(
            'voltou para a revisão como pendente',
            ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(self._estado_da_raiz(1), 'sugerido')
        self.assertEqual(self._estados()[1], (1, 'pendente', 2))

    def test_reabrir_quem_nao_esta_descartado_e_recusado(self):
        resposta = self.client.post(self.url_ato(0), {
            'extracao_id': str(self.extracao.pk), '_reabrir_ato': '1',
        })

        self.assertIn(
            MENSAGEM_REABRIR_NAO_DESCARTADO,
            ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(self._estado_da_raiz(0), 'sugerido')


class DescarteNaoDeslocaPosicaoNoCasamentoTest(DescarteAtoBase):
    """P1 Greptile (#443): descartar um ato NÃO desloca as posições do
    casamento dos atos SEM número (regra 2 do RT).

    O descartado entra na contagem de ordinais (a posição dele é a do
    documento) e sai do casamento pelo atalho de vínculo direto: não
    reivindica candidato e não gera aviso. Sem isso, descartar o primeiro
    fazia o terceiro herdar o lançamento salvo do segundo e o segundo
    voltava a pendente para ser salvo em dobro.
    """

    def setUp(self):
        super().setUp()
        self.job.extracoes.all().delete()
        payload = self._payload_de_transcricao(
            ('construção de casa sede', 'retificação de área', 'desmembramento'),
        )
        primeira = self._aberta(payload)
        self.lancamento_salvo = self._vincular(primeira, 'AV2 M237')
        self.extracao = self._reextrair(payload)

    def _vincular(self, extracao, numero):
        lancamento = Lancamento.objects.create(
            documento=self.documento, tipo=self.tipo_averbacao,
            numero_lancamento=numero, data=date(2021, 3, 20),
        )
        ImportacaoIA.objects.create(
            ocr_job=self.job,
            documento_digital_id=self.job.documento_digital_id,
            campo=CampoSugerido.objects.get(extracao=extracao, chave='/acts/1'),
            pagina=1, modelo='Lancamento', objeto_id=lancamento.pk,
            lancamento=lancamento, criado_por=self.usuario,
        )
        return lancamento

    def test_descartar_o_primeiro_nao_move_o_casamento_do_segundo(self):
        antes = revisao_ato.atos_da_revisao(self.extracao)
        self.assertEqual(antes[1]['lancamento_id'], self.lancamento_salvo.pk)

        self._descartar(0)

        atos = revisao_ato.atos_da_revisao(self.extracao)
        self.assertEqual(
            [(a['indice'], a['estado'], a['lancamento_id']) for a in atos],
            [
                (0, 'descartado', None),
                (1, 'importado', self.lancamento_salvo.pk),
                (2, 'pendente', None),
            ],
        )


class DescarteNaExtracaoAnteriorNaoDeslocaCasamentoTest(DescarteAtoBase):
    def test_descarte_anterior_nao_move_o_casamento_do_ato_salvo(self):
        self.job.extracoes.all().delete()
        payload = self._payload_de_transcricao(('construção de casa sede', 'retificação de área', 'desmembramento'))
        primeira = self._aberta(payload)
        self.extracao = primeira
        self._descartar(0)
        self.salvar(1, numero_lancamento_simples='2')
        lancamento = self._lancamento('AV2 M237')
        self.extracao = self._reextrair(payload)
        atos = revisao_ato.atos_da_revisao(self.extracao)
        self.assertEqual(
            [(a['indice'], a['estado'], a['lancamento_id']) for a in atos],
            [(0, 'pendente', None), (1, 'importado', lancamento.pk),
             (2, 'pendente', None)],
        )


class DescarteNoEmpateDaReextracaoTest(DescarteAtoBase):
    """Descartar vale no empate do casamento (pode_ja_salvo) — e o ato
    descartado NÃO é ressuscitado para importado/pode_ja_salvo."""

    def setUp(self):
        super().setUp()
        self.job.extracoes.all().delete()
        payload = self._payload_de_transcricao(('construção de casa sede',))
        primeira = self._aberta(payload)
        self._importar_direto(primeira, self.tipo_averbacao, 'AV1 M237')
        segunda = self._aberta(payload)
        self._importar_direto(segunda, self.tipo_averbacao, 'AV2 M237')
        # A reextração vigente relê o mesmo ato: dois candidatos empatam.
        self.extracao = self._aberta(payload)

    def test_descarte_no_empate_mantem_descartado(self):
        atos = revisao_ato.atos_da_revisao(self.extracao)
        self.assertTrue(atos[0]['pode_ja_salvo'])  # controle: empate

        resposta = self._descartar(0)

        self.assertIn(
            'foi marcado como "não lançar"', ' '.join(self.mensagens(resposta)),
        )
        atos = revisao_ato.atos_da_revisao(self.extracao)
        self.assertEqual(atos[0]['estado'], 'descartado')
        self.assertIsNone(atos[0]['lancamento_id'])
        self.assertFalse(atos[0]['pode_ja_salvo'])
        # O último pendente era este: a revisão fecha.
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'importado')
