# Especificação — documentos grandes (v3, trabalho por partes)

Status: v3 (08/12/2026), definida com o RT a partir da jornada do analista.
**Substitui a v2.** A extração assíncrona do documento inteiro (proposta de
06/12, ExtracaoJob + worker) fica SUSPENSA: ver §7.
Vale para os dois perfis: ocr-service (dono da API) e Umbelino (consumidor).
Nada é implementado antes das verificações da §8.

## 1. Princípios

1. **Perto do fluxo atual.** Documento pequeno continua exatamente como hoje.
   Documento grande é tratado como uma sequência de "pequenos documentos",
   reaproveitando as telas e o código existentes.
2. **Nenhum ato some em silêncio.** Todo ato chega à tela extraído ou marcado
   como não extraído, com motivo.
3. **O analista comanda o ritmo.** Nada é extraído sem ele pedir; isso poupa a
   API para os outros usuários.
4. **Nenhum campo novo no banco para respostas de IA.** Se o controle das
   partes exigir armazenamento novo, isso é levantado e aprovado antes (§8).
5. **A interação central é texto do OCR ↔ formulário.**

## 2. Quando o documento é dividido

- Até 5 páginas (≈90% dos documentos): **uma parte só = fluxo atual**.
- Mais de 5 páginas: dividido em partes de ~5 páginas. O tamanho (5) é
  configurável. As partes não precisam ter o mesmo tamanho (§4, P4).

## 3. Jornada do analista

1. O analista abre um documento com mais de 5 páginas. Uma janela avisa:
   - "Este documento será trabalhado em X partes, do fim para o começo."
   - "O sistema considera que as páginas do PDF estão na ordem correta.
     Se não estiverem, corrija o PDF antes de continuar."
2. A **parte 1 é a do fim do documento** (onde estão os atos de maior
   número). O sistema faz o OCR dessa parte.
3. O analista revisa o texto da parte e pede a extração.
4. Os atos extraídos aparecem na barra lateral, na ordem de hoje (maior
   número em cima). Ele revisa cada ato no formulário e salva.
5. Antes de salvar, se algo estiver errado, ele volta ao texto da parte,
   corrige e pede a reextração (só dos atos não salvos).
6. Depois de salvar um ato, voltar atrás exige apagar o lançamento; o
   sistema avisa isso.
7. Quando quiser, ele pede a próxima parte (a anterior no documento).
8. A última parte é a do começo do documento, com a abertura (que fica no
   fim da barra lateral, como hoje).
9. Ele pode parar e voltar outro dia; o sistema mostra em que parte parou.

## 4. Regras das partes

P1. **Ordem:** partes do fim para o começo do documento.

P2. **OCR por parte:** cada parte tem o OCR do seu intervalo de páginas.
    Adiantar o OCR da próxima parte enquanto o analista revisa é opcional:
    fazer o que for mais simples de implementar.

P3. **Extração sob pedido:** a extração de uma parte só começa quando o
    analista pede.

P4. **Ato na fronteira:** indo do fim para o começo, o texto do topo da
    parte (antes do primeiro marcador de ato) normalmente é o final de um ato
    que começou na página anterior. Esse trecho **não é extraído** na parte
    atual: fica guardado e é extraído junto com a parte seguinte, quando o
    início do ato aparecer. Regra geral: um ato só é extraído quando o seu
    início e o seu fim estão em texto já revisado. A parte **não é estendida
    para trás** (decisão de 08/12): o serviço devolve o prefixo sem marcador e
    o Umbelino o reenvia com a parte seguinte, como **continuação** — o
    prefixo é o texto que vem **depois** do fim da parte. O prefixo vai no
    envelope do /v1/extract, **fora do A3** (A3 não muda), e no pedido da
    parte seguinte vai em campo próprio `prefixo`, não dentro de `paginas`
    (§10.2). `modo="parte"` em todas as partes, exceto a que contém a página 1
    (essa extrai normalmente, inclusive a abertura, e não devolve prefixo).
    A próxima parte só é liberada quando a anterior foi **extraída** (não
    precisa estar revisada nem salva).
    A tela explica: "o ato que começa antes da página N aparecerá na próxima
    parte".

