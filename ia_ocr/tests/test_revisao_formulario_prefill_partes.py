"""``PartesTest`` — migração VERBATIM de
``ia_ocr/tests/test_revisao_formulario_prefill.py`` (Etapa 13 do
plano de 400 linhas).

``PartesCadastroTest`` (novo) cobre a sugestão vinda DO CADASTRO: leitura
com espaços nas bordas e o casamento Unicode do ``iexact`` no PostgreSQL.
"""
import json
import unittest

from django.db import connection
from dominial.models import Pessoas
from ia_ocr.formulario import prefill_do_ato

from .payloads_extracao import _parte, payload_registro
from .test_revisao_formulario_prefill_base import PrefillBase

class PartesTestParte:
    def test_partes_no_formato_do_pessoa_form(self):
        resultado = self._prefill(payload_registro(self.job.job_id))

        # Sem cadastro, o nome lido CAIXA ALTA vira sugestão em caixa mista.
        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'João da Silva'},
            {'id': '', 'nome': 'Maria da Silva'},
        ])
        self.assertEqual(resultado['adquirentes'], [
            {'id': '', 'nome': 'Pedro Santos'},
        ])

    def test_pessoa_escolhida_leva_id_e_nome_do_cadastro(self):
        pessoa = Pessoas.objects.create(nome='João da Silva (cadastro)')
        extracao = self._aberta(payload_registro(self.job.job_id))
        extracao.campos.filter(chave='/acts/0/partes/0').update(
            pessoa_escolhida=pessoa,
        )
        extracao.campos.filter(chave='/acts/0/partes/1').update(criar_novo=True)

        resultado = prefill_do_ato(extracao, 0, self.documento)

        self.assertEqual(resultado['transmitentes'], [
            {'id': str(pessoa.pk), 'nome': 'João da Silva (cadastro)'},
            {'id': '', 'nome': 'Maria da Silva'},
        ])
        self.assertFalse(Pessoas.objects.filter(nome='MARIA DA SILVA').exists())

    def test_nome_ja_cadastrado_sem_escolha_usa_o_do_cadastro(self):
        # Sem acento no nome lido: o iexact do SQLite só ignora caixa ASCII.
        # Os dois formatos do cadastro provam que a sugestão vem DELE — a
        # conversão (``nome_de_pessoa``) só reproduziria 'Joao da Silva'.
        self._assegura_sugestao_do_nome_do_cadastro('Joao da Silva')

    def test_nome_ja_cadastrado_em_caixa_alta_usa_o_do_cadastro(self):
        self._assegura_sugestao_do_nome_do_cadastro('JOAO DA SILVA')

    def _assegura_sugestao_do_nome_do_cadastro(self, nome_no_cadastro):
        # addCleanup: a pessoa sai MESMO se a asserção falhar — e um método
        # por grafia do cadastro, para que uma não vire homônimo da outra
        # (``addCleanup`` roda no fim do teste, não no fim da iteração).
        pessoa = Pessoas.objects.create(nome=nome_no_cadastro)
        self.addCleanup(pessoa.delete)
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['partes'] = [
            _parte('transmitente', 'JOAO DA SILVA'),
        ]

        resultado = self._prefill(payload)

        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': nome_no_cadastro},
        ])

    def test_grafias_diferentes_do_mesmo_nome_no_cadastro_nao_decidem(self):
        Pessoas.objects.create(nome='Joao Da Silva')
        Pessoas.objects.create(nome='JOAO DA SILVA')
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['partes'] = [_parte('transmitente', 'JOAO DA SILVA')]

        resultado = self._prefill(payload)

        # Homônimos de grafias distintas: o texto lido vence (conversão).
        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'Joao da Silva'},
        ])

    def test_conjuge_e_parte_descartada_ficam_de_fora(self):
        extracao = self._aberta(payload_registro(self.job.job_id))
        extracao.campos.filter(chave='/acts/0/partes/0').update(
            valor_final='conjuge', status_revisao='editado',
        )
        extracao.campos.filter(chave='/acts/0/partes/2').update(
            status_revisao='descartado',
        )

        resultado = prefill_do_ato(extracao, 0, self.documento)

        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'Maria da Silva'},
        ])
        self.assertEqual(resultado['adquirentes'], [])

    def test_cpf_e_rg_nao_aparecem_em_lugar_nenhum(self):
        resultado = self._prefill(payload_registro(self.job.job_id))

        serializado = json.dumps(resultado, ensure_ascii=False, default=str)
        for sensivel in ('123.456.789-00', '12345678900', '987.654.321-00'):
            self.assertNotIn(sensivel, serializado)


class PartesCadastroTest(PrefillBase):
    """Sugestão vinda DO CADASTRO quando o nome lido casar por ``iexact``."""

    def test_leitura_com_espacos_nas_bordas_usa_o_do_cadastro(self):
        # A leitura pode chegar com espaços nas bordas (" JOAO FICTICIO "):
        # o casamento é pelo miolo (``_chave_do_nome`` faz strip) e a
        # sugestão é o nome COMO ESTÁ no cadastro.
        Pessoas.objects.create(nome='JOAO FICTICIO')
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['partes'] = [
            _parte('transmitente', ' JOAO FICTICIO '),
        ]

        resultado = self._prefill(payload)

        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'JOAO FICTICIO'},
        ])

    @unittest.skipUnless(
        connection.vendor == 'postgresql',
        'O iexact do SQLite só ignora caixa ASCII; produção e o servidor de '
        'teste usam PostgreSQL, onde a caixa Unicode também casa.',
    )
    def test_acento_casado_pelo_iexact_usa_o_do_cadastro(self):
        # No PostgreSQL (produção e servidor de teste) o iexact ignora a
        # caixa Unicode: "JOÃO FICTÍCIO" casa com o cadastro "João FICTÍCIO".
        # No SQLite este casamento não existe (acento muda a caixa) — não é
        # comportamento a forçar aqui.
        Pessoas.objects.create(nome='João FICTÍCIO')
        payload = payload_registro(self.job.job_id)
        payload['acts'][0]['partes'] = [
            _parte('transmitente', 'JOÃO FICTÍCIO'),
        ]

        resultado = self._prefill(payload)

        self.assertEqual(resultado['transmitentes'], [
            {'id': '', 'nome': 'João FICTÍCIO'},
        ])
