"""P7 (RT §10.3, ESPEC-DOCUMENTOS-GRANDES): reextração não duplica ato salvo.

Depois de uma reextração, os vínculos ``ImportacaoIA`` dos lançamentos já
salvos apontam para as chaves da extração ANTIGA: os mesmos atos lidos de
novo na extração vigente voltavam a parecer ``pendente`` e o revisor podia
gravar um segundo lançamento. Regras do RT:

1. casamento pelo tipo efetivo (o do ``Lancamento`` gravado) + mesmo
   número normalizado, quando o ato da extração vigente tem número;
2. sem número (averbação de transcrição): tipo efetivo + mesma posição
   entre os atos daquele tipo na extração;
3. empate (dois candidatos, ou dois atos reclamando o mesmo lançamento):
   NÃO casa automático — o ato segue pendente com aviso de que pode já
   estar salvo e o salvar recusa ``ja_salvo`` sem gravar nada. Nunca cria
   duplicata em silêncio.
"""

from copy import deepcopy
from datetime import date

from django.urls import reverse

from dominial.models import Lancamento
from ia_ocr import revisao_ato
from ia_ocr.models import CampoSugerido, ImportacaoIA

from .payloads_extracao import payload_averbacao, payload_registro
from .test_revisao_formulario_view_base import (
    RevisaoFormularioBase, post_do_html,
)

MARCADOR_AVISO = 'pode já estar salvo'


class P7Base(RevisaoFormularioBase):
    """Extras do P7: reextração e atos de averbação SEM número no rótulo.

    Os atos aqui são de transcrição: o carimbo não traz número de ato (o
    parser não reconhece o rótulo), então o casamento vale pela regra 2 do
    RT — posição entre os atos daquele tipo na extração.
    """

    def _reextrair(self, payload):
        """Nova extração vigente; o job volta ao estado de revisão."""
        extracao = self._aberta(payload)
        self.job.status = 'extraido'
        self.job.save(update_fields=['status'])
        return extracao

    def _ato_sem_numero(self, ordem, texto):
        """Averbação cujo rótulo o parser NÃO reconhece: sem número de ato."""
        return {
            'ordem': ordem,
            'rotulo': self._campo(texto, texto),
            'tipo_sugerido': self._campo('averbacao', texto),
            'data': self._campo('2021-03-20', '20 de março de 2021'),
            'descricao': self._campo(texto, texto),
            'confianca': 0.93,
            'requer_revisao': False,
            'evidencia': {'pagina': 1, 'trecho': texto},
        }

    def _payload_de_transcricao(self, textos):
        """Matrícula com uma averbação sem número por texto, na ordem dada."""
        payload = payload_averbacao(self.job.job_id)
        payload['acts'] = [
            self._ato_sem_numero(ordem, f'averbação de {texto}')
            for ordem, texto in enumerate(textos, start=1)
        ]
        return payload

    def _importar_direto(self, extracao, tipo, numero):
        """Vínculo no formato da importação — o estado que o fluxo de antes
        do P7 deixava: lançamento salvo pela extração ``extracao``."""
        lancamento = Lancamento.objects.create(
            documento=self.documento, tipo=tipo, numero_lancamento=numero,
            data=date(2021, 3, 20),
        )
        ImportacaoIA.objects.create(
            ocr_job=self.job,
            documento_digital_id=self.job.documento_digital_id,
            campo=CampoSugerido.objects.get(
                extracao=extracao, chave='/acts/0',
            ),
            pagina=1,
            modelo='Lancamento',
            objeto_id=lancamento.pk,
            lancamento=lancamento,
            criado_por=self.usuario,
        )
        return lancamento

    def _lancamento(self, numero):
        return Lancamento.objects.get(
            documento=self.documento, numero_lancamento=numero,
        )


