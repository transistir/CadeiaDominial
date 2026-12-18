"""Texto só-``raw`` no prefill: sugestão marcada, nunca descarte silencioso.

Cenário do card ``fix/raw-text-sugestao``: campo de texto com ``raw``
preenchido e ``normalized`` nulo. O prefill deve exibir o ``raw`` (strip)
como sugestão, sem gravar ``valor_final``. Para forma/título/descrição a
linha é FORÇADA a ``requer_revisao=True`` — mesmo com ``requer_revisao``
``False`` do serviço — e ganha a pendência bloqueante ``revisao_pendente``.
Campos numéricos/data seguem sem fallback.
"""

from ia_ocr.formulario import prefill_do_ato
from ia_ocr.formulario.prefill import MOTIVO_TEXTO_DO_RAW, TEXTO_TEXTO_DO_RAW
from ia_ocr.revisao import (
    RevisaoInvalidada,
    _montar_dados,
    dados_revisados,
    pendencias,
)
from ia_ocr.revisao_ato.banner import grupos_do_banner

from .payloads_extracao import _campo as campo_a3
from .test_revisao_formulario_prefill_base import PrefillBase

# Motivos das derivações que leem o canônico do A3 — swap, vocabulário e
# data do instrumento — e que o ``raw`` NÃO pode disparar.
MOTIVO_SWAP_FORMA_TITULO = 'forma_titulo_reinterpretados'
MOTIVO_DATA_DO_INSTRUMENTO = 'data_transacao_do_instrumento'
MOTIVO_VOCABULARIO_DA_FORMA = 'forma_ajustada_vocabulario'