P5. **Parte sem nenhum marcador de ato:** não vai direto para o modelo. A
    tela avisa: "não identificamos a separação dos atos nestas páginas;
    coloque cada marcador no início de uma linha e tente de novo" (antigo
    D10). É só o aviso: não há ferramenta de marcação de atos no texto
    (decisão de 08/12).

P6. **Barra lateral:** a ordem continua a de hoje (maior número em cima, a
    abertura por último). Os atos de cada parte nova entram abaixo dos que já
    estão lá.

P7. **Reextração de uma parte:** refaz só os atos NÃO salvos daquela parte e
    descarta a extração anterior desses atos. Atos salvos não são tocados.
    O casamento do ato entre extrações usa tipo + número e, quando o ato não
    tem número (averbação de transcrição), tipo + posição — nunca só o
    índice (§10).

P8. **Ato salvo:** para refazer, o sistema avisa "este ato já foi salvo;
    apague o lançamento para refazer". Para isso, o sistema precisa saber que
    ato extraído virou qual lançamento (ver V3 na §8).

P9. **Evidência no formulário:** ao passar o mouse sobre o marcador de
    página que já aparece embaixo do campo ("p.2"), aparece o trecho do texto
    que originou o preenchimento (campo `evidencia` do contrato A3),
    mascarado como hoje. Sem evidência, mostra só a página. Não há tela lado
    a lado.

P10. **Retomar:** ao voltar ao documento, o analista vê quais partes já têm
     OCR, quais foram extraídas e quais atos foram salvos. O ideal é tirar
     isso dos dados que já existem (ver V2).

P11. **Prefixo alterado:** se a reextração de uma parte mudar o prefixo, o
     último ato da parte vizinha que usou o prefixo antigo (aquele que
     continua nas páginas desta parte) é marcado para revisão, com aviso. Se
     ele já virou lançamento, o aviso fica no lançamento. Não bloqueia a
     finalização; é aviso, não pendência.

## 5. Atos não extraídos

Continua da v2: ato que não pôde ser extraído (erro do provedor, resposta
cortada, ato vazio) sai marcado, com motivo, e a tela mostra o aviso. O texto
do aviso nunca vai para `observacoes`.
- `erro_provedor`: falha só daquele ato; a parte segue.
- `ato_truncado`: resposta cortada por max_tokens.
- `ato_vazio`: nenhum campo preenchido → sempre requer revisão.
- `limite_de_seguranca`: mais de 150 atos numa parte (proteção contra
  segmentação errada; não deve acontecer em operação normal).

## 6. O que continua valendo da v2

- Teto de corpo: cliente Umbelino 2 MiB; /v1/extract com teto próprio de
  5 MiB e 413 `ENTRADA_GRANDE_DEMAIS` com mensagem clara na tela.
- Justiça entre usuários: teto de chamadas por pedido abaixo do global
  (6 de 8).
- Custo visível no resultado: `meta.chamadas`, `meta.atos_processados`.
- `observacoes` da extração não é mapeada para Lancamento.observacoes (D9).
- Destaque por CAMPO dentro do formulário de cada ato; na aba, "N a
  revisar".
- Logs só com ids, contagens, tempos e motivos.

## 7. Suspenso

A extração assíncrona do documento inteiro (POST 202 + job_id, fila
ExtracaoJob e worker no Umbelino, prazo de 900 s). Com partes de ~5 páginas
(~8 atos), a extração de uma parte tende a caber numa chamada normal, abaixo
do corte de 100 s do Cloudflare. Ela só volta se a medição V5 mostrar que uma
parte típica não cabe.

## 8. Verificações técnicas antes de implementar (pelos agentes)

ocr-service:
- V1. O Datalab aceita processar um intervalo de páginas do PDF? Quanto tempo
  leva para ~5 páginas (p50/p95)? Se não aceitar, qual a alternativa mais
  simples (ex.: o Umbelino recortar o PDF)?
- V4. Com que frequência o campo `evidencia` vem preenchido e corresponde ao
  texto, por campo, nos dados da validação do #120?
- V5. Com os dados do 3×156, tempo da extração para ~8 atos (p50/p95/máx).
  Cabe em 100 s?