class ReextracaoDeTranscricaoTest(P7Base):
    """Teste 1 do RT: averbações SEM número salvas antes da reextração."""

    def setUp(self):
        super().setUp()
        self.job.extracoes.all().delete()
        self.extracao = self._aberta(self._payload_de_transcricao(
            ('construção de casa sede', 'retificação de área'),
        ))

    def _salvar_os_dois_atos(self):
        self.salvar(0, numero_lancamento_simples='1')  # AV1 M237
        self.salvar(1, numero_lancamento_simples='2')  # AV2 M237
        return self._lancamento('AV1 M237'), self._lancamento('AV2 M237')

    def _reextrair_a_transcricao(self):
        return self._reextrair(self._payload_de_transcricao(
            ('construção de casa sede', 'retificação de área'),
        ))

    def test_atos_salvos_continuam_importados_com_os_mesmos_lancamentos(self):
        primeiro, segundo = self._salvar_os_dois_atos()
        nova = self._reextrair_a_transcricao()
        atos = revisao_ato.atos_da_revisao(nova)
        self.assertEqual(
            [(a['estado'], a['lancamento_id'], a['pode_ja_salvo']) for a in atos],
            [
                ('importado', primeiro.pk, False),
                ('importado', segundo.pk, False),
            ],
        )

    def test_get_do_ato_casado_vai_para_a_edicao_sem_segundo_lancamento(self):
        self._salvar_os_dois_atos()
        primeiro = self._lancamento('AV1 M237')
        self._reextrair_a_transcricao()
        resposta = self.client.get(self.url_ato(0))
        self.assertRedirects(
            resposta,
            reverse('editar_lancamento', kwargs={
                'tis_id': self.imovel.terra_indigena_id.pk,
                'imovel_id': self.imovel.pk,
                'lancamento_id': primeiro.pk,
            }),
            fetch_redirect_response=False,
        )

    def test_entrada_da_revisao_nao_oferece_nenhum_ato_para_salvar(self):
        self._salvar_os_dois_atos()
        self._reextrair_a_transcricao()
        resposta = self.client.get(self.url_entrada())

        self.assertRedirects(
            resposta, self.url_documento(), fetch_redirect_response=False,
        )
        self.assertIn(
            'Todos os atos desta extração já foram salvos.',
            self.mensagens(resposta),
        )

    def test_post_no_ato_casado_nao_cria_segundo_lancamento(self):
        self._salvar_os_dois_atos()
        nova = self._reextrair_a_transcricao()
        antes = self.contagens()

        for indice in (0, 1):
            resposta = self.client.post(
                self.url_ato(indice), {'extracao_id': str(nova.pk)},
            )

            self.assertIn(
                'já foi salvo como lançamento',
                ' '.join(self.mensagens(resposta)),
            )
        self.assertEqual(self.contagens(), antes)


