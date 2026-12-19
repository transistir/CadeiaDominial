"""Testa a normalização de entrada de área no mesmo harness Node do projeto."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path


TESTE_JS = Path(__file__).resolve().parent / "js" / "area_br.test.js"
AVISO_SEM_NODE = "AVISO: node ausente no PATH — teste de JS de área PULADO"


class TesteJsAreaBr(unittest.TestCase):
    def test_normalizacao_de_area_no_harness_node(self):
        if shutil.which("node") is None:
            print(AVISO_SEM_NODE, file=sys.stderr)
            self.skipTest(AVISO_SEM_NODE)
        resultado = subprocess.run(
            ["node", str(TESTE_JS)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(
            resultado.returncode,
            0,
            "harness Node falhou (rc=%s)\n--- stdout ---\n%s\n--- stderr ---\n%s"
            % (resultado.returncode, resultado.stdout, resultado.stderr),
        )
