"""Homologação: sugestões do prefill em caixa mista (nomes, forma e título).

A leitura do serviço costuma vir CAIXA ALTA. A sugestão da tela passa a
apresentar em caixa mista o valor que chegou INTEIRO em maiúsculas — só
apresentação do input: o A3, o vocabulário pinado (#372) e o que é
persistido não mudam, e texto misto fica exatamente como está.

Nome de parte SEM cadastro é convertido (``nome_de_pessoa``); com cadastro,
o nome do cadastro vence e não é tocado. Forma e título são convertidos
(``frase``) DEPOIS da precedência do vocabulário: o canônico que casou sai
como está, o que caiu no ``raw`` sai em caixa mista. Descrição e demais
textos longos NÃO são convertidos.
"""

from django.test import TestCase

from dominial.models import Pessoas
from ia_ocr.formulario import prefill_do_ato
from ia_ocr.formulario.maiusculas import em_maiusculas, frase, nome_de_pessoa

from .payloads_extracao import _parte, payload_averbacao, payload_registro
from .test_revisao_formulario_prefill_base import PrefillBase


class EmMaiusculasTest(TestCase):
    def test_inteiro_em_maiusculas(self):
        for texto in ('A', 'JOÃO DA SILVA', 'COMPRA E VENDA', 'ABC 123', 'S/A'):
            with self.subTest(texto=texto):
                self.assertTrue(em_maiusculas(texto))

    def test_misto_sem_letra_ou_nao_str_nao_e_maiusculas(self):
        for texto in ('João DA SILVA', 'João', 'abc', '', '   ', '123 / 45',
                      None, 42):
            with self.subTest(texto=texto):
                self.assertFalse(em_maiusculas(texto))


class NomeDePessoaTest(TestCase):
    def test_exemplos_obrigatorios_da_homologacao(self):
        self.assertEqual(nome_de_pessoa('JOÃO DA SILVA'), 'João da Silva')
        self.assertEqual(
            nome_de_pessoa('JOÃO DA SILVA LTDA'), 'João da Silva LTDA',
        )
        self.assertEqual(
            nome_de_pessoa('MARIA DE SOUZA E SILVA ME'),
            'Maria de Souza e Silva ME',
        )
        self.assertEqual(
            nome_de_pessoa('ANA FICTÍCIA DE ALMEIDA'),
            'Ana Fictícia de Almeida',
        )

    def test_particulas_minusculas_e_siglas_intactas(self):
        self.assertEqual(nome_de_pessoa('AGRO SUL S/A'), 'Agro Sul S/A')
        self.assertEqual(nome_de_pessoa('AGRO SUL S.A.'), 'Agro Sul S.A.')
        self.assertEqual(nome_de_pessoa('AGRO SUL EIRELI'), 'Agro Sul EIRELI')
        self.assertEqual(nome_de_pessoa('AGRO SUL EPP'), 'Agro Sul EPP')
        self.assertEqual(
            nome_de_pessoa('MARIA DAS DORES DO VALE'),
            'Maria das Dores do Vale',
        )

    def test_siglas_com_pontuacao_colada_permanecem(self):
        self.assertEqual(
            nome_de_pessoa('EMPRESA FICTÍCIA LTDA.'),
            'Empresa Fictícia LTDA.',
        )
        self.assertEqual(nome_de_pessoa('AGRO SUL (S/A)'), 'Agro Sul (S/A)')
        self.assertEqual(
            nome_de_pessoa('EMPRESA FICTÍCIA ME, FILIAL 2'),
            'Empresa Fictícia ME, Filial 2',
        )
        self.assertEqual(nome_de_pessoa('AGRO SUL S.A'), 'Agro Sul S.A')
        self.assertEqual(nome_de_pessoa('BANCO CIA'), 'Banco CIA')
        self.assertEqual(nome_de_pessoa('EMPRESA MEI'), 'Empresa MEI')

    def test_hifen_e_apostrofo_mantem_maiuscula(self):
        self.assertEqual(
            nome_de_pessoa('MARIA-JOSÉ DA SILVA'), 'Maria-José da Silva',
        )
        self.assertEqual(nome_de_pessoa("D'ÁVILA DA SILVA"), "D'Ávila da Silva")

    def test_primeiro_token_nunca_fica_minusculo(self):
        self.assertEqual(nome_de_pessoa('DA SILVA'), 'Da Silva')
        self.assertEqual(nome_de_pessoa('DOS SANTOS E SILVA'), 'Dos Santos e Silva')

    def test_misto_fica_exatamente_como_esta(self):
        self.assertEqual(nome_de_pessoa('João DA SILVA'), 'João DA SILVA')

    def test_sem_str_volta_inalterado(self):
        self.assertIsNone(nome_de_pessoa(None))
        self.assertEqual(nome_de_pessoa(42), 42)


