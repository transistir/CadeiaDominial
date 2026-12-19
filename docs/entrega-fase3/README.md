# Entrega da Fase 3 — fluxo assistido por OCR

Este guia cobre o caminho do PDF até a gravação dos atos na cadeia dominial.
A IA sugere; o usuário confere e decide o que será salvo.

## Fluxo de uso

1. **Abra o documento e anexe o PDF.**
   - Na tela **Anexar Arquivo Digital**, URL
     `/dominial/tis/<ti>/imovel/<imovel>/documento/<documento>/upload-digital/`,
     selecione o PDF e clique em **Anexar**.
   - O arquivo deve ter até 20 MB.

2. **Inicie o OCR.**
   - Na mesma tela, localize o card **Extrair texto com IA**.
   - Clique em **Extrair texto com IA** e acompanhe o estado no card.
   - O processamento pode demorar; mantenha a página aberta ou volte à tela de
     upload para consultar o card.

3. **Revise o texto.**
   - Quando o card liberar a ação, clique em **Revisar texto**.
   - Na tela **Confirmar texto do OCR**, URL terminada em
     `/ocr-job/<job>/texto/`, confira cada página com o PDF original.
   - Corrija o texto quando necessário e clique em **Confirmar página**.
   - Todas as páginas precisam estar confirmadas antes da extração.
   - O botão **Reprocessar OCR** inicia outro ciclo somente para um job
     concluído e ainda não confirmado. Se o documento já foi confirmado ou
     importado, faça um novo upload do PDF para obter nova leitura.

4. **Extraia os campos.**
   - Na área **Ações do texto**, clique em **Extrair campos**.
   - O sistema aplica o schema de extração e abre a revisão dos atos.

5. **Revise cada ato.**
   - A entrada `/ocr-job/<job>/revisar/` leva ao primeiro ato pendente.
   - A URL `/ocr-job/<job>/revisar/<indice>/` mostra a tela **Revisar
     Lançamento**, com o formulário real e a sidebar **Atos da extração**.
   - Compare os campos sugeridos e suas evidências com o PDF. Edite o que for
     necessário. Pendências bloqueantes impedem apenas o ato afetado.

6. **Salve ato a ato.**
   - Clique em **Salvar Lançamento** somente depois da conferência.
   - O sistema grava um lançamento por ato e segue para o próximo pendente.
   - Ao concluir, abra o detalhe do lançamento para consultar o painel
     **Importado com IA** e o link para o PDF de origem, quando disponível.

## Testes sem GPU

Os testes usam stubs e mocks locais; não exigem GPU nem o serviço OCR real.
Execute a partir da raiz do repositório:

```bash
python3 manage.py test \
  dominial.tests.test_documento_digital \
  ia_ocr.tests.test_ocr_smoke \
  ia_ocr.tests.test_extracao_schema \
  ia_ocr.tests.test_texto_views \
  ia_ocr.tests.test_revisao_formulario_aceite \
  ia_ocr.tests.test_revisao_formulario_reextracao_p7 \
  ia_ocr.tests.test_427_observacoes_analista \
  dominial.tests.test_lancamento_detail_auditoria_ia
```

O CI de PR verifica tamanho de arquivos, mas não executa `manage.py test`. O
workflow de deploy de `develop` também não executa a suíte. Detalhes em
[TESTES.md](TESTES.md).

## Documentos desta entrega

- [Evidências dos critérios de aceite](EVIDENCIAS.md)
- [Limitações conhecidas](LIMITACOES_CONHECIDAS.md)
- [Execução e cobertura dos testes](TESTES.md)