class RawSugestaoTest(PrefillBase):
    def _so_raw(self, raw, requer_revisao=True):
        """Folha A3 sem canônico: só o texto lido (e a marca de revisão)."""
        return {
            'raw': raw,
            'normalized': None,
            'confianca': 0.95,
            'requer_revisao': requer_revisao,
        }

    def _aberta_e_prefill(self, payload):
        extracao = self._aberta(payload)
        return extracao, prefill_do_ato(extracao, 0, self.documento)

    def _motivos(self, extracao):
        return [
            (item['chave'], item['motivo']) for item in pendencias(extracao)
        ]

    def test_forma_so_raw_vira_sugestao_marcada_para_revisao(self):
        extracao, resultado = self._aberta_e_prefill(self._averbacao(
            forma=self._so_raw('  Retificação de área  '),
        ))

        self.assertEqual(
            resultado['form_data']['forma_averbacao'], 'Retificação de área',
        )
        self.assertIn(
            ('/acts/0/forma', 'revisao_pendente'), self._motivos(extracao),
        )
        # Sugestão de tela: o prefill não decide nem grava o raw.
        campo = extracao.campos.get(chave='/acts/0/forma')
        self.assertIsNone(campo.valor_final)
        self.assertIsNone(campo.normalized)

    def test_titulo_e_descricao_so_raw_vao_para_os_seus_inputs(self):
        extracao, resultado = self._aberta_e_prefill(self._averbacao(
            titulo=self._so_raw('Compra e Venda'),
            descricao=self._so_raw('Averbação de construção de casa sede'),
        ))

        self.assertEqual(
            resultado['form_data']['titulo_transacao'], 'Compra e Venda',
        )
        self.assertEqual(
            resultado['form_data']['descricao'],
            'Averbação de construção de casa sede',
        )
        motivos = self._motivos(extracao)
        self.assertIn(('/acts/0/titulo', 'revisao_pendente'), motivos)
        self.assertIn(('/acts/0/descricao', 'revisao_pendente'), motivos)

    def test_data_e_data_transacao_so_raw_continuam_sem_fallback(self):
        # Texto que NÃO casa com ``data_do_raw``: nada de data inventada.
        ambiguo = 'doze de março de mil novecentos e oitenta e cinco'
        resultado = self._prefill(self._averbacao(
            data=self._so_raw(ambiguo),
            data_transacao=self._so_raw(ambiguo),
        ))

        self.assertNotIn('data', resultado['form_data'])
        self.assertNotIn('data_transacao', resultado['form_data'])

    def test_normalized_presente_vence_o_raw(self):
        resultado = self._prefill(self._averbacao(
            forma=campo_a3(
                'Retificação', 'Av-1/42.718', raw='Texto bruto da forma',
            ),
            titulo=campo_a3(
                'Compra e Venda', 'Av-1/42.718', raw='Texto bruto do título',
            ),
        ))

        self.assertEqual(
            resultado['form_data']['forma_averbacao'], 'Retificação',
        )
        self.assertEqual(
            resultado['form_data']['titulo_transacao'], 'Compra e Venda',
        )
        # O canônico venceu: nenhuma pendência informativa do raw.
        self.assertEqual(
            [
                item for item in resultado['pendencias']
                if item['motivo'] == MOTIVO_TEXTO_DO_RAW
            ],
            [],
        )

    def test_forma_descartada_nao_volta_com_o_raw(self):
        # Mesmo guard do fallback da data: descartar é decisão humana, o
        # raw não pode ressuscitar o valor na tela.
        extracao = self._aberta(self._averbacao(
            forma=self._so_raw('Retificação de área'),
        ))
        extracao.campos.filter(chave='/acts/0/forma').update(
            status_revisao='descartado',
        )

        resultado = prefill_do_ato(extracao, 0, self.documento)

        self.assertNotIn('forma_averbacao', resultado['form_data'])
        self.assertNotIn(
            ('/acts/0/forma', 'revisao_pendente'), self._motivos(extracao),
        )
        # Sem o raw no input, também não há a pendência informativa dele.
        self.assertEqual(
            [
                item for item in resultado['pendencias']
                if item['motivo'] == MOTIVO_TEXTO_DO_RAW
            ],
            [],
        )

    def test_texto_editado_para_vazio_nao_ressuscita_raw(self):
        # Mesma trava do descarte: editar para vazio é decisão humana, e
        # ``''`` não é ``None`` — o guard ``campo.valor_final is not None``
        # do fallback vale também para a string vazia, o revisor acabou de
        # apagar a leitura e o ``raw`` não pode devolvê-la ao input.
        extracao = self._aberta(self._averbacao(
            forma=self._so_raw('Retificação de área'),
        ))
        extracao.campos.filter(chave='/acts/0/forma').update(valor_final='')

        resultado = prefill_do_ato(extracao, 0, self.documento)

        self.assertNotIn('forma_averbacao', resultado['form_data'])
        # Sem ``raw`` no input, sem a pendência informativa da sugestão.
        self.assertEqual(
            [
                item for item in resultado['pendencias']
                if item['motivo'] == MOTIVO_TEXTO_DO_RAW
            ],
            [],
        )

    def test_raw_sem_canonico_nao_dispara_swap_vocabulario_nem_data_do_instrumento(self):
        # A MESMA dupla de ``SwapFormaTituloTest``/``DataDoInstrumentoTest``
        # (``test_entrega_forma_titulo_data``): como canônicos, forma de
        # instrumento + título de natureza trocam de input, o vocabulário
        # reescreve ``Venda e Compra`` e a data do instrumento vira
        # ``data_transacao``. Só-raw, os textos são APENAS a sugestão dos
        # seus próprios inputs — swap, vocabulário e data do instrumento
        # continuam lendo só o canônico do A3. O ato é o de transmissão
        # (``_registro``), a quem a ``data_transacao`` pertence: nem a data
        # por extenso dentro do ``raw`` da forma, nem a data completa no
        # ``raw`` do próprio campo, viram data do input.
        resultado = self._prefill(self._registro(
            forma=self._so_raw('Escritura pública de 10 de abril de 2015'),
            titulo=self._so_raw('Venda e Compra'),
            data_transacao=self._so_raw('10/04/2015'),
        ))

        self.assertEqual(
            resultado['form_data']['forma_transacao'],
            'Escritura pública de 10 de abril de 2015',
        )
        self.assertEqual(
            resultado['form_data']['titulo_transacao'], 'Venda e Compra',
        )
        self.assertNotIn('data_transacao', resultado['form_data'])
        motivos = {item['motivo'] for item in resultado['pendencias']}
        self.assertNotIn(MOTIVO_SWAP_FORMA_TITULO, motivos)
        self.assertNotIn(MOTIVO_DATA_DO_INSTRUMENTO, motivos)
        self.assertNotIn(MOTIVO_VOCABULARIO_DA_FORMA, motivos)

    def test_importacao_nao_grava_texto_so_raw_sem_decisao_humana(self):
        self.job.status = 'revisado'
        self.job.save(update_fields=['status'])
        extracao = self._extracao(self._averbacao(
            forma=self._so_raw('Retificação de área'),
        ))

        self.assertIn(
            ('/acts/0/forma', 'revisao_pendente'), self._motivos(extracao),
        )
        with self.assertRaises(RevisaoInvalidada):
            dados_revisados(extracao)
        # O raw é sugestão de tela: não entra no ato importável.
        self.assertIsNone(_montar_dados(extracao).atos[0].forma)