class CasamentoPorTipoENumeroTest(P7Base):
    """Teste 2 do RT: tipo efetivo + número normalizado vence a ordem/índice."""

    def _payload_reordenado(self):
        """R-2, Av-1 e R-1: o R-1 sai do índice 0 para o índice 2 do A3."""
        payload = self._payload_de_tres_atos()
        payload['acts'] = [
            payload['acts'][2], payload['acts'][1], payload['acts'][0],
        ]
        return payload

    def test_r1_salvo_casa_com_o_r1_da_nova_extracao_em_outro_indice(self):
        self.salvar(0)  # R-1 → R1 M237
        lancamento = self._lancamento('R1 M237')

        nova = self._reextrair(self._payload_reordenado())
        atos = revisao_ato.atos_da_revisao(nova)

        casado = next(ato for ato in atos if ato['indice'] == 2)
        self.assertEqual(casado['rotulo'], 'R1')
        self.assertEqual(casado['estado'], 'importado')
        self.assertEqual(casado['lancamento_id'], lancamento.pk)
        self.assertFalse(casado['pode_ja_salvo'])

    def test_r1_salvo_nao_casa_com_a_averbacao_av1(self):
        """Número igual ('1') não casa: o tipo efetivo diverge."""
        self.salvar(0)  # R-1 → R1 M237

        nova = self._reextrair(self._payload_reordenado())
        atos = revisao_ato.atos_da_revisao(nova)

        averbacao = next(ato for ato in atos if ato['indice'] == 1)
        self.assertEqual(averbacao['rotulo'], 'Av1')
        self.assertEqual(averbacao['estado'], 'pendente')
        self.assertIsNone(averbacao['lancamento_id'])
        self.assertFalse(averbacao['pode_ja_salvo'])

    def test_ato_genuinamente_novo_da_extracao_salva_normalmente(self):
        self.salvar(0)  # R-1 da primeira extração
        nova = self._reextrair(self._payload_reordenado())

        resposta = self.salvar(0)  # R-2, índice 0 da nova extração

        self.assertRedirects(
            resposta, self.url_ato(1), fetch_redirect_response=False,
        )
        self.assertEqual(
            Lancamento.objects.filter(documento=self.documento).count(), 2,
        )
        self.assertTrue(
            Lancamento.objects.filter(
                documento=self.documento, numero_lancamento='R2 M237',
            ).exists(),
        )


class EmpateDaReextracaoTest(P7Base):
    """Teste 3 do RT: dois candidatos → não casa; salvar recusa sem gravar.

    O estado com DOIS lançamentos candidatos só existia no fluxo de antes do
    P7 (era o próprio bug: a reextração deixava salvar de novo): por isso os
    vínculos aqui são montados no formato que aquele fluxo deixava — uma
    extração antiga e uma reextração, cada uma com o MESMO ato salvo.
    """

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

    def test_empate_deixa_o_ato_pendente_com_aviso(self):
        atos = revisao_ato.atos_da_revisao(self.extracao)

        self.assertEqual(len(atos), 1)
        self.assertEqual(atos[0]['estado'], 'pendente')
        self.assertIsNone(atos[0]['lancamento_id'])
        self.assertTrue(atos[0]['pode_ja_salvo'])
        self.assertIn(MARCADOR_AVISO, atos[0]['aviso'])

    def test_aviso_do_empate_aparece_na_tela_e_na_sidebar(self):
        resposta = self.client.get(self.url_ato(0))

        self.assertEqual(resposta.status_code, 200)
        html = resposta.content.decode()
        # Banner da revisão: o aviso em bloco de alerta.
        self.assertIn(MARCADOR_AVISO, html)
        # Sidebar: a aba em edição carrega o mesmo aviso.
        self.assertIn('em edição · pode já estar salvo', html)

    def test_post_do_ato_empatado_e_recusado_sem_criar_lancamento(self):
        pagina = self.client.get(self.url_ato(0))
        antes = self.contagens()

        resposta = self.client.post(
            self.url_ato(0),
            post_do_html(pagina, numero_lancamento_simples='3'),
        )

        self.assertIn(
            MARCADOR_AVISO, ' '.join(self.mensagens(resposta)),
        )
        self.assertEqual(self.contagens(), antes)
        self.assertEqual(Lancamento.objects.count(), 2)