- V6. O segmentador consegue trabalhar sobre o texto de uma parte e devolver
  separadamente o trecho inicial sem marcador (P4)?

Umbelino:
- V2. Como o OCR é guardado hoje por documento (modelo, páginas, estados)?
  Dá para ter OCR por intervalo de páginas usando o que existe? Se exigir
  campo ou tabela nova, descreva e aguarde aprovação.
- V3. Existe hoje ligação entre o ato extraído e o lançamento salvo a partir
  dele? Se não, o que seria preciso (sem campo novo para resposta de IA)?
- V7. O que o marcador "p.N" embaixo do campo faz hoje, e de onde vem?
- V8. A revisão de texto atual funciona por página? Dá para restringi-la às
  páginas de uma parte?
- V9. Quanto do fluxo atual (texto → extrair → revisar ato a ato → salvar)
  serve sem mudança para uma parte? Liste só o que muda.

Cada perfil responde a sua parte, sem implementar, e estima o esforço.

## 9. Respostas do Umbelino (V2, V3, V7, V8, V9 — 08/12/2026)

Método: leitura do código em `origin/develop` (`42187792`). Nenhuma
implementação. Esforço em dias de dev, 1 dev familiarizado, com testes; é
ordem de grandeza, não compromisso de prazo.

### V2 — OCR por documento hoje; intervalo de páginas

**Por documento.** Cada pedido de OCR é um `OcrJob` ligado a
`DocumentoDigital` (`ia_ocr/models/job.py:32-83`): `status` de 8 valores
(`ia_ocr/estados.py:15-33`), `page_count`, `origem`, `dpi`, `sha256_pdf`,
`timings_ms`. Não existe "o job do documento": vários jobs por documento são
válidos — o próprio código registra "vários pendentes legítimos para o mesmo
documento" (`ia_ocr/services/jobs.py:57-59`). A única trava é um job **ativo**
(pendente/em execução) por arquivo (`ia_ocr/services/jobs.py:72-81`,
`dominial/views/documento_digital_views.py:477-490`).

**Por página.** `PaginaOcr` (`ia_ocr/models/job.py:255-285`): `numero_pagina`
inteiro, `unique_together (ocr_job, numero_pagina)`, `texto_ocr`,
`texto_corrigido`, `texto_confirmado`, `confirmado_em/por`, `versao`,
`blocos`. O estado da página é **derivado**, não é coluna: não confirmada /
confirmada / editada (`job.py:291-309`). A numeração é a `pages[].page`
devolvida pelo serviço (`ia_ocr/backends.py:339-351`) e a finalização exige
exatamente 1..`page_count` (`ia_ocr/services/conclusao.py:42-57`).

**Dá para ter OCR por intervalo com o que existe? Guardar sim; pedir não.**

- Guardar: sim. Um job "de parte" com `PaginaOcr` só das páginas N..M é válido
  nas tabelas atuais e a parte sai das próprias páginas (mín/máx) — P10 não
  precisa de tabela.
- Pedir: não. `OcrJob` não tem campo de intervalo (`job.py:32-83`) e a
  requisição ao ocr-service só leva `job_id`, `dpi`, `timeout_seconds`,
  `max_pages` (`ia_ocr/ocr_client/cliente.py:95-105`; `backends.py:201-210`
  e `:280-287`). `max_pages` é teto, não intervalo.
- Numeração: se o Umbelino recortar o PDF (`pypdf` já é dependência,
  `requirements.txt:14`), as páginas voltam como 1..5 e precisam ser
  remapeadas para 16..20; sem isso o selo "p.N"
  (`ia_ocr/formulario/texto.py:72-77`) e o link `#page=N`
  (`ia_ocr/views/jobs.py:149`) apontam para a página errada.

**Conclusão: exige campo novo — aprovado em 08/12/2026 (§10).** Duas colunas
anuláveis em `OcrJob`: `pagina_inicial`, `pagina_final` (NULL = documento
inteiro). Nenhuma tabela nova, nada além disso no schema.

- V1 decidido no serviço: o intervalo é processado pelo ocr-service, que
  devolve número de página **absoluto**. Sem recorte e sem remapeamento no
  Umbelino.
