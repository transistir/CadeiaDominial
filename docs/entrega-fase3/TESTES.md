# Testes da entrega

Execute os comandos a partir da raiz do repositório, com as dependências de
`requirements.txt` instaladas. O runtime do projeto é Python 3.11.

## Suíte focada da Fase 3, sem GPU

```bash
python3 manage.py test \
  dominial.tests.test_documento_digital \
  dominial.tests.test_issue_265_documentos \
  dominial.tests.test_issue_265_fluxos \
  ia_ocr.tests.test_ocr_smoke \
  ia_ocr.tests.test_issue_265_smoke \
  ia_ocr.tests.test_extracao_schema \
  ia_ocr.tests.test_texto_views \
  ia_ocr.tests.test_revisao_formulario_aceite \
  ia_ocr.tests.test_revisao_formulario_reextracao_p7 \
  ia_ocr.tests.test_427_observacoes_analista \
  dominial.tests.test_lancamento_detail_auditoria_ia
```

- Os testes de smoke iniciam um serviço HTTP stub em loopback.
- Os clientes e backends são exercitados com stubs, mocks e PDFs sintéticos.
- Nenhum comando acima exige GPU, serviço OCR externo ou documento real.
- Os testes não devem receber credenciais nem conteúdo de documentos do
  cliente.

## Suítes mais amplas

```bash
python3 manage.py test ia_ocr.tests
python3 manage.py test dominial.tests
python3 manage.py test
```

### Cliente HTTP do OCR e suíte `ia_ocr`

O PR [#439](https://github.com/transistir/CadeiaDominial/pull/439), commit
`8b28ea33`, corrigiu o teste do pool rastreado em
[#424](https://github.com/transistir/CadeiaDominial/issues/424). Para executar o
cliente HTTP isoladamente e a suíte que confirmou a correção:

```bash
python3 manage.py test ia_ocr.tests.test_ocr_client
python3 manage.py test ia_ocr.tests
```

A validação registrada no PR para `ia_ocr.tests` executou 1267 testes com
resultado `OK (skipped=4)`.

Limites conhecidos:

- Os testes de concorrência PostgreSQL são pulados quando o banco de teste é
  SQLite; ver #289. Para cobri-los, configure um banco de teste PostgreSQL e
  rode os módulos `ia_ocr.tests.test_concorrencia_pg` e
  `ia_ocr.tests.test_texto_concorrencia_pg`.
- A execução completa tem débitos legados rastreados em #292 e #293. Registre
  separadamente falhas da entrega e falhas já presentes na baseline.

## Verificador de tamanho

O limite de 400 linhas vale para arquivos de código, JavaScript, HTML e CSS.
Execute:

```bash
python3 scripts/check_file_size.py --base-ref origin/develop
python3 -m unittest discover -s scripts/tests -v
```

## O que o CI cobre

### Pull requests

`.github/workflows/file-size.yml` executa:

- `python scripts/check_file_size.py --base-ref origin/<base>`;
- `python -m unittest discover -s scripts/tests -v`.

O workflow não executa `python3 manage.py test`.

### Push em `develop`

`.github/workflows/deploy-develop.yml`:

- atualiza `develop` no servidor de testes;
- faz `docker-compose build --no-cache web`;
- sobe os containers;
- aguarda o healthcheck do serviço web;
- executa `collectstatic`.

Esse workflow faz build e deploy em homologação, mas **não executa a suíte
Django**. Um deploy verde não substitui a execução local dos testes acima.