class FraseTest(TestCase):
    def test_exemplos_obrigatorios_da_homologacao(self):
        self.assertEqual(frase('COMPRA E VENDA'), 'Compra e venda')
        self.assertEqual(
            frase('ESCRITURA PÚBLICA DE COMPRA E VENDA'),
            'Escritura pública de compra e venda',
        )

    def test_siglas_permanecem_em_maiusculas(self):
        self.assertEqual(
            frase('ESCRITURA PÚBLICA LTDA'), 'Escritura pública LTDA',
        )

    def test_siglas_com_pontuacao_colada_permanecem(self):
        self.assertEqual(
            frase('ESCRITURA PÚBLICA LTDA.'), 'Escritura pública LTDA.',
        )
        self.assertEqual(frase('CONDOMINIO (S/A)'), 'Condominio (S/A)')
        self.assertEqual(
            frase('EMPRESA MEI DE BOA FE'), 'Empresa MEI de boa fe',
        )

    def test_misto_e_nao_str_ficam_inalterados(self):
        self.assertEqual(frase('Compra E VENDA'), 'Compra E VENDA')
        self.assertIsNone(frase(None))


class PrefillMaiusculasTest(PrefillBase):
    """Integração: a sugestão sai em caixa mista; cadastro e vocabulário vencem."""

    def test_parte_sem_cadastro_em_maiusculas_vira_caixa_mista(self):
        resultado = self._prefill(payload_registro(self.job.job_id))

        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'João da Silva'},
            {'id': '', 'nome': 'Maria da Silva'},
        ])
        self.assertEqual(resultado['adquirentes'], [
            {'id': '', 'nome': 'Pedro Santos'},
        ])
        evidencia = resultado['evidencias']['transmitente_nome[0]']
        self.assertEqual(evidencia['trecho'], 'JOÃO DA SILVA')
        self.assertEqual(evidencia['pagina'], 1)

    def test_parte_com_cadastro_fica_exatamente_como_esta(self):
        pessoa = Pessoas.objects.create(nome='MARIA DE SOUZA E SILVA')
        extracao = self._aberta(payload_registro(self.job.job_id))
        extracao.campos.filter(chave='/acts/0/partes/1').update(
            pessoa_escolhida=pessoa,
        )

        resultado = prefill_do_ato(extracao, 0, self.documento)

        self.assertEqual(resultado['transmitentes'][1], {
            'id': str(pessoa.pk), 'nome': 'MARIA DE SOUZA E SILVA',
        })

    def test_parte_mista_sem_cadastro_fica_inalterada(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['partes'] = [_parte('transmitente', 'João DA SILVA')]

        resultado = self._prefill(payload)

        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'João DA SILVA'},
        ])

    def _forma_do_raw(self, raw, trecho):
        return {
            'raw': raw, 'normalized': None, 'confianca': 0.95,
            'requer_revisao': False,
            'evidencia': {'pagina': 1, 'trecho': trecho},
        }

    def test_forma_do_raw_em_maiusculas_vira_frase(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['forma'] = self._forma_do_raw(
            'COMPRA E VENDA', 'Escritura Pública de Compra e Venda',
        )

        resultado = self._prefill(payload)

        self.assertEqual(
            resultado['form_data']['forma_transacao'], 'Compra e venda',
        )
        self.assertIn(
            'texto_sugerido_do_raw',
            [aviso['motivo'] for aviso in resultado['pendencias']],
        )

    def test_forma_em_maiusculas_que_casa_no_vocabulario_sai_canonica(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['forma'] = self._campo(
            'COMPRA E VENDA', 'Escritura Pública de Compra e Venda',
        )

        resultado = self._prefill(payload)

        self.assertEqual(
            resultado['form_data']['forma_transacao'], 'Compra e Venda',
        )
        motivos = [aviso['motivo'] for aviso in resultado['pendencias']]
        self.assertNotIn('forma_ajustada_vocabulario', motivos)

    def test_forma_mista_do_raw_fica_inalterada(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['forma'] = self._forma_do_raw(
            'Compra E VENDA de boa fé', 'Escritura Pública de Compra e Venda',
        )

        resultado = self._prefill(payload)

        self.assertEqual(
            resultado['form_data']['forma_transacao'],
            'Compra E VENDA de boa fé',
        )

    def test_titulo_em_maiusculas_vira_frase(self):
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['forma'] = self._campo(
            'Compra e Venda', 'Escritura Pública de Compra e Venda',
        )
        payload['acts'][0]['titulo'] = self._campo(
            'ESCRITURA PÚBLICA DE COMPRA E VENDA',
            'Escritura Pública de Compra e Venda',
        )

        resultado = self._prefill(payload)

        self.assertEqual(
            resultado['form_data']['titulo_transacao'],
            'Escritura pública de compra e venda',
        )
        self.assertEqual(
            resultado['form_data']['forma_transacao'], 'Compra e Venda',
        )

    def test_descricao_em_maiusculas_nao_e_convertida(self):
        payload = payload_averbacao(self.job.job_id)
        payload['acts'][0]['descricao'] = self._campo(
            'CONSTRUÇÃO DE CASA SEDE', 'averbação de construção de casa sede',
        )

        resultado = self._prefill(payload)

        self.assertEqual(
            resultado['form_data']['descricao'], 'CONSTRUÇÃO DE CASA SEDE',
        )