- Descartado no Umbelino: recortar o PDF com pypdf (302 de 1.330 PDFs de
  produção falham no pypdf) e criar um `DocumentoDigital` recortado por parte
  (duplica o documento na hierarquia, quebra o link do PDF e a numeração).

**Esforço reestimado (após as decisões):** 3–4 dias — ver a composição na
§10.4.

### V3 — ligação entre ato extraído e lançamento

**Existe.** `ImportacaoIA` (`ia_ocr/models/registro.py:29-79`): `campo` →
`CampoSugerido`, `lancamento` → `Lancamento` (SET_NULL), `modelo='Lancamento'`,
`objeto_id`, `pagina`, `ocr_job`; um vínculo por objeto criado
(`unique_together (modelo, objeto_id)`, `:79`).

- Gravada ao salvar o ato: `ia_ocr/revisao_ato/salvar.py:113-116` via
  `_registros_do_ato` (`:152-189`), que registra `('Lancamento', pk, chave)`
  na linha do ato — `chave = f'/acts/{indice}'` (`:53`).
- Lida pela revisão: `ia_ocr/revisao_ato/consulta.py:64-69` monta
  `{chave do ato: lancamento_id}`; `:90-91` marca `estado='importado'`; a
  sidebar linka o lançamento (`templates/ia_ocr/_revisao_sidebar.html:26-29`).
- Lançamento excluído: a FK vira NULL e o ato volta a pendente mantendo o
  rastro (`consulta.py:57-60`) — é o que P8 pede.

**Sem campo novo.** O que falta não é o vínculo, é ele sobreviver à
reextração (P7): a consulta filtra `campo__extracao_id=extracao.pk`
(`consulta.py:65-68`), então uma extração nova da mesma parte mostraria atos
já salvos como pendentes — e `salvar_ato` só barra "já salvo" dentro da mesma
extração (`salvar.py:75-82`). Risco real de lançamento duplicado na
reextração.

- Correção sem coluna nova: ao criar a extração nova, repontar
  `ImportacaoIA.campo` dos atos salvos para o `CampoSugerido` do mesmo ato
  (casar por rótulo/número do ato, não por índice). É regra, não schema.

**Esforço:** V3 = 0 (já existe). Carry-over da reextração (P7) = ~1 dia.

### V7 — marcador "p.N"

- Quem cria: JS da revisão, `static/dominial/js/ocr_revisao_formulario.js:134-167`;
  o selo é um `<button>` com `'p. ' + info.pagina` (`:138`), inserido ao lado
  do input (`:169-184`). Carregado só na tela de revisão
  (`templates/dominial/lancamento_form.html:194-199`).
- De onde vem: do `evidencias` do prefill (`ia_ocr/formulario/prefill.py:160-173`;
  partes `ia_ocr/formulario/partes.py:7-35`; origens
  `ia_ocr/formulario/origens.py:60-89`), montado em
  `ia_ocr/formulario/texto.py:66-78` a partir de
  `CampoSugerido.evidencia_pagina` / `evidencia_trecho`
  (`ia_ocr/models/extracao.py:102-108`); a view injeta em
  `ia_ocr/views/revisar.py:354`. O valor nasce no A3:
  `ia_ocr/revisao/campos_payload.py:219-249` valida a página contra o texto do
  job e exige o trecho como substring do texto vigente (senão vira pendência
  `evidencia_invalida` / `trecho_ausente`).
- O que faz hoje: **clique** (não hover) alterna um detalhe com o trecho
  mascarado (`ia_ocr/mascaras.py:26`) e o link "ver a página N"
  (`?pagina=N` na tela de texto). O `title` é genérico, sem o trecho.
- Sem página e sem trecho: nenhum selo (`texto.py:72-73`). Com página e sem
  trecho: só "p. N" com detalhe vazio.
- **P9 muda:** hover (ou clique + `title` com o trecho). ~0,5 dia.

### V8 — revisão de texto por página

**Sim, é por página.** `confirmar_pagina` / `editar_pagina` operam em
`(job, numero_pagina)` (`ia_ocr/services/paginas.py:65-98` e `:101-131`) com
versão otimista (`:50-62`); a tela é uma aba por `job.paginas`
(`ia_ocr/views/jobs.py:88-102`) e as rotas são por `numero`
(`ia_ocr/views/paginas.py:38-136`); o estado é derivado por página
(`ia_ocr/models/job.py:291-309`).

