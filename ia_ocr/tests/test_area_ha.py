"""#373 — área em hectares com 4 casas: conversão e pré-preenchimento."""

from decimal import Decimal

from django.test import SimpleTestCase

from dominial.utils.formatacao_utils import formatar_area_ha
from ia_ocr.formulario import prefill_do_ato
from ia_ocr.revisao.area_ha import converter_para_hectares

from .test_revisao_formulario_prefill_base import PrefillBase


class ConverterParaHectaresTest(SimpleTestCase):
    """Conversão só com unidade explícita ou composto hectare/are/centiare."""

    def test_metro_quadrado_divide_por_dez_mil(self):
        for unidade in ('m2', 'm²'):
            with self.subTest(unidade=unidade):
                self.assertEqual(
                    converter_para_hectares('12.345,67 m²', unidade),
                    Decimal('1.2346'),
                )

    def test_hectare_nao_divide(self):
        self.assertEqual(
            converter_para_hectares('1.234,5678 ha', 'ha'),
            Decimal('1234.5678'),
        )
        self.assertEqual(
            converter_para_hectares('1.234,5678 ha', None),
            Decimal('1234.5678'),
        )

    def test_composto_hectare_are_centiare(self):
        for texto in (
            '169 hectares, 09 ares e 40 centiares',
            '169 ha, 9 a e 40 ca',
        ):
            with self.subTest(texto=texto):
                self.assertEqual(
                    converter_para_hectares(texto, None), Decimal('169.0940'),
                )

    def test_composto_sem_centiares(self):
        self.assertEqual(
            converter_para_hectares('0,5 hectares e 10 ares', None),
            Decimal('0.6000'),
        )

    def test_composto_hectare_e_metro_quadrado(self):
        # Regra do dono (extração real T3046): "12 ha e 5.000 m²" é
        # hectares + m²/10.000; no composto o ponto de 3 dígitos é milhar.
        for texto, esperado in (
            ('12 ha e 5.000 m²', Decimal('12.5000')),
            ('12 hectares e 5.000 m²', Decimal('12.5000')),
            ('12 ha, 5.000 m²', Decimal('12.5000')),
            ('12 ha 5.000 m²', Decimal('12.5000')),
            ('12 ha e 5.000 m2', Decimal('12.5000')),
            ('12 ha e 500 m²', Decimal('12.0500')),
            ('1.069 ha e 5.000 m²', Decimal('1069.5000')),
        ):
            with self.subTest(texto=texto):
                self.assertEqual(
                    converter_para_hectares(texto, None), esperado,
                )

    def test_composto_ha_m2_recusa_repeticao_e_fracionario(self):
        # Mesma área repetida em outra unidade ("12,5 ha, 125.000 m²")
        # dobraria a soma; hectares do composto tem de ser inteiro e os
        # m² valem de 0 a 9.999 (espelha os limites do composto ha/a/ca).
        for texto in (
            '12,5 ha, 125.000 m²',
            '12,50 ha 125.000,00 m²',
            '0,25 ha, 2.500 m²',
            '1 ha, 10.000 m²',
            '0,5 ha e 10.000 m²',
            '12,5 ha e 5.000 m²',
        ):
            with self.subTest(texto=texto):
                self.assertIsNone(converter_para_hectares(texto, None))

    def test_composto_ha_m2_aceita_somente_enum_ha(self):
        self.assertEqual(
            converter_para_hectares('12 ha e 5.000 m²', 'ha'),
            Decimal('12.5000'),
        )
        for unidade in ('m2', 'm²', 'alqueires'):
            with self.subTest(unidade=unidade):
                self.assertIsNone(
                    converter_para_hectares('12 ha e 5.000 m²', unidade),
                )

    def test_composto_ha_m2_recusa_sobra_negativo_e_zero(self):
        for texto in (
            '12 ha e 5.000', '12 ha e 5.000 m', '12 ha e 5.000 m²/ha',
            '12 ha e nove m²', '-12 ha e 5.000 m²', '0 ha e 0 m²',
            '12 ha e 5.000 m² e 3 m²', '12 ha e 5.000 alqueires',
        ):
            with self.subTest(texto=texto):
                self.assertIsNone(converter_para_hectares(texto, None))

    def test_composto_ha_m2_confronta_normalizado(self):
        self.assertEqual(
            converter_para_hectares('12 ha e 5.000 m²', None, '12.5'),
            Decimal('12.5000'),
        )
        self.assertIsNone(
            converter_para_hectares('12 ha e 5.000 m²', None, '12.6'),
        )

    def test_sem_unidade_e_sem_composto_nao_converte(self):
        self.assertIsNone(converter_para_hectares('1.234,5678', None))

    def test_alqueires_nao_converte(self):
        self.assertIsNone(
            converter_para_hectares('12,5 alqueires', 'alqueires'),
        )

    def test_arredondamento_half_up(self):
        # 0,00005 → 0,0001 (banker's rounding daria 0,0000).
        self.assertEqual(
            converter_para_hectares('0,00005 ha', 'ha'), Decimal('0.0001'),
        )

    def test_zero_negativo_e_lixo_nao_convertem(self):
        for raw, unidade in (
            ('0 ha', 'ha'), ('-5 ha', 'ha'), ('abc ha', 'ha'), ('', 'ha'),
            (None, 'ha'),
        ):
            with self.subTest(raw=raw):
                self.assertIsNone(converter_para_hectares(raw, unidade))


