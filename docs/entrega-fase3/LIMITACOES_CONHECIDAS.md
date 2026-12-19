# Limitações conhecidas

Estado conferido no GitHub em **18/12/2026**. Esta lista reúne pendências que
afetam o uso ou a comprovação da Fase 3; o backlog geral do app é maior.

## Documentos e OCR

- **Documentos grandes:** o fluxo atual processa o PDF como um único job. O
  trabalho por partes, preservando a ordem e a revisão entre partes, está apenas
  especificado no [PR #428](https://github.com/transistir/CadeiaDominial/pull/428),
  aberto e marcado `pos-contrato`. A configuração padrão aceita até 25 páginas;
  o upload da tela aceita até 20 MB.
- **Retomada e descoberta do processo:** o estado fica concentrado na tela de
  upload. A retomada a partir de outras telas e a revisão posterior do texto
  continuam no backlog [#283](https://github.com/transistir/CadeiaDominial/issues/283)
  e [#421](https://github.com/transistir/CadeiaDominial/issues/421).
- **Textos muito grandes:** o diff por palavras ainda pode ter custo alto em
  entradas repetitivas; ver [#294](https://github.com/transistir/CadeiaDominial/issues/294).
- **Área e data sem informação (#445):** a área sem informação já pode ser
  registrada e é exibida como **S/I** na tela, na tabela da cadeia e nas exportações.
  **0,0000** aparece somente quando o documento informa área zero. A data do
  lançamento continua obrigatória. Torná-la opcional (nullable, com ajustes
  de exibição e revisão) fica pós-contrato, pois `Lancamento.data` é `NOT
  NULL` e há usos de `strftime` sem guarda em exibição e exportação.
- **Reprocessar OCR:** o botão da tela de confirmação de texto só funciona
  para job concluído e ainda não confirmado. Documento já confirmado/importado
  exige novo upload do PDF para obter nova leitura.
- **Aceite manual:** o aceite do bloco no documento de referência segue em [#325](https://github.com/transistir/CadeiaDominial/issues/325).

## Persistência e identidade

- **Zero à esquerda:** a identidade registral ainda pode distinguir números que
  deveriam ser equivalentes; ver
  [#329](https://github.com/transistir/CadeiaDominial/issues/329), aberta e
  `pos-contrato`.
- **Edição administrativa:** o admin ainda permite alterar campos da identidade
  de `Documento`; ver
  [#248](https://github.com/transistir/CadeiaDominial/issues/248), aberta e
  `pos-contrato`.
- **Cadeias compartilhadas e rollback:** o bloqueio do cartório de origem não
  cadastrado já foi entregue. Ainda falta a matriz de testes que prove rollback
  integral e convivência com cadeias compartilhadas; ver
  [#393](https://github.com/transistir/CadeiaDominial/issues/393), aberta e
  `pos-contrato`.
- **Item de Kanban:** `t_406a85b8` está identificado como corte pós-contrato no
  acompanhamento da entrega. O título e o conteúdo do card não estão
  disponíveis no repositório nem nas referências públicas consultadas; por isso
  somente o ID é registrado aqui.

## Testes e CI

- **Concorrência:** quatro testes dependem de PostgreSQL e são pulados em SQLite;
  ver [#289](https://github.com/transistir/CadeiaDominial/issues/289).
- **Runner e suíte legada:** há débitos abertos para execução sem label no
  Python 3.13 e para falhas do legado; ver
  [#292](https://github.com/transistir/CadeiaDominial/issues/292) e
  [#293](https://github.com/transistir/CadeiaDominial/issues/293).
- **Cobertura automática do repositório:** o workflow de PR executa apenas o
  verificador de 400 linhas e seus testes. O deploy de `develop` faz build,
  sobe os containers, aguarda o healthcheck e executa `collectstatic`, mas não
  roda a suíte Django. Os testes funcionais precisam ser executados localmente.

## Itens abertos que não são limitações funcionais desta entrega

As issues abaixo ainda aparecem abertas, mas o comportamento central já está no
código. Elas não foram contadas como limitação atual:

- [#320](https://github.com/transistir/CadeiaDominial/issues/320): recusa,
  correção e reenvio foram cobertos pelo commit `06a40710` / PR #412.
- [#388](https://github.com/transistir/CadeiaDominial/issues/388): o bloqueio de
  cartório de origem fantasma foi entregue no commit `3f70c8e1` / PR #394; o
  débito restante é a prova ampliada da #393.