**Restringir a uma parte:** sim, se a parte for um job próprio — tela, travas
e a régua "todas confirmadas" (`ia_ocr/views/resposta.py:73-90`;
`ia_ocr/services/extracao.py:119-122`) passam a valer por parte sem mudança.
No desenho "um job com subconjunto de páginas" há duas guardas a mudar (as
mesmas linhas) e o "Confirmar todas" (`ia_ocr/services/paginas.py:134-162`).

**Esforço:** 0 no desenho "parte = job"; 1 dia no desenho "subconjunto".

### V9 — o que serve sem mudança / o que muda

**Serve sem mudança** (parte = `OcrJob` com páginas absolutas):
- tela de texto, confirmação e edição por página (V8);
- gate "todas as páginas confirmadas" e o POST de extração por job
  (`ia_ocr/services/extracao.py:104-200`);
- payload de extração só com as páginas do job (`:129-138`) e validação
  (`ia_ocr/extracao_schema.py:299-301`);
- revisão ato a ato — travas, rascunho, navegação, salvar
  (`ia_ocr/revisao_ato/salvar.py:37-141`; `ia_ocr/views/revisar.py:319-398`);
- evidência p.N/trecho (V7) e vínculo ato→lançamento (V3);
- extração só sob clique (P3): há um único call site, o POST
  `extrair_campos_ocr` (`ia_ocr/views/paginas.py:178-185`).

**Muda:**

1. **Entrada e navegação de partes.** Hoje o card mostra só
   `arquivo.ocr_jobs.all|first`
   (`templates/dominial/upload_documento_digital.html:56`) e
   `criar_job_ocr` só evita job ativo
   (`dominial/views/documento_digital_views.py:453-500`). Falta calcular as
   partes de `page_count`, o botão "próxima parte" e a lista com o estado de
   cada parte (P10). ~1,5–2 dias.
2. **Intervalo no job** — V2, bloqueado por aprovação. 3–4 dias.
3. **Numeração absoluta** — remap no worker/finalização, incluído no item 2.
4. **Barra lateral entre partes (P6).** `revisao_ia.atos` vem de UMA extração
   (`ia_ocr/views/revisar.py:355-385`; `ia_ocr/revisao_ato/consulta.py:44-93`);
   para os atos das partes anteriores aparecerem abaixo é preciso agregar os
   lançamentos já salvos do documento. ~1–1,5 dias.
5. **Fronteira da parte (P4).** O trecho sem marcador no topo não pode ir
   nesta extração: o contrato rejeita `meta.pages_used` fora das páginas do
   job (`ia_ocr/extracao_schema.py:299-301`). Depende do V6 (o serviço dizer
   onde começa o primeiro ato) e, no Umbelino, ou estender a parte para trás
   (preferível, sem mudança de contrato) ou aceitar texto de fora do job.
   ~1–2 dias, dependente do V6.
6. **Parte sem marcador (P5/D10).** Hoje o serviço devolve 1 ato e a tela só
   tem o caminho "sem atos" (`ia_ocr/views/revisar_sem_atos.py`). O aviso é
   barato (~0,5 dia); a marcação manual dos atos no texto é escopo maior
   (2–3 dias) e depende de decisão.
7. **Reextração da parte (P7)** — carry-over do vínculo (V3). ~1 dia.

**Total no Umbelino, fora o V2:** 4–6 dias (sem a marcação manual do D10).
Com o V2 aprovado: 7–10 dias.

Nota sobre P2: adiantar o OCR da próxima parte é só criar o job antes —
o worker da fila já processa. Custa API sem o analista ter pedido, então o
mais simples e coerente com o princípio 3 é não adiantar.

O card do D9 (parar de mapear `observacoes` da extração para
`Lancamento.observacoes`) continua valendo, no ciclo normal de revisão; não
faz parte destas verificações.

## 10. Decisões do RT (08/12/2026), reestimativa do V2 e plano em PRs

### 10.1 Decisões

