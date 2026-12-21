# Evidências dos critérios de aceite

Referências conferidas na base `8b28ea33` em 18/12/2026. O formato dos testes é
`arquivo::classe::teste`.

## Envio de PDF

- **Tela e rota:** `templates/dominial/upload_documento_digital.html`, tela
  **Anexar Arquivo Digital**, em
  `/dominial/tis/<ti>/imovel/<imovel>/documento/<documento>/upload-digital/`.
- **Implementação:** `dominial/views/documento_digital_views.py`, função
  `upload_documento_digital`; valida tipo, conteúdo e tamanho, cria
  `DocumentoDigital` e devolve o PDF ao card **Extrair texto com IA**.
- **Teste:**
  `dominial/tests/test_documento_digital.py::DocumentoDigitalTestCase::test_upload_pdf_fluxo_termina_no_card_ocr`.
- **Histórico:** commit `cabc7787` / PR #96 (upload) e commit `1b865f8b` /
  PR #279 (card e job de OCR).

## Extração por schema

- **Contrato:** `ia_ocr/schemas/umbelino-extracao-matricula-v1.1.json` e
  `ia_ocr/schemas/umbelino-extracao-matricula-v1.2.json`.
- **Destino e tela:** `ia_ocr/destinos.py` mapeia os campos; o resultado aparece
  no formulário `templates/dominial/lancamento_form.html`, um ato por vez.
- **Teste:**
  `ia_ocr/tests/test_extracao_schema.py::ValidarPayload::test_aceita_v1_2_com_livro_folha_data_da_transmissao_no_ato`.
- **Histórico:** commit `127daf2c` / PR #291 (extração estruturada),
  `8743eee4` / PR #305 (A3 v1.1) e `ffefb6f0` / PR #340 (A3 v1.2).

## Revisão e edição humana

- **Texto:** `templates/ia_ocr/confirmacao_texto.html`, tela **Confirmar texto
  do OCR**, URL terminada em `/ocr-job/<job>/texto/`; permite editar, confirmar
  por página e comparar o diff com o OCR original.
- **Atos:** `templates/dominial/lancamento_form.html` e
  `templates/ia_ocr/_revisao_sidebar.html`, tela **Revisar Lançamento**, URL
  `/ocr-job/<job>/revisar/<indice>/`; a navegação não grava e o usuário pode
  alterar os campos antes de salvar.
- **Testes:**
  - `ia_ocr/tests/test_texto_views.py::ConfirmarPaginaViewTest::test_confirmar_com_texto_editado_grava_o_texto_do_textarea`;
  - `ia_ocr/tests/test_revisao_formulario_aceite.py::AceiteFormularioTest::test_c1_tres_atos_navegam_sem_gravar`.
- **Histórico:** `e33cf95a` / PR #288 (revisão do texto), `6c3ead27` / PR
  #364 e `3e18f46a` / PR #366 (revisão ato a ato), `42187792` / PR #423
  (extração usa o texto revisado e exige todas as páginas confirmadas).

## Importação na cadeia

- **Ação:** o botão **Salvar Lançamento** do formulário chama o mesmo caminho
  de criação do lançamento manual.
- **Implementação:** `ia_ocr/revisao_ato/salvar.py::salvar_ato` grava o ato em
  transação, vincula origens e cria os rastros `ImportacaoIA`; GET e navegação
  não gravam.
- **Teste:**
  `ia_ocr/tests/test_revisao_formulario_aceite.py::AceiteFormularioTest::test_c6_ultimo_ato_importa_todos_com_auditoria_e_motivo`.
- **Histórico:** `e4f77a4c` / PR #310 (importação transacional) e `6c3ead27` /
  PR #364 (salvamento no formulário real). A reextração sem duplicar ato salvo
  está em `d6e31994` / PR #436.

## Vínculo com o documento original

- **Modelo:** `ia_ocr/models/registro.py::ImportacaoIA` guarda o ID do arquivo,
  página, job, usuário e objeto criado; o rastro permanece mesmo se as FKs do
  job ou do campo forem removidas.