class DuplicidadeNaLeituraTest(P7Base):
    """O "cenário equivalente" do teste 3: a reextração lê o MESMO ato
    duas vezes — um lançamento salvo não pode importar dois atos novos."""

    def _payload_com_o_mesmo_ato_duas_vezes(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'] = [payload['acts'][0], deepcopy(payload['acts'][0])]
        return payload

    def test_salvo_nao_importa_dois_atos_novos(self):
        self.salvar(0)  # R-1 → R1 M237

        nova = self._reextrair(self._payload_com_o_mesmo_ato_duas_vezes())
        atos = revisao_ato.atos_da_revisao(nova)

        self.assertEqual(
            [(a['estado'], a['pode_ja_salvo']) for a in atos],
            [('pendente', True), ('pendente', True)],
        )

    def test_post_de_qualquer_um_dos_dois_e_recusado_sem_gravar(self):
        self.salvar(0)
        nova = self._reextrair(self._payload_com_o_mesmo_ato_duas_vezes())
        antes = self.contagens()

        for indice in (0, 1):
            resposta = self.client.post(
                self.url_ato(indice), {'extracao_id': str(nova.pk)},
            )

            self.assertIn(
                MARCADOR_AVISO, ' '.join(self.mensagens(resposta)),
            )
        self.assertEqual(self.contagens(), antes)
        self.assertEqual(Lancamento.objects.count(), 1)


class RegressoesDoCasamentoTest(P7Base):
    """Regras que não podem mudar com o casamento ativo."""

    def test_sem_extracao_anterior_nenhum_ato_traz_aviso(self):
        atos = revisao_ato.atos_da_revisao(self.extracao)

        self.assertEqual(len(atos), 3)
        for ato in atos:
            self.assertFalse(ato['pode_ja_salvo'])
            self.assertEqual(ato['aviso'], '')

        # Nem depois de salvar um ato da PRÓPRIA extração vigente.
        self.salvar(0)
        atos = revisao_ato.atos_da_revisao(self.extracao)
        self.assertEqual(
            [(a['estado'], a['pode_ja_salvo']) for a in atos],
            [('importado', False), ('pendente', False), ('pendente', False)],
        )

    def test_salvo_direto_da_vigente_e_casado_da_anterior_coexistem(self):
        self.job.extracoes.all().delete()
        self.extracao = self._aberta(
            self._payload_de_transcricao(('construção de casa sede',)),
        )
        self.salvar(0, numero_lancamento_simples='1')  # AV1 M237
        primeiro = self._lancamento('AV1 M237')

        # A reextração lê a mesma averbação E uma nova (a de retificação).
        nova = self._reextrair(self._payload_de_transcricao(
            ('construção de casa sede', 'retificação de área'),
        ))
        atos = revisao_ato.atos_da_revisao(nova)
        self.assertEqual(
            [(a['estado'], a['lancamento_id']) for a in atos],
            [('importado', primeiro.pk), ('pendente', None)],
        )

        # O ato NOVO salva normal: vínculo DIRETO da extração vigente.
        self.salvar(1, numero_lancamento_simples='2')  # AV2 M237
        segundo = self._lancamento('AV2 M237')
        atos = revisao_ato.atos_da_revisao(nova)

        self.assertEqual(
            [(a['estado'], a['lancamento_id'], a['pode_ja_salvo']) for a in atos],
            [
                ('importado', primeiro.pk, False),
                ('importado', segundo.pk, False),
            ],
        )

    def test_lancamento_excluido_faz_o_ato_voltar_a_pendente(self):
        self.job.extracoes.all().delete()
        self.extracao = self._aberta(
            self._payload_de_transcricao(('construção de casa sede',)),
        )
        self.salvar(0, numero_lancamento_simples='1')  # AV1 M237
        lancamento = self._lancamento('AV1 M237')
        nova = self._reextrair(self._payload_de_transcricao(
            ('construção de casa sede',),
        ))
        self.assertEqual(
            revisao_ato.atos_da_revisao(nova)[0]['estado'], 'importado',
        )

        lancamento.delete()

        atos = revisao_ato.atos_da_revisao(nova)
        self.assertEqual(
            [(a['estado'], a['lancamento_id'], a['pode_ja_salvo']) for a in atos],
            [('pendente', None, False)],
        )
        # O rastro do vínculo não trava nada: o revisor salva de novo.
        self.salvar(0, numero_lancamento_simples='3')  # AV3 M237
        self.assertEqual(Lancamento.objects.count(), 1)
        self.assertTrue(
            Lancamento.objects.filter(numero_lancamento='AV3 M237').exists(),
        )