- **Schema aprovado:** 2 colunas anuláveis em `OcrJob` — `pagina_inicial`,
  `pagina_final` (NULL = documento inteiro). Nada além disso.
- **V1 no serviço:** o ocr-service processa o intervalo e devolve número de
  página **absoluto**. Sem recorte no Umbelino (302 de 1.330 PDFs de produção
  falham no pypdf) e sem remapeamento de numeração.
- **A3 não muda:** o prefixo vem no **envelope** do /v1/extract, fora do A3,
  como lista `{pagina, texto}` com página absoluta. Sem v1.3.
- **Persistência do prefixo:** não existe campo que guarde o envelope
  completo (§10.2). O prefixo é gravado em
  `ExtracaoSugerida.payload_servico['_prefixo']`, acrescentado **depois** da
  validação do A3 — sem coluna nova e sem sujar o A3, que segue validado.
- **Reenvio:** o pedido da parte seguinte leva o prefixo em campo próprio
  `prefixo` (mesma forma), **não** dentro de `paginas` — o serviço não teria
  como saber onde a parte termina se os dois blocos fossem uma lista só
  (as páginas do prefixo começam exatamente na página seguinte à da parte).
- **`modo="parte"`** em todas as partes, exceto a que contém a página 1.
- **"Próxima parte"** libera quando a anterior foi **extraída** (não revisada
  nem salva).
- **P4 sem estender a parte:** prefixo guardado e reenviado como continuação
  (vem depois do texto da parte).
- **P5 só o aviso:** orienta a pôr cada marcador no início de uma linha. Sem
  ferramenta de marcação de atos.
- **P7:** o casamento do ato na reextração não pode depender só do número —
  averbação de transcrição frequentemente não tem número. Usa tipo + número e,
  sem número, tipo + posição; com teste em transcrição.
- **P9:** hover no "p.N" mostra o trecho com o mesmo mascaramento de hoje.
- **P11 (novo):** prefixo alterado na reextração marca o último ato da parte
  vizinha, com aviso que não bloqueia; se já virou lançamento, o aviso fica no
  lançamento.

### 10.2 Adendo de contrato — V1 e V6 (campos opcionais, aditivo)

Nada muda para o documento de até 5 páginas nem para quem não manda os campos.

**V1 — `POST /v1/ocr/jobs`** (multipart; hoje leva `job_id`, `dpi`,
`timeout_seconds`, `max_pages` — `ia_ocr/ocr_client/cliente.py:95-105`):

- Novos campos opcionais `pagina_inicial` e `pagina_final` (inteiros, 1-based,
  inclusivos).
- Ausência dos dois = documento inteiro (comportamento atual). Só um dos dois,
  invertido, `< 1` ou `> page_count` → 400 `INVALID_PAGE_RANGE`.
- `pages[].page` continua **absoluto** no PDF (1..`page_count`) e, no
  intervalo, o conjunto devolvido é exatamente
  `{pagina_inicial..pagina_final}`.
- `source.page_count` continua o total do PDF (não o tamanho do intervalo);
  `progress.pages_done` conta só o intervalo.
- `sha256` continua o do PDF inteiro (não há recorte).
- Efeito no Umbelino: `ia_ocr/services/conclusao.py:42-57` passa a validar o
  conjunto devolvido contra o intervalo do job em vez de `1..page_count`;
  orçamento/lease pelo tamanho da parte.

**V6 — `POST /v1/extract`** (JSON Umbelino → serviço; hoje leva
`schema_version`, `job_id`, `tipo_documento`, `paginas`, `contexto` —
`ia_ocr/services/extracao.py:129-138`):

- Request, novos campos opcionais:
  - `modo_parte` (bool, default `false`);
  - `prefixo`: lista de `{pagina, texto}` — o prefixo recebido da parte
    anterior, em campo próprio (não dentro de `paginas`; ver §10.1). É
    **continuação**: entra **depois** do texto da parte, porque o ato que ele
    completa começa nesta parte e termina nas páginas do prefixo.
- Response (envelope, **fora do A3**): `prefixo` opcional, mesma forma (lista
  de `{pagina, texto}`): o texto do topo desta parte antes do primeiro
  marcador, **não extraído**. Ausente quando não há texto antes do primeiro
  marcador ou quando `modo_parte=false`.
