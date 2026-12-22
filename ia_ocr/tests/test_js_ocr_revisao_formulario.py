"""Teste do JS da revisão dentro do formulário de lançamento (I-14 / #341).

Os harnesses ``ia_ocr/tests/js/ocr_revisao_formulario*.test.js`` carregam
``static/dominial/js/ocr_revisao_formulario.js`` no Node puro (sem
dependências) e conferem: número da origem com ponto de milhar, selo de
evidência, navegação entre atos e as confirmações de saída, reextração e
"não lançar" (o harness de confirmações existe para o limite de 400 linhas
por arquivo). ``ia_origens_adicionais.test.js`` carrega o origem_simples.js
REAL junto do JS das origens extras (fase 3.5), e
``ia_origens_adicionais_carregamento.test.js`` cobre o carregamento das
origens herdadas, ``.error`` e foco. Aqui só orquestramos o Node (mesmo
padrão de ``test_js_ocr_revisao.py``).
"""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HARNESSES = (
    "ocr_revisao_formulario.test.js",
    "ocr_revisao_formulario_confirmacoes.test.js",
    "ia_origens_adicionais.test.js",
    "ia_origens_adicionais_pura.test.js",
    "ia_origens_adicionais_carregamento.test.js",
)


class TesteJsOcrRevisaoFormulario(unittest.TestCase):
    def test_ocr_revisao_formulario_js_passa_no_harness_node(self):
        diretorio = Path(__file__).resolve().parent / "js"
        for nome in HARNESSES:
            with self.subTest(harness=nome):
                if shutil.which("node") is None:
                    print(
                        "AVISO: node ausente no PATH — teste de JS do "
                        "formulário da revisão PULADO",
                        file=sys.stderr,
                    )
                    self.skipTest("AVISO: node ausente no PATH")
                resultado = subprocess.run(
                    ["node", str(diretorio / nome)],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                self.assertEqual(
                    resultado.returncode,
                    0,
                    "harness Node falhou (rc=%s)\n--- stdout ---\n%s\n"
                    "--- stderr ---\n%s"
                    % (
                        resultado.returncode,
                        resultado.stdout,
                        resultado.stderr,
                    ),
                )
