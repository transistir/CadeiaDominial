# Especificação — documentos grandes na extração assistida

Status: v2 (07/12/2026) — perguntas da §6 respondidas; decisões na §7.
Substitui a v1. O que mudou: §4 reescrita para a revisão ato por ato; §7 nova.
Vale para os dois perfis: ocr-service (dono da API) e Umbelino (consumidor).
Cada perfil copia este arquivo para o próprio repositório e responde às
perguntas da §6 sobre a sua parte. Ninguém implementa antes de §6 respondida.

Respostas do perfil **Umbelino**: §8 (U1–U5, 07/12/2026). O perfil ocr-service
responde O1–O7 no repositório dele.

## 1. Princípio único

**Nenhum ato pode sumir em silêncio.** Todo ato que existe no documento chega
à tela do analista de uma de duas formas:
- extraído (com os flags de revisão por campo), ou
- marcado como NÃO EXTRAÍDO, com o motivo, e o documento avisa quais atos
  ficaram de fora (ex.: "atos 21–46 não extraídos: prazo do job").

Isso vale para qualquer causa: limite, prazo, erro do provedor, restart.
O texto do aviso NUNCA vai para `observacoes` (campo de análise do analista).

## 2. O que conta como "documento grande"

Grande não é só "muitos atos". São quatro casos diferentes e todos precisam
estar cobertos:

| Caso | Exemplo | Risco |
|---|---|---|
| G1. Muitos atos | matrícula com 46 atos | tempo, custo, tela com muitos lançamentos |
| G2. Muitas páginas | transcrição longa digitalizada | tamanho do corpo do POST, tempo de OCR |
| G3. Um ato gigante | segmentação sem marcadores vira 1 ato só (fallback) | passa do contexto do modelo ou do max_tokens; extrai metade sem avisar |
| G4. Atos falsos demais | segmentador corta em marcadores errados e gera 200 "atos" | custo descontrolado, tela inutilizável |

## 3. Regras (comportamento esperado)

R1. Ordem: os atos saem na ordem em que aparecem no documento, sempre.

R2. Falha parcial: erro do provedor num ato marca SÓ aquele ato como não
    extraído (motivo `erro_provedor`); o job continua e termina `succeeded`.
    `failed` só quando nada pôde ser extraído (ex.: entrada inválida).

R3. Prazo do job: ato não processado até o prazo sai como não extraído
    (motivo `prazo_do_job`); o job termina `succeeded` com o que conseguiu.

R4. Teto de segurança contra G4: existe um limite alto de atos por documento
    (valor a definir pelos dados da §6), acima do qual o serviço NÃO extrai
    nada além do teto e marca o restante com motivo `limite_de_seguranca`.
    É proteção contra segmentação errada, não limite de operação normal.

R5. Ato gigante (G3): se o texto de um ato passa do que cabe no modelo, ou a
    resposta é cortada por max_tokens, o ato sai com requer_revisao e motivo
    `ato_truncado` — nunca como extração completa.

R6. Justiça: um documento grande não pode ocupar todas as vagas de chamada.
    Há teto por job abaixo do global; um documento pequeno de outro analista
    começa em segundos mesmo com um grande em andamento.

R7. Reextração durante job ativo: o pedido novo substitui o antigo; o
    resultado atrasado do antigo é descartado (guard de reserva). Nunca
    sobrescreve a versão mais nova.

R8. Restarts: reiniciar o worker do Umbelino retoma o acompanhamento;
    reiniciar o ocr-service (estado em memória) leva a "refazer extração"
    com botão, sem erro genérico e sem duplicar lançamentos.

R9. Custo visível: o resultado traz número de chamadas e atos processados,
    para a régua calcular custo por documento.

R10. PII: logs só com ids, contagens, tempos e motivos.

## 4. Tela (Umbelino) — revisão ato por ato (fluxo vigente em develop)