- Em `modo_parte=true`, `acts` traz só atos com início e fim em texto desta
  parte (mais o prefixo recebido). `modo_parte=false` (parte que contém a
  página 1): extração normal, inclusive a abertura; o prefixo recebido
  continua valendo como continuação.
- Correções de texto (`envelope.paginas`): exatamente as páginas da parte. Se
  vierem também as do prefixo, o Umbelino ignora as extras e continua exigindo
  todas as da parte (hoje a igualdade é estrita:
  `ia_ocr/services/extracao.py:55-81` e `:149-152`).
- `meta.pages_used` pode citar páginas do prefixo. O Umbelino passa a aceitar
  a união (páginas do job + páginas do prefixo); hoje só aceita as do job
  (`ia_ocr/extracao_schema.py:299-301`). A evidência de campo em página do
  prefixo é validada contra o texto do prefixo
  (`ia_ocr/revisao/campos_payload.py:238-248`), que precisa entrar no mapa de
  textos usado na desnormalização
  (`ia_ocr/revisao/desnormalizacao.py:29-32`) e no prefill.
- A3: **não muda** (sem v1.3). Nada de campo novo no schema.

**Persistência do prefixo — confirmação de campo.** Não existe campo que
guarde o envelope completo: `ExtracaoSugerida` tem `payload` (A3 enriquecido)
e `payload_servico`, e este último guarda **só** `envelope['extracao']`
(`ia_ocr/services/extracao.py:151`, `:183-193`), enquanto `envelope['dpi']` vai
para `OcrJob.dpi` (`:195`) e `envelope['paginas']` vira
`PaginaOcr.texto_corrigido` (`:178-181`). Portanto:
- gravar o prefixo em `ExtracaoSugerida.payload_servico['_prefixo']`, **depois**
  de `validar_payload` (`:152`) e depois de `enriquecer_payload` (`:182-184`),
  para não entrar no A3 validado nem no `payload` enriquecido;
- quem lê `payload_servico` usa `.get()` de chaves do A3
  (`ia_ocr/revisao/dados.py:92`, `ia_ocr/formulario/areas.py:45`,
  `ia_ocr/formulario/origens.py:124`,
  `ia_ocr/services/finalizacao.py:33`), então a chave extra não afeta nada;
  o hash de estado em `dominial/views/documento_digital_views.py:244-262`
  passa a incluir o prefixo, o que é desejável;
- a parte seguinte lê o prefixo da extração **vigente** da parte anterior
  (`extracao_vigente()`), não de uma extração antiga.

**Fluxo das partes.** "Próxima parte" libera quando a da frente foi
**extraída** (job em `extraido`, `revisado` ou `importado`, com extração
vigente). A parte que consome o prefixo da parte K é a de intervalo
`pagina_final == K.pagina_inicial - 1` — determinístico, sem guardar relação.

**P11 — prefixo alterado.** Ao criar uma extração nova para um job que já
tinha prefixo, comparar o `_prefixo` novo com o da extração anterior; se
mudou, marcar o **último ato** (maior `posicao`) da extração vigente da parte
consumidora:
- ato ainda não salvo: gravar o motivo `prefixo_alterado` em
  `CampoSugerido.motivos_revisao` das linhas do ato e mostrar o aviso no
  banner. **Não** setar `requer_revisao`: isso cria pendência
  `revisao_pendente` bloqueante (`ia_ocr/revisao/pendencias.py:91-93`) e P11 é
  aviso, não pendência;