class RawSugestaoNaTelaAtivaTest(PrefillBase):
    """A marca do fallback tem de chegar à tela ATIVA (``revisar_ato_ocr``).

    O aviso da tela vem de ``grupos_do_banner``, não do card aposentado de
    ``views/campos``. Aqui a prova é sempre pelo banner.
    """

    def _so_raw(self, raw, requer_revisao=True):
        return {
            'raw': raw,
            'normalized': None,
            'confianca': 0.95,
            'requer_revisao': requer_revisao,
        }

    def _prefill_e_banner(self, payload):
        extracao = self._aberta(payload)
        resultado = prefill_do_ato(extracao, 0, self.documento)
        return extracao, resultado, grupos_do_banner(resultado, extracao, 0)

    def _avisos_do_raw(self, banner):
        return [
            aviso for aviso in banner['avisos']
            if aviso['motivo'] == MOTIVO_TEXTO_DO_RAW
        ]

    def _motivos(self, extracao):
        return [
            (item['chave'], item['motivo']) for item in pendencias(extracao)
        ]

    def test_forma_titulo_e_descricao_avisam_na_tela_ativa(self):
        extracao, resultado, banner = self._prefill_e_banner(self._averbacao(
            forma=self._so_raw('Retificação de área'),
            titulo=self._so_raw('Compra e Venda'),
            descricao=self._so_raw('Averbação de construção de casa sede'),
        ))

        self.assertEqual(
            resultado['form_data']['forma_averbacao'], 'Retificação de área',
        )
        self.assertEqual(
            resultado['form_data']['titulo_transacao'], 'Compra e Venda',
        )
        self.assertEqual(
            resultado['form_data']['descricao'],
            'Averbação de construção de casa sede',
        )
        avisos = self._avisos_do_raw(banner)
        self.assertEqual(
            sorted(aviso['rotulo'] for aviso in avisos),
            ['Descrição', 'Forma', 'Título'],
        )
        for aviso in avisos:
            self.assertEqual(aviso['texto'], TEXTO_TEXTO_DO_RAW)
            self.assertFalse(aviso['bloqueante'])

    def test_texto_so_raw_forca_requer_revisao_mesmo_com_flag_false(self):
        # P1 da revisão de 11/12: texto de forma/título/descrição que chega
        # só com ``raw`` (sem canônico) é SUGESTÃO — o revisor tem de passar
        # por ele. Mesmo com o serviço dizendo ``requer_revisao=False``, a
        # linha nasce com a marca e ganha a pendência bloqueante
        # ``revisao_pendente``; o aviso informativo do raw no banner é outra
        # camada e continua aparecendo.
        payload = self._averbacao(forma=self._so_raw('  Retificação de área  '))
        payload['acts'][0]['forma']['requer_revisao'] = False

        extracao, resultado, banner = self._prefill_e_banner(payload)

        self.assertEqual(
            resultado['form_data']['forma_averbacao'], 'Retificação de área',
        )
        avisos = self._avisos_do_raw(banner)
        self.assertEqual(len(avisos), 1)
        aviso = avisos[0]
        self.assertEqual(aviso['motivo'], MOTIVO_TEXTO_DO_RAW)
        self.assertEqual(aviso['rotulo'], 'Forma')
        self.assertFalse(aviso['bloqueante'])
        motivos = self._motivos(extracao)
        self.assertIn(('/acts/0/forma', 'revisao_pendente'), motivos)
        linha = extracao.campos.get(chave='/acts/0/forma')
        self.assertTrue(linha.requer_revisao)

    def test_titulo_e_descricao_so_raw_tambem_forcam_a_marca_com_flag_false(self):
        # O MESMO P1 da forma para os outros dois textos do escopo da regex
        # (``_FOLHAS_DE_TEXTO_DO_ATO``): título e descrição só-raw com
        # ``requer_revisao=False`` do serviço também nascem marcados, com o
        # aviso informativo do raw no banner E a pendência bloqueante.
        extracao, resultado, banner = self._prefill_e_banner(self._averbacao(
            titulo=self._so_raw('Compra e Venda', requer_revisao=False),
            descricao=self._so_raw(
                'Averbação de construção de casa sede', requer_revisao=False,
            ),
        ))

        self.assertEqual(
            resultado['form_data']['titulo_transacao'], 'Compra e Venda',
        )
        self.assertEqual(
            resultado['form_data']['descricao'],
            'Averbação de construção de casa sede',
        )
        self.assertEqual(
            sorted(aviso['rotulo'] for aviso in self._avisos_do_raw(banner)),
            ['Descrição', 'Título'],
        )
        motivos = self._motivos(extracao)
        self.assertIn(('/acts/0/titulo', 'revisao_pendente'), motivos)
        self.assertIn(('/acts/0/descricao', 'revisao_pendente'), motivos)
        self.assertTrue(
            extracao.campos.get(chave='/acts/0/titulo').requer_revisao,
        )
        self.assertTrue(
            extracao.campos.get(chave='/acts/0/descricao').requer_revisao,
        )

    def test_normalized_vazio_ou_branco_deixa_o_raw_vencer(self):
        for normalized in ('', '   '):
            with self.subTest(normalized=normalized):
                resultado = self._prefill(self._averbacao(
                    forma=campo_a3(
                        normalized, 'Av-1/42.718',
                        raw='  Retificação de área  ',
                    ),
                ))

                self.assertEqual(
                    resultado['form_data']['forma_averbacao'],
                    'Retificação de área',
                )

    def test_raw_em_branco_nao_entra_nem_avisa(self):
        # ``raw`` vazio ou só de espaços não é sugestão legível: nada no
        # input, nada no banner — e a marca de revisão NÃO é forçada, pois
        # ``_texto_so_raw`` exige texto lido; prevalece o flag do serviço.
        for raw in ('', '   '):
            with self.subTest(raw=raw):
                extracao, resultado, banner = self._prefill_e_banner(
                    self._averbacao(
                        forma=self._so_raw(raw, requer_revisao=False),
                    ),
                )

                self.assertNotIn('forma_averbacao', resultado['form_data'])
                self.assertEqual(self._avisos_do_raw(banner), [])
                linha = extracao.campos.get(chave='/acts/0/forma')
                self.assertFalse(linha.requer_revisao)
                motivos = self._motivos(extracao)
                self.assertNotIn(
                    ('/acts/0/forma', 'revisao_pendente'), motivos,
                )

    def test_observacoes_so_raw_fora_do_escopo_nao_forcam_a_marca(self):
        # ``_FOLHAS_DE_TEXTO_DO_ATO`` cobre SÓ forma/título/descrição: os
        # outros textos do ato (observações, livro/folha, partes) seguem
        # com a flag do serviço — sem marca forçada, sem pendência
        # bloqueante e sem o aviso informativo do raw no banner.
        extracao, resultado, banner = self._prefill_e_banner(self._averbacao(
            observacoes=self._so_raw(
                'construção concluída em 2019', requer_revisao=False,
            ),
        ))

        self.assertNotIn('observacoes', resultado['form_data'])
        self.assertEqual(self._avisos_do_raw(banner), [])
        linha = extracao.campos.get(chave='/acts/0/observacoes')
        self.assertFalse(linha.requer_revisao)
        motivos = self._motivos(extracao)
        self.assertNotIn(
            ('/acts/0/observacoes', 'revisao_pendente'), motivos,
        )

    def test_data_e_numeros_sem_normalizado_continuam_sem_fallback(self):
        extracao, resultado, banner = self._prefill_e_banner(self._averbacao(
            data_transacao=campo_a3(None, '12/03/1985', raw='12/03/1985'),
            area=campo_a3(
                None, 'doze hectares e meio', raw='doze hectares e meio',
                unidade='ha',
            ),
            valor_transacao=campo_a3(
                None, 'R$ 1.000,00', raw='R$ 1.000,00',
            ),
        ))

        self.assertNotIn('data_transacao', resultado['form_data'])
        self.assertNotIn('area', resultado['form_data'])
        self.assertNotIn('valor_transacao', resultado['form_data'])
        self.assertEqual(self._avisos_do_raw(banner), [])