- Durante o job: "extraindo… 12 de 46 atos", tempo decorrido, botão de
  extração desabilitado, sem disparo automático repetido (#314).
- No fim: aviso no topo da revisão listando os atos não extraídos e o motivo
  (vem de `motivos` do documento; é informação de tela, não vai para o banco).
- Dentro do formulário de cada ato: destacar os CAMPOS com requer_revisao.
  O flag do ato (97% marcados) não serve de sinal.
- Na barra lateral (uma aba por ato): mostrar quantos campos a revisar
  ("3 a revisar") e a etiqueta "não extraído" quando for o caso, em vez de
  um alerta genérico por ato.
- Nada de campo novo no banco para isso: tudo sai do payload da extração que
  já é guardado.

## 5. Testes de aceite (no servidor de testes, documentos do conjunto dev)

Nenhum documento dos conjuntos de teste é usado aqui.

| # | Cenário | Esperado |
|---|---|---|
| A1 | doc com mais atos do dev (≥40) | todos extraídos na ordem, tempo e custo registrados |
| A2 | transcrição sem marcadores (fallback de 1 ato) | sai extraída ou `ato_truncado`; nunca completa falsa |
| A3 | doc com mais páginas do dev | POST aceito, sem erro de tamanho |
| A4 | A1 em andamento + doc de 5 atos de outro usuário | o pequeno começa em segundos (R6) |
| A5 | recarregar a página no meio de A1 | retoma o progresso |
| A6 | reiniciar o worker no meio de A1 | retoma e termina |
| A7 | reiniciar o ocr-service no meio de A1 | "refazer extração", sem lançamento duplicado |
| A8 | reextrair com texto editado durante A1 | só o resultado novo fica |
| A9 | provedor falhando num ato (simulado) | só aquele ato marcado; job `succeeded` |
| A10 | doc acima do teto de segurança (sintético) | extrai até o teto, resto marcado |

Cada cenário produz: atos no documento × extraídos × marcados (com motivo),
tempo total, chamadas, e confirmação de que nenhum ato sumiu.

## 6. Perguntas a responder antes de implementar (com dados, não suposição)

Umbelino (produção, SOMENTE pelo usuário inventario_ro):
- U1. Distribuição de lançamentos por documento: p50, p90, p99, máximo,
  separado por matrícula e transcrição. Só contagens, sem PII.
- U2. Distribuição de páginas por documento digital (mesmas estatísticas).
- U3. Como a tela de revisão se comporta com 40+ atos pré-preenchidos?
  (Mostra todos de uma vez? Salva todos juntos? Há paginação?) Responder
  pelo código.
- U4. Para onde vai `observacoes` vinda da extração hoje (código).
- U5. Há limite de tamanho de corpo no caminho Umbelino → ocr-service
  (nginx/proxy)? Qual?

ocr-service (corpus dev, só contagens):
- O1. Distribuição de atos segmentados por documento e do tamanho do maior
  ato (em tokens). Quantos caem no fallback de 1 ato?
- O2. O que acontece hoje quando um ato passa do contexto ou a resposta é
  cortada por max_tokens? Sai marcado ou sai como completo?
- O3. Limite de corpo no /v1/extract (app e proxy/Cloudflare).
- O4. Tempo e chamadas estimados para o maior documento de U1 com o teto
  por job proposto; o prazo de 900 s é suficiente?
- O5. Valor proposto para o teto de segurança (R4) a partir de U1/O1.

## 7. Decisões fechadas (07/12, com os dados da §6)

Dados de referência: produção (U1) matrícula p99 27 / máx 91 lançamentos,
transcrição p99 10 / máx 43; 11 docs com 40+ (0,24%). Dev (O1) máx 45 atos
segmentados; maior ato 61k chars. Páginas (U2) p99 16, máx 102.
Obs.: lançamentos registrados subestimam atos (pares que se anulam não são
lançados), por isso o teto tem folga.

D1. Teto de segurança (R4): 150 atos por documento. Acima disso, extrai até
    150 e marca o resto com `limite_de_seguranca`. O LIMITE_ATOS=300 do
    Umbelino fica como sanidade (rejeição de payload absurdo).
D2. Teto por job (R6): 6 chamadas simultâneas por job, global 8. Um doc
    pequeno sempre tem vaga.
D3. Prazo do job: 900 s. O ocr-service confirma por cálculo que 150 atos com
    teto 6 cabem; se não couber, avisa antes de implementar.
D4. Corpo: o cliente Umbelino mantém 2 MiB (texto de 102 páginas fica muito
    abaixo disso). O /v1/extract ganha teto próprio de 5 MiB com 413
    `ENTRADA_GRANDE_DEMAIS`. Erro de tamanho aparece na tela com mensagem
    clara. Não é preciso mexer no Cloudflare.
D5. Falha parcial (R2): erro do provedor num ato marca só esse ato
    (`erro_provedor`); job `succeeded`. `failed` só quando nada foi extraído
    ou a entrada é inválida.
D6. Ato vazio/truncado (R5): resposta cortada por max_tokens → `ato_truncado`;
    ato sem nenhum campo preenchido → sempre requer_revisao com `ato_vazio`.
    Nenhum ato sai vazio sem marca.
D7. Restart do ocr-service (R8): o worker do Umbelino, ao receber 404, reenvia
    sozinho UMA vez (tentativa nova); se falhar de novo, mostra
    "refazer extração".
D8. Custo (R9): o resultado traz `meta.chamadas` e `meta.atos_processados`.
D9. observacoes: o ocr-service não envia; o Umbelino deixa de mapear
    /acts/*/observacoes da extração para Lancamento.observacoes (defesa em
    profundidade; o campo é do analista).
D10. Segmentação que falhou (G3): documento com 1 ato só e texto grande não
    vai direto para o modelo. A tela avisa o analista: "não identificamos a
    separação dos atos; marque os atos no texto antes de extrair". O limiar
    sai dos dados do dev (ver pergunta O6). R5 continua valendo se passar.

Perguntas abertas:
- O6. Nos 156 docs do dev, compare atos segmentados × lançamentos rotulados
  por documento. Quantas matrículas com 1 ato segmentado têm 2+ lançamentos
  rotulados (falha de segmentação)? Que marcadores o segmentador perdeu
  (só o padrão, sem conteúdo)? Que limiar (chars ou páginas) separa ato único
  legítimo de falha?
- O7. Dos 349 atos sem nenhum campo preenchido (16% de 2.187): quantos são
  falha de parse, quantos atos sem conteúdo extraível, quantos outra causa?

## 8. Respostas do Umbelino (U1–U5, 07/12/2026)

Método: U1 e U2 em **produção**, conexão como `inventario_ro` (role sem
superusuário), somente `SELECT`/contagem e leitura dos PDFs do volume; nenhuma
escrita. U3–U5 por leitura do código em `origin/develop` (`42187792`).

### U1 — lançamentos por documento (produção)

Base: `dominial_documento` × `dominial_lancamento`; um documento por imóvel.
Contagens apenas, sem id, número, parte ou qualquer campo de conteúdo.

| Tipo | Docs | Docs com atos | p50 | p90 | p99 | Máx | ≥20 atos | ≥40 atos |
|---|---|---|---|---|---|---|---|---|
| Matrícula | 2.376 | 2.191 | 4 | 8 | 27 | **91** | 33 | **10** |
| Transcrição | 2.418 | 2.130 | 2 | 4 | 10 | **43** | 4 | 1 |

- 473 documentos sem nenhum lançamento (185 matrícula + 288 transcrição):
  cadastro incompleto ou documento ainda não digitado. Ficam fora dos
  percentis "com atos" acima.
- Cauda: 11 documentos com 40+ atos = **0,24%** do acervo. É o universo real
  de G1; A1/A10 precisam de um desses (ou sintético).

### U2 — páginas por documento digital (produção)

Base: os 1.330 PDFs de `media/documentos_digitais` (1.316 linhas em
`dominial_documentodigital`; 14 arquivos órfãos). Contagem de páginas lida do
próprio PDF, não estimada.

| p50 | p90 | p95 | p99 | Máx |
|---|---|---|---|---|
| 2 | 5 | 7 | 16 | **102** |

Faixas: 1 pág = 146; 2–5 = 1.090; 6–10 = 67; 11–20 = 18; 21–40 = 6;
41+ = 3. Tamanho de arquivo: média 1,2 MB, máximo 17,9 MB (PDF, não é o
corpo do POST).

Observação de método: 302 PDFs (23%) usam criptografia **AES** e o `pypdf`
não abre sem a lib `cryptography` (mensagem literal:
`cryptography>=3.1 is required for AES algorithm`); nesses a contagem veio do
fallback por `/Type /Page` no arquivo. Todos os 1.330 foram contados.

### U3 — tela de revisão com 40+ atos (código)

Fluxo vigente em `develop` (pós-#422/#423), **não** é mais a tela única de
campos:

- `revisar_job_ocr` redireciona para o **primeiro ato pendente**; cada ato é
  uma página própria (`revisar_ato_ocr`) que renderiza o **formulário de
  lançamento pré-preenchido** (`templates/dominial/lancamento_form.html`).
- **Salva um ato por POST** (`_salvar_ato` → `LancamentoService` do formulário
  manual), com rascunho na sessão ao navegar (`_navegar_entre_atos`).
- **Sem paginação**: a sidebar (`templates/ia_ocr/_revisao_sidebar.html`)
  renderiza **uma aba por ato**, com estado "pendente"/"✔ salvo" e
  "em edição". 46 atos = 46 abas numa lista rolável.
- Ordem: `revisao_ato.atos_da_revisao` percorre `dados.atos` (ordem do A3) e
  usa `posicao`; a **exibição** da sidebar é decrescente com "Abertura" por
  último (regra do dono, #370). Salvar e navegar seguem a ordem natural.
- Não existe "salvar todos juntos": a conclusão é ato a ato; ato já salvo
  leva à edição do lançamento.

Consequência para a especificação: "destacar campo" é dentro do formulário do
ato; "N a revisar" e "não extraído" são rótulos da aba. Nenhum campo novo no
banco — sai do payload guardado.

### U4 — para onde vai `observacoes` da extração (código)

- `ia_ocr/destinos.py` mapeia `/acts/*/observacoes` →
  `dominial.Lancamento.observacoes`.
- `ia_ocr/formulario/prefill.py` leva o valor ao campo `observacoes` do
  formulário do ato; `ia_ocr/importacao` grava em `Lancamento.observacoes`.
- Desde #400 o campo guarda dois conteúdos: **documental** (literal, sem
  prefixo) e **analítico** (`[ANÁLISE — autor — data] … [/ANÁLISE]`,
  servidor-only, em `dominial/services/observacoes_analise.py`), e alimenta
  PDF, Excel e badge de palavra-chave.

Portanto o aviso de "ato não extraído" **não pode** ir para esse campo: viraria
texto documental. D9 remove o mapeamento (defesa em profundidade) e fica
rastreado em issue própria.

### U5 — limite de corpo no caminho Umbelino → ocr-service

- **Cliente (Umbelino):** `EXTRACAO_MAX_BYTES_REQUISICAO` = 2 MiB, conferido
  antes do envio em `ia_ocr/extracao_client.py`; no ambiente de teste está em
  `2097152`. Estouro → `ENTRADA_GRANDE_DEMAIS` sem sair da máquina.
- **Corpo enviado:** um POST por job com o texto de todas as páginas
  (`services/extracao.py`). Densidade medida no corpus dev: ~2,5 KB/página;
  102 páginas ≈ 250 KB — **~8× de folga** para os 2 MiB.
- **Resposta:** `EXTRACAO_MAX_BYTES_RESPOSTA` = 5 MiB. Payload medido:
  ~7,5 KB/ato (+ ~5 KB fixos); 150 atos ≈ 1,1 MB — folga confortável.
- **nginx do Umbelino:** `client_max_body_size 25M` (https) / `10M`, mas é
  limite de **entrada** no Umbelino; não incide no POST de saída.
- **ocr-service:** `/v1/extract` lê o JSON sem teto próprio hoje; o
  `MAX_INPUT_BYTES` (50 MB) vale para upload de PDF. Daí o teto de 5 MiB da D4.
- **Cloudflare** (na frente do `ocr-teste`): o corte observado é de **100 s de
  leitura**, não de corpo — motivo do modo job; corpo não precisa mudar.

### Cobertura do desenho atual (antes da implementação do assíncrono)

| Regra | Hoje | Lacuna |
|---|---|---|
| R1 | coberta | ordem do A3 preservada; sidebar tem exceção de exibição (#370) |
| R2 | não | erro do provedor derruba o job inteiro |
| R3 | não | não há prazo por ato |
| R4 | não | `LIMITE_ATOS=300` rejeita o payload todo, não marca o excedente |
| R5 | parcial | sem detecção de `max_tokens`/`ato_truncado` |
| R6 | não | semáforo é global, sem teto por job |
| R7 | coberta | reserva + guard de versão (`services/extracao.py`) |
| R8 | não | progresso não persiste; restart perde o job |
| R9 | não | sem `meta.chamadas`/`meta.atos_processados` |
| R10 | parcial | logs por id; falta varredura dos novos caminhos |

Testes A1–A10: nenhum existe hoje; A9 e A10 dependem de R2/R4.