class AreaHaPrefillTest(PrefillBase):
    """Prefill consome o canônico convertido; sem conversão, mantém pendência."""

    def _com_area(self, normalizado, trecho, unidade, raw=None):
        area = {
            **self._campo(normalizado, trecho), 'unidade': unidade,
            'raw': raw or trecho,
        }
        return self._registro(area=area)

    def test_area_metro_quadrado_convertida_nao_gera_pendencia(self):
        extracao = self._aberta(self._com_area(
            None, 'área construída 120,00 m2', 'm2', raw='120,00 m2',
        ))
        resultado = prefill_do_ato(extracao, 0, self.documento)
        campo = extracao.campos.get(chave='/acts/0/area')

        self.assertEqual(resultado['form_data']['area'], '0.0120')
        self.assertFalse(any(
            aviso['motivo'] == 'unidade_area'
            for aviso in resultado['pendencias']
        ))
        self.assertNotIn('unidade_area', campo.motivos_revisao)

    def test_area_sem_unidade_mantem_pendencia(self):
        resultado = self._prefill(self._com_area(
            '1234.5678', 'área 1.234,5678', None, raw='1.234,5678',
        ))

        self.assertNotIn('area', resultado['form_data'])
        self.assertTrue(any(
            aviso['motivo'] == 'unidade_area'
            for aviso in resultado['pendencias']
        ))

    def test_area_composta_ha_m2_preenche_sem_pendencia(self):
        extracao = self._aberta(self._com_area(
            None, 'área 12,50 ha', '', raw='12 ha e 5.000 m²',
        ))

        resultado = prefill_do_ato(extracao, 0, self.documento)
        campo = extracao.campos.get(chave='/acts/0/area')

        self.assertEqual(resultado['form_data']['area'], '12.5000')
        self.assertFalse(any(
            aviso['motivo'] == 'unidade_area'
            for aviso in resultado['pendencias']
        ))
        self.assertNotIn('unidade_area', campo.motivos_revisao)
        self.assertEqual(campo.normalized, '12.5000')

    def test_area_composta_ha_m2_com_enum_ha_confirma_o_canonico(self):
        # Caminho do hectares_confirmados: o canônico com ≤ 4 casas volta
        # sem casas inventadas; o valor é o mesmo (4 casas entram na
        # persistência, decimal(12,4)).
        extracao = self._aberta(self._com_area(
            '12.5', 'área 12,50 ha', 'ha', raw='12 ha e 5.000 m²',
        ))

        resultado = prefill_do_ato(extracao, 0, self.documento)
        campo = extracao.campos.get(chave='/acts/0/area')

        self.assertEqual(resultado['form_data']['area'], '12.5')
        self.assertNotIn('unidade_area', campo.motivos_revisao)
        self.assertEqual(campo.normalized, '12.5')

    def test_area_composta_ha_m2_canonico_divergente_mantem_pendencia(self):
        extracao = self._aberta(self._com_area(
            '12.6', 'área 12,50 ha', 'ha', raw='12 ha e 5.000 m²',
        ))

        resultado = prefill_do_ato(extracao, 0, self.documento)
        campo = extracao.campos.get(chave='/acts/0/area')

        self.assertNotIn('area', resultado['form_data'])
        self.assertTrue(any(
            aviso['motivo'] == 'unidade_area'
            for aviso in resultado['pendencias']
        ))
        self.assertIn('unidade_area', campo.motivos_revisao)


class FormatarAreaHaTest(SimpleTestCase):
    """Exibição em 4 casas; zero explícito aparece como 0,0000."""

    def test_quatro_casas_com_virgula(self):
        self.assertEqual(formatar_area_ha(Decimal('169.0940')), '169,0940')

    def test_zero_exibe_zero_formatado(self):
        self.assertEqual(formatar_area_ha(Decimal('0.0000')), '0,0000')