- **Tela:** `templates/dominial/components/_lancamento_auditoria_ia.html`,
  incluído em `templates/dominial/lancamento_detail.html`, mostra **Importado
  com IA** e abre o PDF na página de evidência quando o arquivo existe.
- **Teste:**
  `dominial/tests/test_lancamento_detail_auditoria_ia.py::LancamentoDetailAuditoriaIATest::test_exibe_autor_data_origem_e_link_com_pagina`.
- **Histórico:** `e4f77a4c` / PR #310 (rastro da importação) e `41591286` / PR
  #438 (painel de auditoria no detalhe).

## Validação em homologação

- **Ambiente:** [https://ocr-teste.transistir.com](https://ocr-teste.transistir.com).
- **Prova funcional:** `docs/produto-3/MEDICAO_M6141_FLUXO_DEMO.md`, §2,
  registra em 27/11/2026 o fluxo completo em homologação: upload, OCR,
  extração, revisão, salvamento dos atos e abertura da cadeia, com respostas
  HTTP e registros conferidos.
- **Teste reproduzível sem GPU:**
  `ia_ocr/tests/test_ocr_smoke.py::OcrSmokeDocumentoDigitalTests::test_com_confirmar_processa_com_backend_real_e_finaliza_o_job` usa um serviço HTTP
  stub e valida job, páginas e persistência sem registrar o texto do documento.
- **Regressão I-8 e smoke:** o
  [PR #439](https://github.com/transistir/CadeiaDominial/pull/439), commit
  `8b28ea33`, acrescentou os módulos sintéticos
  `dominial/tests/test_issue_265_documentos.py`,
  `dominial/tests/test_issue_265_fluxos.py` e
  `ia_ocr/tests/test_issue_265_smoke.py`. Eles cobrem os cinco fluxos da
  [#265](https://github.com/transistir/CadeiaDominial/issues/265) e o percurso
  upload → OCR com stub → confirmação → extração com stub → revisão →
  importação → organograma. O PR registra `Ran 19, OK` para os novos testes
  junto ao teste do pool e `Ran 1267, OK (skipped=4)` para
  `python3 manage.py test ia_ocr.tests`.
- **Deploy:** `.github/workflows/deploy-develop.yml` implanta pushes de
  `develop` com build sem cache, healthcheck e `collectstatic`. Esse workflow
  não executa a suíte Django. O commit `39bc6b79` foi implantado com sucesso
  em 18/12/2026 pela execução
  [50324360696](https://github.com/transistir/CadeiaDominial/actions/runs/50324360696).

## IDs dos documentos usados pelo cliente

Checagem somente leitura no banco de teste em 18/12/2026 confirmou que os
seguintes documentos foram usados pelo cliente na **homologação**:

- `1086`
- `1637`
- `4435`

Somente os IDs são registrados. Os documentos `4443` e `4444` são artefatos
descartáveis de medição e **não** são documentos do cliente.

## Ajustes pós-entrega (feedback dos analistas, 18/12)

Três ajustes de app saíram do retorno dos analistas após a homologação com os
documentos acima; entrada pela issue [#441](https://github.com/transistir/CadeiaDominial/issues/441)
é apenas o item pos-contrato:

1. **Aviso ao cancelar a revisão** — confirmar "os atos não confirmados serão
   perdidos" antes de sair do formulário com revisão ativa.
2. **Avisos indevidos** — campo que não se aplica ao tipo do ato (ex.: forma no
   início de matrícula) não gera pendência; observação é opcional e nunca gera
   pendência.
3. **Descartar ato ("não lançar")** — ato marcado como não lançável deixa de
   contar como pendente e não é importado (atende à "seleção do que importar"
   do contrato).

O item de fração de herdeiro/nº de inventário nas observações ficou **pos-contrato**
([#441](https://github.com/transistir/CadeiaDominial/issues/441)).