- ato já salvo: acrescentar o aviso em `ImportacaoIA.avisos` do lançamento
  (mesmo caminho do #332, `ia_ocr/revisao_ato/avisos_registrados.py`), com
  texto fixo em `TEXTO_CONTROLADO` (nada de texto do OCR);
- registrar `prefixo_alterado` como `INFORMATIVO` em
  `ia_ocr/classe_pendencia.py:14-47` — motivo desconhecido falha fechado e
  bloquearia: `:50-52`;
- teste obrigatório: reextrair a parte editando a página de fronteira e
  conferir que o último ato da parte vizinha aparece marcado, que o ato salvo
  recebe o aviso no lançamento e que nada bloqueia a finalização.

### 10.3 Casamento do ato na reextração (P7)

Ordem de precedência, determinística e sem campo novo:

1. mesmo **tipo efetivo** (R/Av/Abertura, o do `Lancamento` já gravado) e
   mesmo **número** normalizado, quando os dois lados têm número;
2. sem número (averbação de transcrição): mesmo **tipo efetivo** e mesma
   **posição** entre os atos daquele tipo na parte;
3. empate (dois candidatos) → não casa automaticamente; a tela mostra o ato
   como pendente com o aviso de que pode já estar salvo, e o salvar recusa
   `ja_salvo` se o lançamento correspondente existir. Nunca cria duplicata em
   silêncio.

O teste obrigatório é o de transcrição: reextrair uma parte com averbações sem
número e garantir que os atos salvos continuam "importado", apontando para os
mesmos lançamentos, e que nenhum segundo lançamento é oferecido.

### 10.4 Reestimativa do V2 (Umbelino, com as decisões)

Sem recorte e sem remap; o custo foi para o contrato no ocr-service.

- Migração + 2 colunas + validação (os dois ou nenhum; 1 ≤ inicial ≤ final ≤
  `page_count`) + testes — 0,5 d.
- Criação do job de parte com o intervalo (serviço de criação + cálculo das
  partes a partir de `page_count`) — 1 d.
- Cliente OCR: enviar `pagina_inicial`/`pagina_final` quando houver e tratar
  `INVALID_PAGE_RANGE` — 0,5 d.
- Finalização: validar o conjunto devolvido contra o intervalo, gravar páginas
  absolutas, orçamento/lease pelo tamanho da parte — 0,5 d.
- `reprocessar`/`retry` de parte (herdar o intervalo; nunca virar job do
  documento inteiro) — 0,5 d.
- Testes de integração com backend falso devolvendo páginas absolutas +
  regressão do documento inteiro (≤5 páginas intocado) — 1 d.

**Total: 3–4 dias** (mesma faixa de antes; risco menor, dependência do PR de
contrato do ocr-service).

### 10.5 Plano em PRs

Pré-condições: merge do #120 e teste com analistas em documentos de até 5
páginas. O6 e O7 vêm antes. A fila do roadmap (R1–R9) continua valendo; este
plano é a sequência interna do bloco v3 e não reordena nada.

| # | Repo | Escopo | Depende | Esforço |
|---|---|---|---|---|
| 0 | Umbelino | este documento (v3 + §9 + §10) | — | em revisão |
| 0b | ocr-service | contrato V1 (intervalo, números absolutos) e V6 (`modo_parte` + `prefixo` no envelope, A3 intacto) | — | outro perfil |
| 1 | Umbelino | `OcrJob.pagina_inicial/pagina_final` + validação + migração; sem mudança de comportamento (NULL em tudo) | 0b (só o formato) | 0,5–1 d |
| 2 | Umbelino | cliente/worker com intervalo, finalização por intervalo, `reprocessar`/`retry` de parte | 1, 0b-V1 | 1,5 d |
| 3 | Umbelino | criação e navegação de partes (jornada §3, P10, aviso P5) | 2 | 1,5–2 d |
| 4 | Umbelino | barra lateral entre partes (P6) | 3 | 1–1,5 d |
| 5 | Umbelino | prefixo (P4): request `prefixo`, envelope `prefixo`, `_prefixo` em `payload_servico`, reenvio, evidência e `pages_used` do prefixo, `modo_parte` exceto página 1, trava da próxima parte | 3, 0b-V6 | 1,5–2 d |
| 6 | Umbelino | reextração: casamento P7 (tipo+número; sem número, tipo+posição) + P11 (prefixo alterado) + testes em transcrição | 3, 5 | 1,5–2 d |
| 7 | Umbelino | hover no "p.N" (P9) | — | 0,5 d |

Total Umbelino: 8–10,5 dias, sequencial; 7 pode correr em paralelo com 4–6
(arquivos diferentes). Cada PR: branch a partir da `develop` atualizada, PR
para `develop`, testes do módulo, limite de 400 linhas por arquivo.

