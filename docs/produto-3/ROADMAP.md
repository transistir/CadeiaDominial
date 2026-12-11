# Roadmap — Produto 3

> **Fila reordenada 04/09/2026 por sequência lógica de desenvolvimento;
> nova reordenação aprovada pelo Hiure em 23/09/2026** (bugs de produção
> primeiro no R3, a começar pelo #218 — ver "Status geral").
> **Reordenação 30/09/2026 (aprovada pelo Hiure): R9 antecipado** — #132
> (PR #133) passa a ser o próximo bloco de execução, com meta de release
> **v1.1.0**. R4–R8 deslizam para depois do R9; **R3/R3.5 ficam PAUSADOS
> até a v1.1.0** (exceção de fila registrada na seção R9). Ver seção R9.
> **Ampliação 02/10/2026 (pedido do Hiure):** 4 novas funcionalidades
> criadas e mapeadas (**#251–#254**, novo bloco **R10** — pós-v1.1.0);
> 8 issues abertas em 29–30/09 que estavam fora dos blocos numerados
> foram incorporadas (**#232, #238, #240, #248** → R3; **#234, #235,
> #243, #249** → R8). Testes da v1.1.0 seguem em andamento — escopo da
> release congelado. *(Superado: a v1.1.0 saiu em produção em 13/10/2026 e o
> bloco R9 está encerrado — ver seção R9.)*
> **Enfileiramento 14/10/2026 (autorizado pelo Hiure):** três issues criadas
> em 08/10 e fora dos blocos numerados entram na fila — **#270** → R4 item 10;
> **#267** → R3 item 16; **#266** → R3 item 17. Origem: levantamento do
> Produto 3 contra o contrato FADESP 019/2026
> (`docs/produto-3/LEVANTAMENTO_PRODUTO3_CONTRATO.md`), que também delimita o
> escopo (só código Django/D3 — fora: FUNAPE Fase 3, React Flow/v2 e Produto 4).
> **Enfileiramento 19/10/2026 (autorizado pelo Hiure):** **#297** entra no
> **R4 item 11** — exibir "Anexar Arquivo" em documento importado e gravar o
> arquivo no documento do **imóvel de origem** (mesmo padrão de redirect do
> `novo_lancamento`; um único `DocumentoDigital`, compartilhado pelas cadeias).
> **Reestruturação 17/11/2026 (autorizada pelo Hiure no teste do servidor de
> testes):** a revisão da extração deixa de ser tela própria com um card por
> ato e passa a ser **o formulário de lançamento**, um ato por aba na sidebar,
> **sem gravar nada até o usuário confirmar o formulário daquele ato**. A tela
> de cards é aposentada. Isso entra como **I-14 (#341)**, **P0 da trilha F3**,
> depois de fechar o **I-11d (#324)** e antes do I-7/I-8. Consequências na
> fila: **#331 (I-12)** é reescopado para "exportar o que foi importado" (a
> prévia em planilha deixa de ser a forma de conferir); **#332 (I-13)** fica
> **absorvido** no I-14 (pendência bloqueia o salvar daquele ato, não o
> documento). O I-14 também fecha a regressão do **#271** (Forma/Título com
> vocabulário e sugestões), porque esses campos passam a ser os do formulário.
> **Enfileiramento 16/11/2026 (autorizado pelo Hiure):** **#334** — botão
> "Baixar certidões" na `ver-cadeia-dominial`, gerando um ZIP com todos os
> PDFs anexados (via `upload-digital`) aos documentos da cadeia — entra como
> **primeiro item do R4 (item 0)**, executado **assim que a trilha F3 fechar
> (I-7/I-8)**. Não reordena R1–R10: apenas antecede os demais itens do R4.
> **Replanejamento 29/10/2026 (Hiure — issue #307):** a sprint da F3 é
> reorganizada. A **#307** (UX/robustez do OCR no teste ponta a ponta:
> expectativa de tempo, progresso quando `pages_done=0`, backoff do polling
> e confirmação de que o worker roda no servidor de testes) entra na seção
> **F3** como **I-9** e é executada **antes do I-6**, porque sem ela o teste
> ponta a ponta não é confiável — worker frio leva até ~12 min sem sinal na
> tela e 15 s de rede instável já viram "falha" na UI. Ordem da sprint:
> **I-9 (#307) → I-6 (#263) → I-7 (#264) → I-8 (#265)**. Esta entrada
> também corrige o estado do bloco: **I-3 (#279), I-4 (#288) e I-5 (#291)
> já estão em develop** — a seção F3 ainda dizia "I-3 em validação" (16/10).
> **Registro 16/10/2026 (decisão do Hiure no grupo Transistir_CadDomDev,
> opção (a) do status da fila):** a **Fase 3 (contrato FUNAPE — IA/OCR)** ganha
> seção própria neste roadmap (**F3**) como **trilha paralela** — é outro
> contrato, não disputa posição com R1–R10 e **não reordena** o Produto 3
> (FADESP 019/2026). Ordem decidida: **concluir I-3 → I-8 da trilha F3 e só
> então retomar o R4** (próximo bloco do Produto 3, meta v1.2.0). Registrado
> porque até 15/10 o roadmap dizia "próximo = R4" enquanto o trabalho real em
> curso era a trilha IA/OCR — estado ambíguo que esta seção resolve.
> Este arquivo é o **source of truth da fila**. O `docs/PLANO_SPRINTS.md`
> (plano geral de 02/09) passa a ser **histórico** — não planejar por ele.
>
> Origem: feedback de uso real de Umbelino (doc 01/09) e Maurício (03–04/09)
> sobre o sistema em produção (cadeiadominial.com.br).

## Princípios da sequência (por que esta ordem)

1. **Fechar o ciclo antes de abrir new front** — validar no test server,
   fechar issues e fazer release do que JÁ foi mergeado (Sprint 5), senão o
   fio se perde de novo (foi o que aconteceu com #179).
2. **Demanda nº1 do cliente primeiro** — #179 (XLS consolidado por TI) foi
   pedido em 03–04/09 e é a pendência mais quente; dependência #166 ✅.
3. **Bugs de produção antes de UX** — #218 (Livro↔Folha no banco, 22/09) e
   #144 (dados Maurício, aberto 13/08) vêm antes dos rapid wins de interface.
4. **Agrupar por área de código** — export / cartórios / navegação: menos
   troca de contexto por sprint, review 3 modelos mais barato.
5. **O que depende de decisão do cliente vai pro final, com gate explícito**
   — #150 e #151 estão `pendente-analise-cliente`; o gate é disparado no
   início do R4 para dar tempo de resposta até o R7.
6. **Features grandes por último** — #123 (certificação) e #132
   (multi-usuário) só depois do solo estabilizado.
   **Exceção 30/09 (aprovada pelo Hiure):** #132/R9 foi antecipado como
   próximo bloco (meta v1.1.0) porque o PR #133 ficou zumbi e o solo já
   está estabilizado desde a v1.0.12; R3/R3.5 pausados durante o R9 — ver
   EXCEÇÃO DE FILA na seção R9. #123 segue por último.

## Status geral (snapshot 23/09/2026 — ver reordenação 30/09 na seção R9)

**✅ Entregue (mergeado em develop, PRs #177–#195):**
#108 CI · #159–#162 form bugs · #166 CRI · #145 PDF averbações · #172 troncos ·
#171 árvore no modal · #174 badge cadeia · #167 M anterior ·
**#13 área pt-BR · #179 XLS consolidado por TI (R2 completo) · #193 UF sugestões CRI**

**Releases:** v1.0.8 (01/09) · v1.0.9 (10/09, PR #190) ·
**v1.0.10 (12/09, PR #200 — #13/#179/#193, validada em produção)** ·
**v1.0.11 (20/09, PR #217 — #201 Fases 0+0b, #204, #210, #213 fase 1, #168;
GATE-LUANDRO autorizado pelo Hiure, deploy prod OK 18:45 UTC)** ·
**v1.0.12 (30/09)** · **v1.1.0 (13/10, PR #133 — #132 segregação de dados
por usuário; deploy de produção OK; #132 fechada na tag)**.

**🔥 Bug de produção (12/09):** #201/#202 — hotfix Fases 0+0b **em produção
na v1.0.11 (20/09)**; Fases 1–3 de saneamento (#202) **aguardando redefinição
via PRD** (tabela × exportações); #206 (origens homônimas) a revalidar. Veja **R3.5**.

**Fila Django (snapshot 02/10/2026): 59 issues abertas no GitHub — 46
Django** (excluídos #1 guarda-chuva e #61–#72 v2 fora de escopo).
**Atualização 29/10/2026:** 87 issues abertas — 21 com label `fase3-ia-ocr`
(trilha F3) e 12 com label `v2` (fora de escopo). O snapshot de 02/10 fica
como histórico.
- Cinco pendências de implementação que estavam fora dos blocos numerados
  foram incorporadas na reordenação 23/09: **#218, #219, #212** (R3), **#206**
  (R3.5), **#215** (R4).
- Mergeadas na v1.0.11: **#168, #201, #204, #210** — ✅ fechadas no GitHub
  em 23/09 (comentários apontam PR/release).
- **Incorporação 02/10/2026 (pedido do Hiure — "organize o que estiver fora
  do roadmap"):** as 8 issues abertas em 29–30/09 entram nos blocos —
  **#232** (filtro CRI falso-negativos), **#238** (observações apagadas na
  edição), **#240** (cobertura export #230), **#248** (hardening admin
  identidade) → **R3**; **#234** (importar-cartorios sem auth), **#235**
  (listener órfão + XSS imovel_form), **#243** (cobertura rollback #241),
  **#249** (mensagem de erro descartada em duplicata) → **R8**.
- **Novas funcionalidades 02/10/2026 (pedido do Hiure):** **#251** exportar
  fim de cadeia · **#252** opção "Outra" (texto livre) nos Estados do
  destacamento · **#253** cartório da transmissão sem CRI + histórico ·
  **#254** badge "Parcialmente sem Origem" — bloco novo **R10** (pós-v1.1.0).

**Reordenação da fila aprovada pelo Hiure em 23/09/2026** (revisão Codex
gpt-6-sol xhigh: rodada 1 REJEITA, 6 MUST-FIX incorporados na v2 aprovada).

---

## R1 — Fechar o ciclo do Sprint 5 — 🟢 quase fechado (restam #187 + milestone + housekeeping 23/09)

> Gate de tudo: sem isso a fila cresce e se perde de novo.
> **R2 antecipado 10/09/2026 por demanda urgente do Hiure** (formatação do
> XLS = layout do PDF, #179, nunca desenvolvida). #187 e o milestone ficam
> pendentes e entram na sequência do #179.

1. **Validação no test server** dos PRs #177–#188 ✅ **FEITO 10/09/2026**
   (imóvel 265/Guyraroká usado no lugar do 499 — test server tem outra
   numeração; PDF 23 págs + XLS inspecionados, suites 18/18 e 42/42 OK)
   → **10 issues fechadas nesta validação: #145 #159 #160 #161 #162 #166
   #167 #171 #172 #174** (+ #152 já fechada antes — 11 no total).
2. **Release develop → main + tag v1.0.9** ✅ **FEITO 10/09/2026**
   (PR #190 mergeado + tag v1.0.9 — GATE-LUANDRO autorizado).
3. **#187** limpar `cartorio_hidden` stale quando operador edita nome do
   cartório (P2 do review do PR #186 — código quente, mesma área do #167).
4. GitHub: criar milestone "Produto 3" e mover a fila (decisão luandro/Hiure).
5. **Fechar no GitHub as issues já mergeadas na v1.0.11** ✅ **FEITO 23/09/2026**
   (comentário apontando PR + release PR #217/tag `v1.0.11`): **#168** (PR #216),
   **#201** (PRs #203/#205 — Fases 0+0b; Fases 1–3 seguem no #202),
   **#204** (PR #207), **#210** (PR #211).
6. **PRs zumbis — decidir destino** (reaproveitar ou fechar): **#103**
   (→#98, issue já fechada — candidato a fechar); **#136** (→#110, parado
   desde 21/08) — avaliar antes de iniciar #110 (R3 item 8); **#133**
   (→#132, parado desde 09/08) — avaliar antes do kickoff do #132 (R9).
7. **#215 — inventário SOMENTE LEITURA** dos registros `Pessoas`
   potencialmente corrompidos: iniciar em paralelo (**não bloqueia a
   fila**). O reparo em si fica no R4 (item 6), gateado na validação do
   cliente.
8. **PR deste roadmap** (branch `docs/roadmap-v1.0.11-release` → `develop`)
   só abre depois de incorporar a reordenação aprovada (✅ incorporada
   23/09) — ✅ **PR #220 aberto em 23/09** (`docs/roadmap-v1.0.11-release`
   → `develop`; docs-only, Greptile 4/5, Codex connector 2× P2 corrigidos
   neste commit).

## R2 — Exportação consolidada — ✅ FECHADO 11/09/2026 (PRs #191/#192/#194)

> Demanda nº1 do cliente (03–04/09): "centenas de imóveis numa planilha só,
> a formatação do PDF é ideal".
> **Antecipado em 10/09/2026 (autorização do Hiure na sessão).**
> Ciclo de revisão: Opus 5 ×3 rounds + Codex GPT-5.6 gate ×2 + Greptile 5/5.
> P1 Security corrigido: injeção de fórmula + XSS neutralizados.

1. **#13** área em ha perde formato 0,0000 nas tabelas ✅ **FECHADA 11/09**
2. **#179** relatório consolidado XLS por TI, formato = layout do PDF ✅
   **FECHADA 11/09** (sem emojis, aba por imóvel + Resumo, origem tratada,
   cabeçalho sem duplicatas — validado no test server pelo Hiure)
3. **Follow-ups do review (não bloqueantes):** bound de trabalho do
   consolidado p/ TIs gigantes; aviso em relatório parcial; performance do
   `CadeiaCompletaService` recursivo (medir com base real do Maurício);
   bug vizinho `documentos_compartilhados` (chave morta em
   `exportar_cadeia_dominial_excel`) — candidatos a issue.
4. **NA FILA (pedido Hiure 11/09):** export XLS de cadeia única (botão na
   tela "Cadeia Dominial Geral") deve usar o MESMO padrão novo do
   consolidado (cabeçalho sem duplicatas, tipografia/cores do PDF, área
   pt-BR, origem tratada, sem emojis). Deve ser simples: trocar a view por
   imóvel para chamar `renderizar_planilha_imovel` (renderer já
   compartilhado) com os mesmos estilos — conferir se algo do layout antigo
   ainda diverge.
5. **Correções pós-teste do cliente (11/09):** cabeçalho duplicado
   Área/Origem/Observações no XLS (bug visual reportado com screenshot) —
   ✅ corrigido e mergeado (PR #194, commit `cfa25fb`): merge vertical
   `N:N+1/O:O+1/P:P+1` = rowspan do PDF; cobre os DOIS exports (consolidado
   + cadeia única, renderer compartilhado) → item 4 acima já atendido
   automaticamente. **Validado no test server (11/09): #13 e #179 FECHADAS.**

## R3 — Integridade de documentos/cartórios I — 🧊 NA GELADEIRA (decisão Hiure 02/10/2026)

> 🧊 **GELADEIRA 02/10/2026 (decisão do Hiure, grupo Transistir_CadDomDev):**
> "o R3 precisa ser revisto pq muita coisa foi feita manualmente na correção
> dos cartorios e nao entrou nos commits e nem no servidor de testes, muito
> fix foi feito direto no servidor de prod (um erro, mas foi feito isso).
> vamos deixar o R3 na 'geladeira' por agora pois não é um problema urgente."
> **Critérios de destravar** (detalhe em `PLANO_ESTRATEGICO_POS_V110.md`):
> (1) dump fresco de produção restaurado no test server (reaproximar os
> dados); (2) revisão item a item contra os dados reais — o que ainda
> reproduz, o que os fixes manuais já resolveram; (3) reordenação aprovada
> pelo Hiure. ⚠️ Ressalva registrada: #238 (data-loss de observações) e
> #223 (500 criar documento) podem ser puxados caso a caso se virarem
> problema real de uso (regra da EXCEÇÃO R9).
> ⚠️ **REVALIDAR CONTRA O CÓDIGO ATUAL ANTES DE INICIAR** (pedido Hiure
> 11/09): export/cartórios mudaram muito no R2 (#166/#172/#179, renderer
> compartilhado, helper de origem) — conferir se cada bug ainda reproduz e
> se as causas raízes anotadas nas issues continuam válidas.
> Bug de produção + brechas de duplicidade. #144 é o mais antigo aberto
> com dados reais envolvidos (desde 13/08).
> **Reordenado 23/09 (aprovação do Hiure): bugs de produção primeiro** —
> #218 → #144 → #219 → #212, depois os itens já planejados. Estimativa
> revista de ~1–1,5 para ~1,5–2 semanas *(superada pela geladeira 02/10)*.

1. **#218** ✅ P1 produção: Livro↔Folha invertidos — **CONCLUÍDO 26/09**
   (PR #224, squash `b3e9026f` em develop; Opus 5.5 ×2 APPROVE + Greptile 5/5;
   Codex indisponível por infra nos deltas finais — aceito pelo Hiure).
   Formulário de lançamento não edita mais livro/folha de documento com
   valores definidos (campos `disabled` + link Editar Documento); divergência
   em POST gera aviso explícito (create e edição) em vez de descarte
   silencioso; redirect 500 pré-existente de editar/excluir documento
   corrigido. Suite 621 = baseline, zero regressão. **Dados históricos:**
   levantamento de 13 candidatos (5 confirmados por swap-exato com gêmeo)
   postado na issue; correção **manual pelo usuário** via Editar Documento
   (decisão Hiure 26/09 — sem script de reparo). Issue fechada; release com
   o fix fica para a próxima tag develop→main. Débito derivado: **#223**
   (novo_documento 500 — assinatura incompatível; posição na fila: R3
   item 11). **PENDÊNCIA ABERTA — reparo histórico manual:** os 5 registros
   confirmados (lista na issue #218) seguem invertidos em produção até o
   usuário corrigi-los via Editar Documento; registrar aqui a conclusão
   (`reparo manual ✅ dd/mm`) para fechar a pendência.
2. **#144** 🐛 produção: origem lançada (T585) não aparece na árvore —
   regressão v1.0.3→v1.0.5 ligada a cartórios (imóvel M955, Amambai; aberta
   desde 13/08). Revalidar contra o código atual (nota acima).
   **Fase 1 ✅** PR #226 (squash `bfc6c3de`) — árvore; **fase 2 ✅** PR #231
   (squash `e0089329`) — cartório/livro/folha por posição de origem na
   persistência. Débitos derivados: **#228**, **#229** (item 2a, ✅), **#230**
   (item 2b), **#237** (follow-up dos P2 do PR #236).
2a. **#229** ✅ URGENTE (Hiure 29/09, repro lançamento 8374 no teste):
   tabela da cadeia detalhada/API/XLSX mostram o MESMO cartório para todas as
   origens — `formatar_origem_completa` anexa o `cartorio_origem` único legado
   a todas as partes do texto e ignora as linhas `LancamentoOrigem` (que a
   fase 2 do #144 já grava corretamente por posição). **CONCLUÍDO 29/09** —
   PR #236, squash `7f87318d` em develop (Opus 5.5 APPROVE ×2 + Codex astra
   APPROVE ×2 no head `6cf7aa7e`; Greptile 4/5 com 2 P2 não-bloqueantes →
   dívida em #237; Jev 3.64/0.78/0.11; suíte 766, zero regressão; merge
   autorizado pelo Hiure). Implementação: Sonnet 5 (round 1) + qwen3.7-max
   (round 2). Validar no teste: lançamento 8374 → T100 Iguatemi / T99 Navirai.
2b. **#230** 🐛 URGENTE (Maurício Ufpa via Hiure 28/09, produção imóvel 691):
   imóvel criado como Transcrição ganha documento automático `M{nº}`/matrícula
   — `criar_documento_matricula_automatico` hardcode matricula e ignora
   `tipo_documento_principal`. Efeitos: form de lançamento abre na matrícula
   errada, árvore não resolve o documento principal. Reparo do 691 é MANUAL
   pelo usuário (regra 26/09 — sem script em produção). Inclui #114 (FK
   cartório não-nullable no mesmo método). ✅ **CONCLUÍDO 30/09** — PR #239
   (squash em develop; #230 e #114 fechadas no GitHub em 30/09). Evidência
   histórica do estado "EM EXECUÇÃO 29/09": worktree
   `worktrees/issue-230-doc-auto-transcricao` (Opus 5.5 plan + qwen3.7-max
   impl + Opus/Codex review).
3. **#219** 🐛 validação: início de matrícula aceita a própria matrícula/
   transcrição como origem (auto-loop). Ponto de correção:
   `_sincronizar_origens_estruturadas` (identidade tipo + número normalizado
   + cartório vs documento do lançamento); inclui saneamento dos registros
   já gravados + testes. **Não** bloquear homônimos de cartório diferente
   (#206).
4. **#212** 🐛 P2: editar matrícula/tipo do imóvel não sincroniza
   `Documento.numero`/`tipo` — mesma classe do #210; o padrão de correção
   já existe no `ImovelDocumentoService`. P2: edição administrativa rara (o
   precedente #210 era cartório, edição comum).
5. **#114** ✅ `criar_documento_matricula_automatico` permite cartório None —
   **CONCLUÍDO 30/09** junto do #230 (PR #239).
6. **#141** 🐛 tratar IntegrityError (duplicidade canônica) em criar/editar.
7. **#149** ⚠️ avisar doc de mesmo tipo+número em cartório diferente.
8. **#110** levantar cartórios fantasmas + plano de merge (data quality —
   alimenta #113 do R5). **Antes de iniciar: checar o PR zumbi #136**
   (→#110, parado desde 21/08 — ver R1 item 6).
9. **#210** ✅ P1 produção: editar `Imovel.cartorio` deixava o documento
   principal no cartório antigo, e a matrícula sumia da cadeia (identidade
   resolvida por tipo+número+cartório). Corrigido com escopo reduzido:
   `ImovelDocumentoService` sincroniza SOMENTE o cartório (admin + views
   públicas), na mesma transação; cache do tronco principal desabilitado
   (LocMemCache multi-worker + invalidação transitiva insolúvel no hotfix).
   Sincronizar tipo/número do documento principal fica para **#212**
   (issue separada, ainda aberta — item 4 acima).
10. **#213 fase 1** ✅ **CONCLUÍDA 17/09** (PR #214, squash `e1274862`; Opus 5 ×2 +
   DeepSeek V4 Pro + Greptile 5/5 — Codex fora por cota): salvar lançamento
   **sobrescrevia o registro `Pessoas` compartilhado** quando o operador editava
   o nome sugerido pelo autocomplete (`pessoa.nome = texto; pessoa.save()`),
   corrompendo a ficha do imóvel. Corrigido: `lancamento_pessoa_service` **nunca**
   altera `Pessoas`; texto divergente do vínculo resolve o destino por
   `nome__iexact` (cria o registro de nome exato se não existir), o registro
   composto fica intacto e cada nome digitado ganha sua própria linha
   (`nome_digitado` guarda o texto). Duplicata mutante em `lancamento_service`
   virou delegação. 10 testes novos; o módulo dá 5F+1E contra o código antigo
   (regressão coberta de fato) e a suíte completa ficou com as mesmas falhas da
   baseline. **Achado novo durante a fase 1:** `unique_together
   (lancamento,pessoa,tipo)` + `get_or_create` colapsava N adquirentes com o
   mesmo `pessoa_id` em **1 linha** (sobrava só o último nome) — daí a resolução
   por nome exato, sem migração. Débitos: (a) o dado **já corrompido em produção
   não é reparado** (levantamento + script — issue **#215**), (b) lançamentos antigos ligados ao
   registro composto seguem exibindo o composto, (c) `lower()` não normaliza
   acento (`João` × `Joao` pode duplicar `Pessoas`). Fases 2–3 → R4.
11. **#223** 🐛 produção: POST `novo_documento` estoura 500 — a view chama
   `criar_documento(request, imovel)` incompatível com a assinatura do
   service e desempacota tupla que ele não retorna. Débito derivado do
   #218 (tela de criar documento do fluxo de lançamento quebrada); posição
   registrada a pedido da revisão Codex no PR #225.
12. **#232** filtro CRI do autocomplete deixa de fora ~169 cartórios
   legítimos tipo "Nº Ofício de X" (falso-negativos de `q_nome_cri()`,
   medidos em produção 29/09: 4.666 cartórios, 3.469 pegos pelo filtro).
   Follow-up do #227. **Atenção cruzada:** o #253 (R10) vai EXCLUIR CRI do
   campo de transmissão usando o mesmo helper — falso-negativo aqui vira
   falso-positivo lá; fazer antes ou junto do #253.
13. **#238** 🐛 data-loss silencioso: edição de documento abre campo
   Observações VAZIO e o save apaga o valor existente
   (`_observacoes_form.html` lê `lancamento.observacoes` em vez de
   `documento.observacoes`). Achado no co-review do plano do #230.
   Candidato a furar fila como P1 de produção (perda de dado em uso
   normal) — aprovação caso a caso do Hiure, mesma regra da EXCEÇÃO R9.
14. **#240** teste C2 do #230 promete ordem da exportação mas só verifica
   a árvore — cobrir `CadeiaCompletaService.get_cadeia_completa`
   (P2 do Greptile no PR #239). **Segue na geladeira do R3 (02/10)** — a
   afinidade com o #251 (R10, mesmo service) NÃO é exceção aprovada; se o
   Hiure quiser antecipá-la junto do #251, registrar a aprovação aqui
   (achado P2 convergente Codex+Greptile no PR #256). O TDD do #251 cobre
   `get_cadeia_completa` por conta própria.
15. **#248** hardening(admin): `DocumentoAdmin` ainda permite editar
   identidade (tipo/número/cartório) — última rota de "documento
   fantasma" após o #245 fechar a UI. Mesmo domínio do #212/#210
   (sincronização de identidade).
16. **#267** feat(origem): avisar homônimo **cross-type** — a origem
   declarada (tipo, nº) não existe no cartório, mas outro tipo com o
   **mesmo número** existe lá. Mesma família do #149/#206 (identidade
   registral ambígua). **Enfileirada 14/10 (Hiure).**
17. **#266** feat(árvore): ação de reparo para origens não resolvidas —
   criar o documento como declarado (tipo + número + cartório da
   origem), fechando o ciclo da pendência na própria árvore.
   **Enfileirada 14/10 (Hiure).**

## R3.5 — Fluxo de origens na cadeia (#201/#202/#206) — hotfix ✅ em produção (v1.0.11); 🧊 GELADEIRA junto do R3 (decisão Hiure 02/10)

> **Bug de produção ativo** reportado pelo Maurício (12/09): ao escolher a origem
> de uma **transcrição compartilhada** com origem dupla (caso real: imóvel 384,
> TI 201, T10786 → `T3280; T3281`), os documentos importados abaixo dela **somem
> da tabela** — "não tá dando pra visualizar nada do que é importado".
> Quebra a funcionalidade mais importante do produto: ver a cadeia na íntegra.
> **Antecipado na frente do R3** (bug de produção > débito planejado).
>
> Auditoria completa 12/09 com evidência coletada **no servidor de produção**
> (read-only). Plano: `docs/produto-3/PLANO_ORIGENS_ESCOLHAS.md`
> (**parcialmente superado** pela Fase 0b — o critério "17 docs com T3280/
> T3281 visíveis" descrevia o comportamento anterior; ver item 1b e a
> revisão Codex 24/09).
> Diagnóstico (12/09, histórico): backend correto na época (com escolha
> retornava 17 docs — comportamento pré-Fase 0b, ver item 1b; XLS já OK na
> v1.0.10) — quebra era **100% frontend** + default da página. 7 defeitos (D1–D7).
> **NÃO é regressão da v1.0.10** (exceto D3, formatação no re-render AJAX):
> o filtro `deveExibir` é hack de 09/2025 hardcoded para outro imóvel.
>
> **Reordenação 23/09 (aprovada pelo Hiure):** hotfix em produção → o
> restante do bloco executa **depois do R3** e antes do R4: #206 (revalidar
> escopo). O #202 fica **fora da sequência até existir o PRD** (não segura
> o R4).

1. **#201 Fase 0 — hotfix (v1.0.11)** ✅ **MERGEADA 13/09** (PR #203,
   squash `50ae2179` em develop). Pipeline Claude Opus 5 + Sonnet 5;
   reviews: Codex APPROVE (0 blocking) + Greptile 4/5. +521/−158 em 4
   arquivos: filtro client-side `deveExibir` removido; API devolve
   `area_formatada`/`origem_formatada` (mesmas funções Python dos filtros
   do template — paridade por construção); formatador duplicado em JS
   morto; 15 testes Django novos (508 linhas, fluxo tinha ZERO cobertura).
   Validado no test server com caso real (imóvel 4/TI 614, M6726 com 6
   origens): sem escolha 3 docs → com escolha M528 **12 docs, zero
   perdidos**. Deploy develop OK. ✅ **Release v1.0.11 em produção 20/09**
   (PR #217, tag `v1.0.11`, GATE-LUANDRO autorizado pelo Hiure, deploy CI success).
   ⚠️ Limitação conhecida: carga inicial ainda só mostra o tronco (D4) —
   Fase 1 do #202, aguardando redefinição (item 3).
1b. **#201 Fase 0b — ordenação canônica da cadeia** ✅ **MERGEADA 13/09**
   (PR #205, squash `65a73aa0` em develop; em produção na v1.0.11).
   - **Regra jurídica definida pelo Hiure (13/09):** (1) documento do imóvel
     sempre 1º; (2) **matrícula antes de transcrição — absoluta**, não
     desempate (M6861 vem antes de T21820); (3) número maior→menor,
     comparado como inteiro. **Data não participa** (no banco ela é quase
     toda fictícia/presumida — era a causa real da desordem).
     **⚠️ Escopo da regra (revisão Codex 24/09 + connector PR #221):**
     (2) e (3) valem **entre origens irmãs** de um mesmo documento e em
     todos os consumidores da chave canônica (`dominial/utils/ordenacao_cadeia.py`,
     única implementação): (a) a origem que a caminhada do tronco segue
     sem escolha do usuário + ordem dos botões de origem
     (`obter_origens_resolvidas`); (b) o documento inicial do tronco,
     quando falta o documento do imóvel (`identificar_tronco_principal`);
     (c) a ordem dos documentos fora do tronco no modal de sequência
     (`organizar_documentos_hierarquicamente`; regressão coberta em
     `test_issue_201b_ordem_cadeia.py`). As **linhas da tabela nunca
     são reordenadas globalmente** por tipo ou número: elas seguem a
     caminhada hierárquica (quem é citado aparece depois de quem o citou —
     docstring de `dominial/services/cadeia_dominial_tabela_service.py`).
     Reordenação global separaria um documento da sua origem (bug que a
     Fase 0b corrigiu).
   - Corrige **4 ordenações divergentes** que conviviam (linhas por data,
     expansão sem ordem, opções por `int` desc, opções por **string** desc)
     e o bug em que o **botão destacado ≠ cadeia exibida** (caso real M6726:
     destacava M717 mas caminhava por M1612).
   - Chave única em `dominial/utils/ordenacao_cadeia.py`, consumida por
     linhas da tabela (2 trilhas), botões de origem e default da caminhada
     do tronco. 24 testes novos (39/39 OK com os 15 da Fase 0); suíte
     completa no baseline.
   - **DECISÃO DE ESCOPO (Hiure, 13/09): aplicar em TUDO.** A caminhada do
     tronco é compartilhada com exportação PDF/XLS (`CadeiaCompletaService`),
     página da árvore e modal de sequência — todos seguem a mesma regra, por
     consistência jurídica (o que a tela mostra = o que o documento exporta).
     A exportação continua **agrupada por troncos**; muda qual origem o
     tronco segue por default. Medido no test server: **14 de 406 imóveis**
     mudam a caminhada (só os com origens M e T misturadas); **conjunto de
     documentos exportados inalterado**.
   - Validado contra o caso real 384: sem escolha
     `M8272, M7775, M2623, M2072, T13367, T10786, T3281, T2391` (exatamente
     o esperado pelo Hiure); com escolha T3281 → só o tronco de T3281
     (o galho irmão T3280 fica de fora). **Evidência histórica (revisão
     Codex 24/09):** os "17 docs com T3280/T3281 visíveis" citados antes
     aqui eram o comportamento de expansão ANTERIOR à Fase 0b; o
     comportamento atual (garantido por `test_issue_201_origens_cadeia_tabela.py`)
     é: com escolha, somente o tronco da origem escolhida aparece. Qualquer
     nova expansão (ver os dois galhos juntos) continua dependente do PRD
     do #202 (item 3).
2. **#206** 🐛 origens homônimas — escopo **A REVALIDAR contra o código
   atual** antes de estimar. O diagnóstico original ("sessão grava só o
   número") está desatualizado: o fluxo principal já grava `documento:<id>`
   na sessão (API `escolher_origem_documento` em `api_views.py`; teste do
   segundo homônimo em `test_issue_201b_ordem_cadeia.py`). Restam caminhos
   residuais que comparam por código (ex.: expansão recursiva) — levantá-los
   primeiro. **Critério de saída do R3.5 (revisão Codex 24/09):** o bloco
   só fecha quando o #206 estiver (a) corrigido e validado no test server,
   OU (b) encerrado com evidência de que seus critérios já estão atendidos
   pelo código atual — diagnóstico sem desfecho não encerra o bloco (regra
   do AGENTS.md: "mark each release block done before starting the next
   one"). Se a revalidação confirmar trabalho, reestimar o início do R4
   antes de avançar.
3. **#202 Fases 1–3 — saneamento estrutural** — 🚦 **AGUARDANDO
   REDEFINIÇÃO**. Primeira tentativa abandonada em 14/09 (ordem por galho
   ambígua; PRs #208/#209 fechados sem merge; worktree mantido para
   reabrir). Retomada exige **PRD que distinga tabela × exportações**. As
   fases abaixo são direção, sujeitas ao PRD:
   - F1: "cadeia sempre expandida" (trilha única no service) **NÃO é
     requisito fechado** — decidir no PRD; corrigir cache (`sort()` in-place
     corrompe valor cacheado — conferir: o #210 desabilitou o cache do
     tronco principal), sessão com escopo por imóvel
   - F2: testes anti-regressão — service, contrato JSON das APIs, golden test
     do imóvel 384, infra de teste JS (vitest)
   - F3: modularizar o JS (1373 linhas), remover ~40 `console.log`, sanitizar
     `innerHTML` (casa com #196)

## R4 — UX Umbelino: rapid wins + CRI (~1 semana; #215 sem estimativa fechada)

> **No início desta sprint: disparar o gate de decisão do cliente**
> (perguntas #150 e #151) — ver "Gates" abaixo. **Previsão 23/09:** o
> acréscimo de trabalho em R3/R3.5 desloca o início efetivo do R4 (e o
> disparo) para ~29/09–03/10.

> **Fora da fila (concluído):** **#193** UF nas sugestões digitadas de CRI ✅
> **FECHADA 12/09** (PR #195, commit `2677d9b7`; Codex 7/7 + Greptile 5/5;
> validada no test server — Guairá/PR×SP distinguíveis). Débito apontado na
> revisão (preexistente): XSS em innerHTML dos autocomplete — candidato a
> issue separada. **Incidente de deploy 12/09:** disco do test server 100%
> (221 imagens Docker, 52 GB) matou 2 deploys silenciosamente; resolvido com
> `docker image prune` + re-run. Débitos de infra candidatos a issue:
> (a) monitoramento/prune periódico de disco no test server,
> (b) `immutable` 30d em estáticos sem hash de versão (ManifestStaticFiles),
> (c) alerta quando deploy do CI falha.

0. **#334 🔁 P1 — EM EXECUÇÃO desde 21/11/2026 (a F3 fechou com o I-14)**
   botão **"Baixar certidões"** na `ver-cadeia-dominial`: ZIP com todos os PDFs
   anexados aos documentos da cadeia, em um clique. Escopo na issue: reutiliza
   `CadeiaCompletaService.get_cadeia_completa()` (inclui importados, cujo PDF
   fica no imóvel de origem — #297), só `application/pdf`, sem ZIP vazio,
   arquivo ausente não derruba o lote, segregação do #132 preservada. Geração
   com `SpooledTemporaryFile` + `FileResponse` (o `X-Accel-Redirect` atual serve
   um arquivo só). **Enfileirada 16/11 (Hiure).**
1. **#168** TAB não parar no campo sigla ✅ **MERGEADO 17/09** (PR #216,
   squash `0de729ea`; em produção na v1.0.11)
2. **#169** corrigir janela de fim de cadeia que **não** fecha *(P)*
3. **#170** botão Adicionar Lançamento no topo *(P)*
4. **#164** quadro azul M/T em uma linha *(P)*
5. **#173** proprietário 255→500 + migração *(P)* — ver #213: se a dor real for
   "muitos proprietários" (campo único com vírgulas), aumentar para 500 só
   alonga o nome composto; resolver #213 (modelagem multi-proprietário) pode
   tornar #173 parcialmente desnecessária — decidir em conjunto
6. **#215** 🔨 reparo dos dados de `Pessoas` corrompidos em produção
   (débito (a) da #213 fase 1) — 🚦 **GATEADO na validação do cliente**;
   o inventário somente leitura do R1 (item 7) é a entrada. **Sem
   estimativa fechada:** parte dos casos pode ser irrecuperável
   automaticamente — `Pessoas` não tem timestamps nem histórico, e nos
   casos antigos `LancamentoPessoa.nome_digitado == Pessoas.nome` (a
   heurística óbvia não detecta). **Exceção aprovada 23/09:** não bloqueia
   o fechamento do R4 nem o R5 — se a validação do cliente não chegar,
   escorrega para depois (ver "Gates de decisão").
7. **#213 fases 2–3** 🐛 UX + estrutural: autocomplete de adquirente/
   transmitente sugere o bloco inteiro de nomes compostos (operador apaga os
   excedentes a cada linha); modelagem de proprietários múltiplos no imóvel
   (decisão de produto — `Imovel.proprietario` é FK única, `nome` é texto
   livre). **Fase 1 ✅ concluída no R3 (PR #214, squash `e1274862`)** — e ela
   deixou estes débitos para cá: (a) reparar o dado **já corrompido** em
   produção (nomes compostos sobrescritos por lançamentos; levantamento +
   script de correção — issue **#215**, item 6 acima), (b) lançamentos antigos ligados ao registro composto
   ainda exibem o nome composto no form/detalhe, (c) `lower()` não normaliza
   acento (`João` × `Joao` → `Pessoas` duplicado).
8. **#165** CRI obrigatório junto ao nº de M/T em todo o sistema *(M —
   maior do bloco; desenhar considerando #150 para minimizar retrabalho)*
9. **#271** 🐛 UX (relato de usuário 09/10): regressão no autocomplete
   ("memória") dos campos **Forma e Título** do bloco Transmissão —
   `890fded7` (squash do PR #158, commit autoral `f15612b0`, fix #157,
   01/09) adicionou `autocomplete="off"` e
   suprimiu o histórico do navegador; o `<datalist>` fixo de 7 opções
   também deixa de abrir em vários navegadores com esse atributo.
   Correção mínima: remover o `autocomplete="off"`; ideal: datalist
   dinâmico por frequência de `Lancamento.forma` (mesmo padrão do
   autocomplete de cartório, `sugestoes=true`). Critérios de aceite e
   causa raiz no corpo da issue. **Enfileirada 09/10 (Hiure).**
10. **#270** feat(lançamento): ocultar campos de origem por padrão em
    **registro/averbação** — origem obrigatória só no início de matrícula.
    Ajuste de usabilidade do formulário de lançamento, mesma área do #271.
    **Enfileirada 14/10 (Hiure).**
11. **#297** 🐛 UX (relato 19/10): página de documento importado esconde o
    botão **📎 Anexar Arquivo** — `{% if not is_importado %}` em
    `templates/dominial/documento_detalhado.html:251`. Correção mínima:
    exibir o botão e redirecionar o upload para o documento do **imóvel de
    origem**, reaproveitando o padrão de `novo_lancamento`
    (`lancamento_views.py:438-453`). O arquivo é gravado uma única vez no
    `DocumentoDigital` do documento original e fica visível em todas as
    cadeias que o exibem. Preservar a segregação do #132 (documento de outro
    usuário/TIS continua 404). **Enfileirada 19/10 (Hiure).**

## R5 — Constraint de identidade + fantasmas fase final (~0,5–1 semana)

1. **#113** constraint de identidade de documento + relatório de cartórios
   suspeitos *(usa saída do #110/R3)*
2. **#135** cartório 3574 (Tabelionato de Prado) fase 2 *(depende #113)*
3. **#419** identidade documental global — reaproveitamento no cadastro da
   matrícula atual + guarda de exclusão de documento referenciado.
   **PR A concluído** (PR #429, squash `36ed7903`, 11/12/2026).
   Restam: **PR B** (centralizar a criação nas demais rotas: card, origem,
   árvore, documento manual, OCR/migração), **PR C** (UX restante, incluindo
   #330 — referência cross-TI visível como "restrita") e **PR D** (constraint
   global + migration, após saneamento do homolog, que tem 6 grupos
   duplicados; produção está com 0). Issue permanece aberta.

## R6 — Multi-cadeia + navegação (~1 semana)

1. **#155** detectar doc compartilhado via `lancamento.documento_origem`
2. **#175** retornar à cadeia de trabalho ao voltar da árvore
3. **#176** botão retornar à relação de imóveis da TI *(depende #175)*

## R7 — Decisões de negócio cartórios (🚦 GATEADO pelo cliente)

> Só entra em execução se o gate disparado no R4 foi respondido.
> Enquanto isso, avançar R8 no lugar.

1. **#150** delimitar CRI vs cartório de transmissão no banco — *a issue é
   de **PLANEJAMENTO**: entrega "um plano de delimitação (documento de
   decisão + migrations), NÃO a implementação" (corpo da #150). Maior
   migração do plano, toca todas as FKs de cartório; design Opus 5 antes
   (spike 1–2 dias no início). A implementação da migração só é autorizada
   após o plano aprovado (luandro/Hiure) e entra como issues filhas —
   revisar o cronograma na ocasião (revisão Codex 24/09)*
2. **#151** avisar/exigir arquivamento quando origem referencia imóvel ativo

## R8 — Débitos técnicos + certificação fundiária (~1–1,5 semana)

1. **#105** `_processar_campos_inicio_matricula` indexa por posição
2. **#116** fixtures usam `Imovel.sncr` removido *(destrava suite de testes
   — fazer cedo se alguma sprint depender de testes)*
3. **#139** renomear 'transação' → 'transmissão' em todo o sistema
4. **#123** campos de certificação fundiária (SNCR, CCIR, CNIR, CIB, SIGEF,
   SNCI, CAR)
5. **#196** XSS: autocompletes montam innerHTML sem escape *(novo 12/09,
   apontado na revisão do #195; pré-existente)*
6. **#197** monitoramento de disco + prune Docker no test server *(novo
   12/09, incidente real — deploys falharam silenciosamente)*
7. **#198** ManifestStaticFilesStorage: cache immutable sem hash obriga
   hard refresh a cada deploy *(novo 12/09)*
8. **#199** notificação Telegram de deploy falhado *(novo 12/09; #197+#199
   juntos fecham o ciclo do incidente de 12/09 — candidatos a fast-track
   se o time quiser)*
9. **#234** 🔒 Segurança: `verificar_cartorios_estado`/`importar_cartorios_estado`
   sem autenticação (qualquer anônimo dispara importação em massa + serviço
   externo) + criação automática de cartório por nome sem sanitização.
   Achado nos reviews do PR #233 (#227). **Único item de segurança da fila
   — candidato a fast-track junto do #196 (XSS)** se o time quiser antecipar.
10. **#235** JS: listener de clique órfão pós-clone fecha dropdown do
    autocomplete (fix de 1 linha) + XSS em `imovel_form.js` — casa com o
    #196 (mesmo arquivo/domínio: innerHTML sem escape).
11. **#243** test(#241): cobrir rollback de falha TARDIA (adquirentes) em
    `criar_lancamento_completo` + mensagem do `importar_duplicata`
    (P2 do Greptile/GLM no PR #242). Fazer junto do #249 (mesma área).
12. **#249** 🐛 mensagem de erro real é descartada quando criação falha
    após importação (`duplicata_views.py:92` mostra aviso genérico).
    Achado na revisão de release do bundle v1.0.12; pré-existente.

## R9 — Segregação por usuário (a maior feature, ~2 semanas) — ✅ CONCLUÍDO 13/10/2026 (v1.1.0 em produção)

> **Reordenação 30/09/2026:** R9 vira o próximo bloco de execução (antes de
> R4–R8, que deslizam na sequência). Meta: mergear o #132 no develop e
> lançar **tag v1.1.0** (GATE-LUANDRO segue obrigatório para a tag).
> Decisão do Hiure no grupo Transistir_CadDomDev em 30/09 ("vamos trabalhar
> em uma nova versão do sistema e ir para uma tag v1.1.0 que vai ser
> resolvendo o PR https://github.com/transistir/CadeiaDominial/pull/133...
> chame o opus para fazer uma revisão de compatibilidade com o develop
> atual"). Aprovação da fila C1–C9 pelo Hiure em 01/10 ("Ok seguir").
>
> **EXCEÇÃO DE FILA R3/R3.5 (decorrente da reordenação aprovada pelo Hiure
> em 30/09 — a proposta partiu dele):** R3 e R3.5 ficam **PAUSADOS** até
> a release v1.1.0 (R9 antecipado). Itens abertos (#230/2b, #219, #212,
> #114, #141, #149, #110, #223, #206, e os incorporados em 02/10 — #232,
> #238, #240, #248, housekeeping R1) não bloqueiam o R9.
> P1 de produção do R3 (#230, #223) podem furar a fila **caso a caso, com
> aprovação explícita do Hiure registrada aqui**. Mesma lógica da EXCEÇÃO
> #215 (não segurar blocos por pendência externa).
> **ATUALIZAÇÃO 02/10 (decisão do Hiure): a pausa virou GELADEIRA
> INDEFINIDA** — R3 e R3.5 não retomam automaticamente após a v1.1.0;
> destravam só pelos critérios da seção R3 (dump fresco + revalidação
> item a item + reordenação aprovada). A fila pós-v1.1.0 passa a ser
> R4 → R5 → R6 → R7 (gateado) → R8 → R10 (plano estratégico, D1).
> *(Desvio registrado em 16/10: antes do R4 executa a **trilha F3** — Fase 3 do
> contrato FUNAPE, outro contrato; ver seção F3 e a decisão de fila de 16/10.)*

1. **#132** multi-tenancy leve: cada usuário vê só seus imóveis
   - **PR zumbi #133 AVALIADO (30/09)**: revisão de compatibilidade do
     Opus 5.5 contra o develop atual (62 commits / v1.0.9→v1.0.12 desde o
     merge-base 0d95b54f). Veredito: **reaproveitar via merge develop →
     branch de integração** (rebase e reimplementação rejeitados).
     Relatório completo: o original `/tmp/pr133-opus-review.md` foi perdido
     na limpeza do /tmp; os achados estão consolidados no contrato
     executável, versionado em `docs/produto-3/contratos/c3-c9-contrato-v110.md`
     (mesma branch deste roadmap; cópia de trabalho em
     `.hermes/plans/c3-c9-contrato.md` no worktree de integração) e serão
     resumidos no PR #133.
   - Achados que viram escopo de trabalho obrigatório:
     - **15 arquivos em conflito** (6 mecânicos, 9 com decisão de negócio);
       pior caso: `lancamento_criacao_service.py` e
       `lancamento_origem_service.py` (develop reescreveu ambos).
     - **8 vazamentos silenciosos (S1–S8)**: código NOVO do develop pós
       merge-base que o `for_user` do PR não cobre, em regiões
       auto-mergeadas — S5/S6 CRÍTICOS (escrita cross-tenant via #152 e
       vínculo de documento de outra TI via #144/#229), S1 alto (XLS por TI
       #179 sem escopo). Mitigação: commits S1–S8 em TDD + testes T1–T9 +
       inventário de rotas (T8).
     - **Migrations sem colisão** (0057→0061 em linha reta após 0056), mas
       **0058 e 0060 irreversíveis** → `pg_dump` obrigatório antes do
       migrate; runbook de go-live: não-superusers ficam trancados até ter
       TI atribuída; grupos preexistentes viram "equipe" (auditar antes).
     - Armadilha nginx: o `403 /media/documentos_digitais/` do develop
       precisa SAIR (o `internal` + X-Accel-Redirect do PR substitui) senão
       download de documento quebra.
   - Esforço estimado (Opus): **~35–50h de agente** — Fases 1–6 no plano
     do relatório.
   - A issue é de **levantamento e planejamento**: entrega o "plano de
     comportamento esperado", que deve ser **aprovado por luandro antes de
     abrir issues filhas de implementação** (corpo da #132, checklist).
     **Com a reordenação 30/09, o plano efetivo é o relatório de
     compatibilidade do PR #133** (estratégia (a) + Fases 1–6 + D1–D6).
   - **GATE-PRODUTO — evento (1) kickoff: decisões D1–D6 TOMADAS pelo
     Hiure em 30/09/2026** (grupo Transistir_CadDomDev):
     - **D1 — Granularidade de acesso = TI inteira.** Se o usuário tem
       acesso a um imóvel, tem acesso a todos da mesma TI. O `for_user` do
       PR já implementa isso (`terra_indigena_id__in=tis_atribuidas_ids`).
       *(Implementação derivada — recomendação Opus, não decisão literal do
       owner: o caso residual, cadeia cruzando para outra TI, é tratado
       como "origem restrita" sem expor dados.)*
     - **D2 — Acesso ao documento ⇒ pode editar/excluir** o lançamento
       vinculado (inclusive documento compartilhado, #152/S6).
       **Definição operacional (resolve ambiguidade apontada pelo Opus):**
       "acesso ao documento" = documento visível via `documentos_for_user(user)`
       (o imóvel dono do documento está em TI atribuída ao usuário); caso
       contrário → 404. O teste de autorização é por DOCUMENTO, não por
       "dono do imóvel". **S6 mantém teste TDD de negação cross-TI**
       (usuário sem acesso NÃO edita/exclui).
     - **D3 — `buscar_m_anterior` (#167/S2):** se o documento existe em
       outra TI, informar "existe em outra TI" e orientar pedir acesso ao
       admin — SEM doc_id, matrícula ou nome do imóvel de outra TI.
     - **D4 — Só superuser edita cartório** (#210/S7): remoção/sincronização
       de cartório vira operação exclusiva de superuser. *(Implementação
       derivada — recomendação Opus: gatear no form e no admin de imóvel.)*
     - **D5 — XLS por TI (#179/S1): TI inteira.** Exportação exige a TI
       atribuída. *(Implementação derivada — recomendação Opus: sem
       atribuição, 404.)*
     - **D6 — Go-live com atribuição FINA por TI** antes de abrir o
       sistema: sem equipe global provisória; runbook deve atribuir todas
       as TIs aos usuários/equipes ANTES do deploy (não-superuser sem TI
       atribuída fica trancado).
   - **GATE-PRODUTO — evento (2) aprovação do plano: CONCLUÍDO em
     01/10/2026.** Plano aprovado pelo **Hiure** no grupo
     Transistir_CadDomDev ("Ok seguir", após status com a fila
     C1–C9). Mapeamento do plano efetivo (contrato executável do Opus,
     versionado em `docs/produto-3/contratos/c3-c9-contrato-v110.md`):
     Fases 1–2 do relatório = **C1** (merge `6306fcca`) · arquitetura de
     escopo = **C2** (`b4163140`) + hotfixes **C2a/C2b** (achados A1/A2 da
     revisão do contrato) · D1 leitura = **C3** · D1 escrita = **C4** ·
     D2/#152 = **C5** · D3/#167 = **C6** · D4/#210 = **C7** · D5/S1/#179 =
     **C8** · S8+badge = **C9** · Fase 4 = adaptação de fixtures dos testes
     do develop · Fase 5 = reviews (Opus + kiro-cli gpt-5.6-sol substituindo
     Codex + agy) · Fase 6 = release. **Compatibilidade da Fase 5 com o gate
     do AGENTS.md (Greptile P1, PR #250):** o gate de 3 modelos do AGENTS.md
     exige Codex como revisor de runtime/sandbox; na Fase 5 o Codex está
     INDISPONÍVEL (usage limit semanal 100% até 03/10) e o Hiure autorizou
     explicitamente os substitutos em 01/10 ("utilize o kiro-cli e agy como
     modelos auxiliares na falta do codex" — registrado em harness-state.yaml,
     bloco `auxiliary:`). Regra efetiva da Fase 5: Opus APPROVE obrigatório +
     kiro-cli gpt-5.6-sol e agy no papel do Codex; **se o Codex voltar a ter
     cota antes do fim da Fase 5, ele reassume o papel** (os auxiliares não o
     aposentam). O pre-merge gate do AGENTS.md permanece: nenhum merge sem
     autorização humana explícita, com ou sem os 3 APPROVEs. Registro de delegação (Hiure, 01/10):
     pendências de push passam pelo Jev — push+PR automáticos se
     quality≥3.5 ∧ readiness≥0.6 ∧ gov-conflict≤0.3; merge/tag seguem
     humanos.
     *Origem das duas últimas linhas (review Opus 01/10, notas 3–4): ambas
     são decisões literais do Hiure em 01/10 no grupo Transistir_CadDomDev
     — reforço de harnesses ("utilize o kiro-cli e agy como modelos
     auxiliares na falta do codex") e delegação do push ("o que estiver
     pendende de ok passe pelo jev antes" + "sim quando o jev aprovar").
     Registradas também em `~/.hermes/harness-state.yaml` (bloco
     `auxiliary:` e `push_delegation`), que é a fonte de verdade de rotas.*
   - Release: ao fim dos commits C1–C9 + Fase 4 + Fase 5 + validação no
     test server (incl. T9: migrar 0056→0061 sobre dump de produção), PR
     develop → main + tag **v1.1.0** com GATE-LUANDRO.
   - **Status 13/10/2026 — BLOCO CONCLUÍDO:** a v1.1.0 está **em produção**
     (PR #133 mergeado, tag `v1.1.0`, deploy de produção success em
     13/10 20:42 UTC; **#132 fechada na tag**). Os testes do gate estreito
     terminaram em 08/10 (PR #268) e o GATE-LUANDRO foi autorizado pelo
     Hiure em 13/10. Nada do R10 entrou no escopo da tag (escopo
     congelado) — **o R9 está encerrado**; pela decisão de fila de 16/10
     (ver seção **F3**), a fila segue primeiro para a **trilha F3** (Fase 3 do
     contrato FUNAPE — I-3 → I-8, em execução) e, encerrado esse bloco, para o
     **R4** (plano estratégico D1). *(Status anterior, 02/10: testes ainda em andamento,
     bloco aberto — superado por esta atualização.)*

## R10 — Novas funcionalidades de fim de cadeia + UX (pedido Hiure 02/10/2026) — pós-v1.1.0

> Bloco criado em 02/10/2026 com 4 funcionalidades novas pedidas pelo Hiure
> no grupo Transistir_CadDomDev. **Não entra na v1.1.0** (escopo da tag
> congelado, testes em andamento). Ordem sugerida: #252 → #251 (o export
> consome o texto livre do "Outra") → #253 → #254; #253 depende do #232
> (R3) para não propagar falso-negativo do filtro CRI. Todas são P/M,
> mesmo domínio de código (fim de cadeia / autocomplete / badge da lista).
> **Plano estratégico 02/10 (pedido do Hiure) — DECIDIDO:** a fila
> pós-v1.1.0 é **R4 → R5 → R6 → R7 (se o gate abrir) → R8 → R10**
> (decisão D1 do Hiure em 02/10: "pode ser primeiro do R4 ao R8"). O R10
> portanto executa por ÚLTIMO entre os blocos planejados; a ordem interna
> daqui (#252 → #251 → #253; #254 independente) segue valendo. Detalhes
> (waves, releases sugeridas, riscos): `docs/produto-3/PLANO_ESTRATEGICO_POS_V110.md`.

1. **#252** feat(fim-cadeia): opção "Outra" com texto livre na lista de
   Estados do destacamento do patrimônio público — casos que não são
   nenhum estado nem as opções cadastradas (coroa etc.). O campo
   `sigla_patrimonio_publico` já aceita texto livre; falta a opção fixa
   no select + validação + reexibição. *(Fazer antes do #251.)*
2. **#251** feat(export): incluir fim de cadeia como elemento da cadeia
   nas exportações (PDF/XLS) — hoje `get_cadeia_completa` pula os nós
   sintéticos `is_fim_cadeia` (issue #146) e eles nunca saem nos exports.
   *(Consome o texto livre do #252. O TDD do #251 cobre
   `get_cadeia_completa` — o #240, que é da mesma área, segue NA
   GELADEIRA do R3 e não entra aqui sem exceção aprovada — ver R3 item 14.)*
3. **#253** feat(lançamento): campo Cartório da transmissão — excluir CRI
   das sugestões/busca (na prática nunca é CRI, só tabelionato etc.) e
   sugerir os últimos cartórios usados nesse campo (histórico, como o
   campo de origem já faz). *(Depende do #232/R3 — falso-negativo de
   `q_nome_cri()` viraria falso-positivo aqui; não regressar o #227 nos
   campos de origem.)*
4. **#254** feat(ui): badge "Parcialmente sem Origem" na lista de imóveis
   — origens mistas (`sem_origem` + `origem_lidima` coexistindo na árvore
   do imóvel). Hoje `StatusCadeiaService` (#174) exibe a pior classificação
   ("Sem Origem") no caso misto. *(Estender #174 sem mudar os badges
   existentes; respeitar escopo por usuário do #132.)*

## R11 — Fila final (pós-R10) — enfileirado 21/11/2026

> Bloco criado a pedido do Hiure em 21/11/2026 para receber o que entra
> **depois do R10**. Não reordena R4–R10 nem a trilha F3.

1. **#375** fix(ui): lista de imóveis da TI — matrícula com cartório e ordem
   pela última alteração da cadeia. A coluna Matrícula de `tis_detail` mostra
   só o número (sem o cartório) e a ordenação atual não reflete edição: usa
   `DateField` (empata no mesmo dia), não tem timestamp de atualização em
   `Documento`/`Lancamento` e usa `Coalesce` em vez de `Greatest`, ignorando
   lançamento quando existe documento. Solução envolve migração
   (`atualizado_em` nos dois models) + service de ordenação — **não é tarefa
   pequena**. Tentativa inicial de 21/11 está parada e preservada na branch
   `fix/375-lista-imoveis-cartorio-ordem` (commit `7b415c88`, sem push); o
   estado completo e os pendentes estão no comentário da issue #375.

## F3 — Fase 3 (contrato FUNAPE, prazo 31/10/2026): IA/OCR e importação assistida — 🟢 I-14 FECHADO; rodada F3.1 aberta (21/11/2026)

> **Auditoria de 21/11/2026 (Hiure pediu conferência antes da rodada nova):**
> as 9 issues com entrega já em develop (#258, #259, #260, #261, #262, #263,
> #300, #307, #315) foram **fechadas** com o PR de origem; **I-7 (#264)** e
> **I-12 (#331)** foram **canceladas** pelo dono (*not planned*). O que sobra do
> contrato FUNAPE é **I-8 (#265)** (regressão/smoke) e o aceite manual
> **I-11e (#325)**. A rodada nova está em **F3.1 (#370–#373)**, ao fim desta
> seção.

> **Outro contrato** (FUNAPE/Umbelino), registrado aqui para a fila não ficar
> ambígua; **não** disputa posição com R1–R10 e **não** reordena o Produto 3
> (FADESP 019/2026), cuja sequência aprovada segue R4 → R5 → R6 → R7 → R8 → R10.
> Escopo oficial do Produto 3/FADESP conforme
> `docs/produto-3/LEVANTAMENTO_PRODUTO3_CONTRATO.md` § 4 ("Fase 3 — FUNAPE:
> outro contrato"). O plano geral da trilha (5 produtos, 5 etapas) é mantido no
> diretório de trabalho do contrato FUNAPE, **fora deste repositório** (não
> versionado aqui) — **prazo final 31/10/2026**; o acompanhamento dentro deste
> repo é pelas issues da série `fase3-ia-ocr` (#258–#265 + #307) e por esta seção.
> Entregues: **Produto 1** (arquitetura/UX + contrato OpenAPI + schema de
> extração, aceite 06/10/2026) e **Produto 2** (serviço OCR auto-hospedado em
> homologação — evidência de aceite na #277, 16/10/2026, `ocr-teste.transistir.com`).
> **Decisão de fila 16/10/2026 (Hiure, opção (a)):** terminar **I-3 → I-8** e
> só depois retomar o **R4**. Ao fechar o bloco, o R4 volta a ser o próximo
> bloco executável deste roadmap, **começando pela #334** (enfileirada em
> 16/11 — primeiro item do R4, antes dos demais).
>
> **Replanejamento da sprint — 29/10/2026 (Hiure, issue #307):** a ordem de
> execução passa a ser **I-9 (#307) → I-6 (#263) → I-7 (#264) → I-8 (#265)**.
> Motivo: o aceite do Produto 3 é o fluxo funcionando no servidor de testes
> (#290) e a UI atual não sustenta esse teste — sem mensagem de expectativa,
> progresso preso em "0 de N" e falha declarada após 15 s de instabilidade.
> A **#307 é correção de app, fora dos 5 produtos do contrato**, e entra como
> **I-9**; a numeração I-1…I-8 dos produtos FUNAPE não muda.
> **Risco de prazo registrado:** o contrato vence **31/10/2026** e o restante
> (I-9 + I-6 + I-7 + I-8) soma **2,5–4 dias de agente**. **Decisão do Hiure em
> 29/10: entregar I-9 + I-6 até 31/10 e deslizar I-7/I-8** para depois do
> prazo (com o escopo mínimo já anotado nos itens 8 e 9).
>
> **Replanejamento da sprint — 31/10/2026 (Hiure, issues #312 e #314):** o
> teste do bloco F3 no servidor de testes mostrou que o bloqueio não é a
> extração, é a **complexidade da revisão**. A ordem de execução passa a ser
> **I-10 (#314) → I-6 (#263) → I-7 (#264) → I-8 (#265)**.
> O **I-9 (#307)** fica **absorvido**: card/polling entregues no #309; o
> restante (fluxo de um clique, obrigatório não descartável, pendência em
> linguagem de negócio, seletor de cartório nunca vazio) é o **I-10**.
> Decisão registrada nesta seção, como exige a regra de fila do topo.
>
> **Replanejamento — 09/11/2026 (Hiure, teste real no M237):** o I-6 foi
> mergeado (#310, squash `e4f77a4c`), mas o fluxo entregue **não é o que o
> cliente espera**. Hoje a entrega é uma **grade de revisão de campos**; o
> cliente quer o **formulário real de lançamento, um por ato, pré-preenchido**.
> Nasce o bloco **I-11 (#321–#325)**, que roda **antes do I-7/I-8**. Ordem:
> **I-10 → I-6 ✅ → I-11 → I-7 → I-8**. Regras decididas pelo cliente em
> 09/11 (valem como requisito, não como sugestão):
> (a) **um formulário por ato**, empilhados, todos pré-preenchidos, cada um com
> seu "Confirmar" — com os blocos reais por tipo (registro, averbação, início
> de matrícula, transmissão, origem);
> (b) preenchimento em **ordem reversa**: do último parágrafo para o primeiro;
> (c) **lançamento sempre começa com `R` (registro) ou `Av` (averbação)** — o
> **primeiro parágrafo, e às vezes o segundo**, traz dados do imóvel e do
> **início de matrícula**, e isso **varia por documento**;
> (d) `M` **não é lançamento**: é o número da matrícula (referência de origem);
> "R: 1-237" → tipo Registro, número **1**;
> (e) parágrafo sem `R`/`Av` vai para **"não reconhecidos"**, tratado no fim;
> (f) **livro/folha da transmissão** (do ato) e **livro/folha da origem** (onde
> a escritura foi lavrada, no cabeçalho da matrícula) são conceitos distintos —
> o modelo já tem as quatro colunas, **sem migration**; o contrato do OCR só
> tem os da origem, então os da transmissão exigem **v1.2** no `ocr-service`;
> (g) o livro/folha da origem do **próximo** documento só é conhecido ao
> analisar os documentos que originaram o atual — fica **pendência explícita**,
> nunca valor inventado;
> (h) o backend transacional do I-6 é **reusado**; muda a tela/fluxo, não a
> gravação.
> **Bloqueadores do bloco:** #311 (app envia schema v1 e o serviço exige v1.1
> → 422, extração vazia) e #315 (seletor de cartório nunca vazio). #320 (job
> preso em `revisado` após falha de importação) entra junto, senão o fluxo trava
> sem saída.

**Estado real do bloco (verificado 29/10/2026 em `origin/develop`):** I-1
(#274), I-2 (#275/#276), I-3 (#279), I-4 (#288) e I-5 (#291) estão mergeados;
também em develop os fixes #280 (#286), #299 (#302), #282 (#303), #304 PR1
(#305) e #300 (#306). As issues #258–#262 seguem **abertas de propósito** —
fecham na validação do bloco, não no merge.

1. **I-1 ✅** #258 — app `ia_ocr` (models `OcrJob`/`PaginaOcr`/`ExtracaoSugerida`/
   `CampoSugerido`, máquina de estados, fila Postgres `SKIP LOCKED`).
   PR #274 mergeado 15/10 (squash `b5ef5eaf`).
2. **I-2 ✅** #259 — cliente HTTP do serviço OCR + worker da fila (backend
   real, atalho de texto embutido, reprocessamento). PRs #275 (squash
   `9538da46`) e #276 (`e8ba4f19`, compose com o serviço
   `cadeia_dominial_ocr_worker`), mergeados 15–16/10.
3. **I-3 ✅** #260 — UI passo 1: card "Extrair texto com IA" na página
   `upload-digital` + status do job (badge/polling), ações por estado
   (reprocessar / revisar texto) e 1 job ativo por `DocumentoDigital`.
   **PR #279 mergeado 19/10** (squash `1b865f8b`); os 2 P3 da review fechados
   no PR #285 (`dc96e432`).
4. **I-4 ✅** #261 — UI passo 2: tela de confirmação do texto OCR (PDF × texto
   editável, diff, confirmação por página com auditoria). **PR #288 mergeado
   19/10** (squash `e33cf95a`); CTA evidente e remoção do PDF embutido no PR
   #302 (`39b4bca3`, #299). **Ressalva de fluxo (#290):** o aceite do Produto 3
   **não** passa pela confirmação manual do texto — o usuário revisa os campos
   já estruturados (I-5); a tela da I-4 fica como caminho de correção manual.
5. **I-5 ✅** #262 — extração estruturada por schema + tela de revisão de campos
   (lançamento pré-preenchido, evidência clicável, confiança) — Produto 3 do
   contrato FUNAPE. **PR #291 mergeado 19/10** (squash `127daf2c`); contrato
   A3 v1.1 integrado no PR #305 (`8743eee4`, #304 PR1) e `job_id` próprio do
   ocrcadeia aceito no PR #306 (`a0fce77f`, #300). Débitos de review no #296.
6. **I-9 ✅ parcial** #307 — UX/robustez do OCR no teste ponta a ponta:
   card com expectativa, progresso e polling resiliente **entregues no #309**;
   o restante do escopo foi reescrito como **I-10 (#314)** em 31/10.
   (a) mensagem de expectativa + tempo decorrido no card durante `processando`
   (`templates/dominial/upload_documento_digital.html`,
   `static/dominial/js/ocr_card.js`);
   (b) com `pages_done == 0` e `processando`, mostrar "processando… (Xs)" em vez
   de "0 de N" (dependência externa: `transistir/ocr-service#29`);
   (c) polling com backoff 3 s → 5 s → 10 s e "reconectando…"; falha só com
   resposta explícita do backend (aposenta `MAX_FALHAS_SEGUIDAS = 5`);
   (d) worker no test server: **verificado 29/10** — container
   `cadeia_dominial_ocr_worker` up há 2 dias, `OCR_BACKEND=OcrServiceBackend`,
   `OCR_SERVICE_URL=https://ocr-teste.transistir.com`,
   `OCR_QUEUE_INTERVAL_SECONDS=30`; banco de teste com 3 jobs `concluido`
   (19/10) + 1 `extraido` (27/10), nenhum `pendente`/`erro`. Expor no
   healthcheck fica **opcional**.
   Estimativa ~0,5 dia; teste em Node (`ia_ocr/tests/js/ocr_card.test.js`).
6b. **I-10 🆕 P0 — PRÓXIMO** #314 — revisão em **um clique**: formulário
   pré-preenchido primeiro, revisão de texto opcional (correção de app, fora
   dos 5 produtos do contrato). Escopo decidido pelo Hiure em 31/10, no teste
   real:
   (a) extração automática ao concluir o OCR — sem clique em "extrair campos"
   e sem passar pela confirmação de texto;
   (b) a revisão abre no formulário pré-preenchido (documento/partes/área) e
   "Revisar texto do OCR" vira ação secundária;
   (c) **campo obrigatório não se descarta** (`tipo`, `data`, `cartorio`) —
   vira ação explícita ("informar cartório"), nunca card descartado bloqueando;
   (d) pendência em linguagem de negócio, não `/document/cartorio —
   obrigatorio_ausente`;
   (e) seletor de cartório **nunca vazio** e pré-seleção quando há 1
   correspondência no cadastro (#315; defesa em profundidade ao
   `ocr-service#37`);
   (f) saída única "Concluir revisão" (e "Confirmar e importar" quando a I-6
   existir).
   Depende de `ocr-service#37` para o caso real do teste (cartório não
   extraído), mas o desenho não pode depender dele.
6c. **I-11 ✅ a–c, I-11d em revisão** — #321 (a: formulários por ato em ordem
   reversa), #322 (b: parser de cabeçalho/R-Av e bucket de não reconhecidos),
   #323 (c: contrato v1.2 com livro/folha/data da transmissão no ato; PR #338)
   e **#324 (d: origem do ato + vínculo com o documento de origem)** — branch
   em rodada final de review no fechamento desta entrada. #328 (formulário
   como fonte de verdade; remove `valor_transacao`/`detalhes`) já em develop.
   O contrato v1.2 do lado do app entrou no PR #340 (#339).
6d. **I-14 ✅ FECHADO 21/11/2026 — #364 + #366 + #368** #341 — **revisão dentro do
   formulário de lançamento**: um ato por aba na sidebar (padrão
   `js-lancamento-resumo`), campos na ordem e com os rótulos do formulário,
   **gravação só no "Salvar lançamento" daquele ato** (`criar_lancamento_completo`,
   mesmo caminho do fluxo manual), estado por aba derivado de `ImportacaoIA`
   (sem migration). Abrir/navegar **não escreve nada**. A tela de cards
   (`/campos/`) e o POST de importação em lote são aposentados. Evidência por
   campo migra para o formulário. Fecha o **#271** (Forma/Título com
   vocabulário canônico + sugestões).
   **Decisão do dono, 17/11/2026:** "a tela de cards some, os dados vão para o
   form e serão revisados lá; só serão salvos no banco depois que o usuário
   confirmar cada form de lançamento."
   **Estado em 20/11/2026:** PR **#364** (squash `6c3ead27`) entregou o
   formulário de revisão por ato — critérios 1–7 do #341, bloqueios por ato,
   vínculo de `documento_origem` sem criar documento e duplicata com import
   atômico. PR **#366** (squash `3e18f46a`) aposentou a tela de cards e o
   importar em lote: `/campos/` virou redirect para a revisão,
   `revisao_campos.html`, `ocr_revisao.js` e `views/decisoes.py` foram
   removidos, e `/ocr/revisar/<...>/` passou a ser a entrada única. Junto veio
   a decisão do dono de 20/11: **concluir sem atos não exige cabeçalho
   revisado**, porque nesse caminho nada é gravado em `Documento`/`Lancamento`;
   a revisão do cabeçalho vale para o caminho com atos. Revisado por Opus,
   Codex xhigh (2 MUST-FIX fechados) e Greptile 5/5; 996 testes em `ia_ocr`.
   **Próximo passo do I-14:** #271 (vocabulário canônico Forma/Título com
   sugestões no formulário), em PR próprio.
   **Fechamento em 21/11/2026:** PR **#368** (squash `9f038467`) devolveu as
   sugestões de Forma/Título por frequência real de uso — `forma_autocomplete`
   com escopo por `Imovel.objects.for_user`, datalist dinâmico em
   `forma_sugestoes.js` (sem `innerHTML`), fim do `autocomplete="off"` e do
   datalist fixo. Codex xhigh sem MUST-FIX (2 P2 fechados) + Greptile 5/5;
   `dominial.tests` 1175 com a mesma lista de falhas de ambiente. **Com isso o
   I-14 fecha e a F3 está concluída.** Próximo da fila: **#334** (R4 item 0).
6e. **I-12 🔁 reescopado** #331 — deixa de ser "prévia para conferir" e passa
   a **"exportar o que foi importado"** (CSV/XLSX a partir do que já está no
   banco), depois do I-14.
6f. **I-13 ✅ absorvido** #332 — pendência bloqueante × informativa vira regra
   do I-14: o que é obrigatório impede o salvar **daquele ato**; os demais atos
   seguem.
7. **I-6 ✅** #263 — importação assistida: gravação transacional de
   Lançamento/Pessoas com prevenção de duplicidade e vínculo ao PDF — Produto 4.
   **PR #310 mergeado em `develop` em 09/11** (squash `e4f77a4c`), depois de
   8 rodadas de review: `pg_advisory_xact_lock` para cartório e CPF em ordem
   global (ABBA fechado), recuperação de corrida de CPF (`IntegrityError` e
   `full_clean`), duplicidade comparando o número normalizado dos dois lados e
   replay em ordem numérica. Revisado por Opus (sem P0/P1), Codex xhigh e
   Greptile 5/5; 780 testes verdes em SQLite e em Postgres real.
   **Absorve o item 1 do #296** (limites contextuais: RG → `Pessoas.rg` 20,
   CPF → 11, cartório → `Cartorios.nome` 200).
7b. **I-11 🆕 P0 — EM EXECUÇÃO** #321–#325 + #328 — formulários de lançamento
   por ato (substitui a grade de revisão como caminho principal).
   **Ordem aprovada pelo Hiure em 16/11/2026:** **I-10 (#314) → I-11b
   (#322 + #328) → I-11c (#323) → I-11d (#324) → I-11e (#325)**, com I-12
   (#331) e I-13 (#332) depois do bloco. Motivo: o dono classificou o fluxo
   atual como complexo demais no teste de 31/10, e #323 depende de negociação
   externa (`ocr-service` v1.2).
   - **I-11a (#321)** UI: um formulário por ato, pré-preenchido, empilhados, em
     ordem reversa, confirmação por ato pelo backend do I-6, progresso retomável;
   - **I-11b (#322)** parser: cabeçalho (1º, às vezes 2º parágrafo) → início de
     matrícula; `R`/`Av` → lançamento; `M` é matrícula; bucket "não reconhecidos".
     **PR #327 aberto** (branch `feat/issue-322-rotulos`): rodadas 9 e 10
     fecharam o P1 da migration 0009 (backfill de `escolha_explicita` para
     `aceito`/`importado` **e** revisão já finalizada), o tipo limpo (`'limpo'`)
     e a paridade do tipo exibido no card com a importação. Opus 5 **APROVA**
     no head `c4e73d88`; segundo assento frontier na rodada 10 foi
     `gpt-5.6-sol` via kiro-cli (Codex em limite de conta), sem P0/P1/P2;
     983 testes, 1 falha de ambiente, zero regressões novas;
   - **I-11c (#323)** contrato OCR v1.2: livro/folha/data da **transmissão** no
     ato (hoje só existem na origem) — depende do `ocr-service`;
   - **I-11d (#324)** origem do ato preenchida + criação/vínculo do documento de
     origem, com livro/folha da origem como pendência explícita quando ausente;
   - **I-11e (#325)** aceite no M237 + regressão dos fluxos existentes. Item 4
     do roteiro ajustado em 16/11: `valor` saiu da conferência (campo não existe
     no formulário de lançamento; #327/#328);
   - **I-11f (#328)** regra "o formulário de lançamento é a fonte de verdade":
     campo fora do formulário não vira card nem é importado; select no
     formulário = select na revisão; campo novo no schema exige destino no
     formulário.
   Bloqueadores: #311 (schema v1.1) e #315; #320 entra junto.
8. **I-7 ❌ CANCELADO (Hiure, 21/11/2026)** #264 — admin de acompanhamento dos
   processamentos + logs de auditoria mínimos (sem PII), exportáveis. **Não
   entra na rodada nova;** issue fechada como *not planned*. #282 já resolvido
   no PR #303.
9. **I-8 ⏭ PENDENTE (débito do contrato FUNAPE)** #265 — regressão dos fluxos
   existentes + smoke ponta a ponta com stubs — núcleo do Produto 5
   (testes/documentação/entrega). Continua sem PR; não bloqueia a rodada nova
   do Produto 3.
10. **I-12 ❌ CANCELADA (Hiure, 21/11/2026)** #331 — o pedido original era a
    revisão **em formato de planilha**, já entregue como o formulário web por
    ato (I-14 / #364 + #366). O dono considerou o formato atual adequado e
    cancelou; issue fechada como *not planned*. Não há trabalho pendente.
11. **I-13 ✅ absorvido** #332 — separar pendência **bloqueante** de
    **informativa** virou regra do I-14: o obrigatório impede o salvar **daquele
    ato** e os demais atos seguem (#364/#366). Issue fechada.

### F3.1 — rodada nova decidida em 21/11/2026 (Hiure, após o teste do M237)

> Contexto: com o I-14 fechado, o formulário preenche direto. O dono pediu
> quatro correções/insumos para o preenchimento parar de depender de adivinhação
> da IA. Ordem proposta abaixo é a de execução.

1. **#370 — sidebar da revisão na ordem decrescente (último ato primeiro)** —
   `_revisao_sidebar.html` + `revisar.py`; navegação por `indice` não muda.
   Interpretação de "maior→menor" registrada na issue (posição do ato) para
   confirmação.
2. **#371 — início de matrícula não é reconhecido** — caso real do M237. Exige
   `job_id` + texto OCR anexados para virar fixture; regra do roadmap de 09/11
   (primeiro/segundo parágrafo trazem o início de matrícula, varia por
   documento) e `M` ≠ número do ato.
3. **#373 — área normalizada em hectares com 4 casas** — converter só com
   unidade explícita (ha, m²), persistir 4 casas, unificar `formatar_area`
   (2 casas) com `formatar_area_ha` (4 casas) e manter área zerada como "-"
   (decisão de 10/09).
4. **#372 — dicionário por campo extraído do banco de produção (read-only)** —
   cartório, tipo, forma, título, natureza, padrões de livro/folha/número e
   formatos de área; JSON versionado + management command genérico; **sem PII e
   sem acesso a produção em runtime**. É o insumo que faz #371 e #373 acertarem
   com o vocabulário real.

> **Pendências que continuam fora desta rodada:** I-8 (#265, regressão/smoke
> do FUNAPE — débito declarado) e o aceite manual I-11e (#325, roteiro no M237;
> o formulário já foi visto preenchendo em 21/11, falta o aceite formal).


> **Achados da validação do I-3 no ambiente dev (16/10/2026 — Hiure):**
> - **#280 (bug, afeta prod):** PDF com criptografia AES morre em `INVALID_PDF` porque
>   `cryptography` não está no `requirements.txt` (só `pypdf==6.16.2`). O serviço OCR
>   processa o mesmo arquivo (`status=succeeded`, 5 páginas) — quem barra é o pré-check
>   local do `leitor_pdf`. Versão compatível testada: `cryptography==44.0.3`
>   (a 50.x quebra o provider AES do pypdf, que continua caindo no fallback).
> - **#281 (produto):** anexar o PDF agora e extrair com IA depois — upload
>   independente do disparo, com retomada em outro momento.
> - **#282 (I-7 #264):** remover o PDF é bloqueado pelo `PROTECT` do `OcrJob`
>   ("possui processamento de OCR vinculado e não pode ser excluído") — exige política:
>   soft delete do job/arquivo ou bloqueio com caminho de suporte explícito.
> - **#283 (I-7 #264 / I-4 #261):** o estado do OCR só existe na página `upload-digital`;
>   `documento_detalhado` não mostra nada e não há retomada fora da tela.
>
> **Decisão de ambiente 16/10/2026 (Hiure):** o servidor **dev**
> (`dev.cadeiadominial.com.br`) é para **UI/UX** — sem worker de OCR durável; a validação
> ponta a ponta da fila/OCR acontece no **servidor de testes**. Consequência aceita: no dev
> o badge pode ficar em `pendente`. Serviço montado: `cd-test-260.service` (worktree
> `issue-260-ia-ocr-ui1`, porta 8020, banco `cd_test_201_db`, migração `ia_ocr.0004`
> aplicada), substituindo o `cd-test-210` (mergeado na v1.0.11).

> **Achados de 29/10/2026 (issue #307 — levantamento do serviço OCR):**
> - Backend de qualidade (PaddleOCR-VL-1.6 em GPU): documento real de 2 páginas
>   leva **84 s com worker quente** e **até ~12 min com worker frio**; o CPU
>   antigo fazia ~99 s nas mesmas 2 páginas. `OCR_JOB_TIMEOUT_SECONDS=3600`
>   (`env.example:43`) já cobre — o problema é **percepção**, não limite.
> - O serviço devolve **sempre `pages_done=0`** (`transistir/ocr-service#29`),
>   então a tela fica "0 de N páginas" por minutos sem sinal de avanço.
> - `static/dominial/js/ocr_card.js:9-10`: `INTERVALO_MS=3000` ×
>   `MAX_FALHAS_SEGUIDAS=5` → **15 s** de rede instável viram "falha" na tela,
>   mesmo com o job seguindo no servidor.
> - Worker no test server **está ativo** (ver I-9 item d) — não é a causa de
>   "fila eterna" neste ambiente; segue como checagem de pré-teste.

> **Débitos abertos da F3 (não bloqueiam I-9/I-6):** #296 itens 2–3 (reload de
> linhas novas; pendências recalculadas fora do lock), #294 (diff por palavras
> ainda cúbico), #295 (`jsonschema` no venv), #292/#293 (runner de testes no
> Python 3.13 / suíte legada), #289 (concorrência só em Postgres), #287 (except
> amplo no decrypt), #281 (extrair depois do upload), #283 (estado do OCR fora
> da `upload-digital`). **#290** é tracking do prazo do aceite — fechar na
> validação do bloco.

> **Pendência de housekeeping:** as issues **#258–#262 (I-1…I-5)** seguem
> ABERTAS apesar dos PRs mergeados — fechar **na validação do bloco**
> (padrão do #132, que fechou na tag), não no merge. Nada a fazer agora.

---

### F3.1 — OCR assistido (pós-reunião de 23/11/2026) — plano aprovado

> Arquitetura, decisões (Q1=b, Q2, Q3), inventário, fases e mapa de issues em
> **`docs/produto-3/ARQUITETURA_OCR_ASSISTIDO.md`**. É sub-trilha da F3 e
> **não** reordena R1–R10 (FADESP intacto).
>
> **Ordem aprovada pelo Hiure em 23/11/2026:** **#396** (parser de área, P0
> transversal) → observações documental × analítica (Q1=b) → vocabulário
> compartilhado (#372 + `ocr-service` #74) → base de exemplos semânticos
> (artefato privado) → recuperação contextual na extração → correção humana
> vira exemplo → correções O-M237 (`ocr-service` #83 → #85 → #87 → #86 → #84)
> → aceite #88. A **matriz documental da M237 (#395, Etapa 2)** fica depois da
> #396. Nenhuma implementação em paralelo nos dois repositórios.

## Gates de decisão

- **GATE-CLIENTE (#150 + #151):** disparar pergunta no início do R4.
  Sem resposta até o fim do R6 → R8 entra antes do R7.
  **Previsão 23/09:** com o acréscimo de trabalho em R3/R3.5, o disparo
  desloca para o início efetivo do R4 (~29/09–03/10). Atraso de resposta
  **não** bloqueia R3–R6 — bloqueia só o R7 (R8 entra no lugar, regra acima).
- **GATE-LUANDRO (release):** tag de produção só com autorização explícita.
- **GATE-PRODUTO (#132):** kickoff com luandro no início do R9. O gate tem
  **dois eventos distintos** (revisão Codex 24/09): (1) kickoff = decisões
  de produto para redigir o plano; (2) **aprovação do plano** = evento que
  autoriza abrir as issues filhas e iniciar a implementação. Sem o evento
  (2), a Semana 2 do R9 não começa (mesma lógica do #150 no R7).
  **Prática corrente (registrar 01/10):** na ausência do luandro, o
  **Hiure decide o gate** (mesmo arranjo do GATE-LUANDRO para releases);
  evento (1) = D1–D6 em 30/09; evento (2) = aprovação do plano C1–C9 em
  01/10 ("Ok seguir") — ambos na seção R9. Gate CONCLUÍDO para o v1.1.0.
- **EXCEÇÃO #215 (aprovada pelo Hiure em 23/09/2026):** o reparo dos dados
  de `Pessoas` (#215, R4 item 6) é gateado na validação do cliente, mas
  **NÃO bloqueia o fechamento do R4 nem o avanço para o R5**. Se o gate não
  abrir a tempo, o #215 escorrega para depois da fila sem segurar os blocos
  seguintes (mesmo tratamento do #202, que não segura o R4). (Justificativa:
  dados já corrompidos em produção, sem timestamps/histórico — parte pode
  ser irrecuperável automaticamente; não faz sentido travar R5+ por uma
  validação externa.) **Operacionalização do gate (revisão Codex 24/09;
  responsável definido pelo Hiure no PR #221):** concluído o inventário
  somente leitura (R1 item 7), o **Hiure** envia a lista de reparos da
  issue #215 ao cliente para validação **em até 1 sprint do término do
  inventário** e registra a data do pedido aqui; a pendência é revisitada
  no replanejamento de cada sprint até resposta.

## Dependências críticas

- R1 valida/fecha → libera a fila (evita acumular issues zumbis)
- #13 → #179 (mesma área, warmup)
- #110 (R3) → #113 (R5) → #135 (R5)
- #175 → #176 (dentro do R6)
- #165 (R4) desenhado junto a #150 (R7) para minimizar retrabalho
- #144 pode revelar dados que alimentam #110 — investigar cedo no R3 (logo
  após o #218)
- #219 (R3) × #206 (R3.5): a trava de auto-loop não pode bloquear
  homônimos de cartório diferente
- #215: inventário somente leitura (R1) → validação do cliente → reparo (R4)
- PR zumbi #136 → #110 (R3); PR zumbi #133 → #132 (R9)
- #202 F1–F3 (R3.5) ← PRD que distinga tabela × exportações
- #252 → #251 (R10: o export do fim de cadeia consome o texto livre do "Outra")
- #232 (R3) → #253 (R10): corrigir os falso-negativos de `q_nome_cri()`
  antes de usá-lo como exclusão no campo de transmissão
- #243 + #249 (R8) — mesma área (duplicata/criação atômica de lançamento)
- **#240 (R3) fica na GELADEIRA** — NÃO vai junto do #251 (R10) apesar da
  mesma área; o TDD do #251 cobre `get_cadeia_completa` (achado P2 do
  PR #256). Exceção só com aprovação registrada no R3 item 14.

## Cronograma (sprints ~1 semana; replanejar ao fim de cada uma)

> **Atualizado 11/09: R1+R2 entregues na semana 07–11/09 (1 semana de
> ganho). Fila adiantada em ~1 semana.**
>
> **Atualizado 23/09 (reordenação aprovada):** a semana 14–18/09 foi para o
> hotfix #201 + release v1.0.11; R3 ampliado (#218 → #144 → #219 → #212 +
> existentes), R3.5 reduzido a #206 (revalidação) com #202 congelado até o
> PRD (fora do cronograma), R4 com #215 gateado. A partir do R4 a fila
> desloca ~1 semana (GATE-CLIENTE: 21–25/09 → ~29/09–03/10).

> **Atualizado 30/09–01/10 (reordenação R9 antecipado — cronograma abaixo
> SUPERADO a partir da semana 28/09–02/10):** R9/v1.1.0 em execução desde
> 30/09 (~35–50h de agente; C1+C2 commitados em 01/10). R3/R3.5 PAUSADOS
> (ver EXCEÇÃO DE FILA na seção R9). R4–R8 deslizam para depois da v1.1.0;
> replanejar datas ao fim da release.
>
> **Atualizado 02/10 (ampliação da fila):** 4 novas funcionalidades
> (#251–#254) criam o bloco **R10**, executado depois da v1.1.0 (testes
> da release ainda em andamento — confirmação do Hiure em 02/10); 8
> issues órfãs de 29–30/09 incorporadas a R3 (#232, #238, #240, #248) e
> R8 (#234, #235, #243, #249). Estimativa do R10: ~1 sprint (4 itens
> P/M), a confirmar no replanejamento pós-release.
>
> **Atualizado 16/10 (trilha F3 em execução):** a sprint corrente é da
> **Fase 3 (FUNAPE — IA/OCR)** — seção **F3**: I-3 → I-8 (#260–#265), com o
> prazo do contrato em 31/10/2026. O **R4** (primeiro bloco executável do
> Produto 3/FADESP) começa **depois** do fechamento do bloco F3 (decisão do
> Hiure, 16/10, opção (a)); as datas do R4 em diante devem ser replanejadas
> nesse momento — R4 estimado em 1–1,5 sprint → **v1.2.0**.

> **Atualizado 29/10 (replanejamento da sprint F3 — issue #307):** a sprint
> corrente passa a ser **I-9 (#307) → I-6 (#263) → I-7 (#264) → I-8 (#265)**.
> O prazo do contrato (**31/10/2026**) fica em risco: o restante soma 2,5–4
> dias de agente. **Decisão do Hiure em 29/10: entregar I-9 + I-6 até 31/10 e
> deslizar I-7/I-8** (escopo mínimo anotado na seção F3). Nada muda no
> Produto 3: o **R4** continua sendo o próximo bloco depois de fechar a F3.

> **Atualizado 31/10 (replanejamento da sprint F3 — issue #314):** a sprint
> corrente passa a ser **I-10 (#314) → I-6 (#263) → I-7 (#264) → I-8 (#265)**.
> O I-9 (#307) fica parcialmente entregue (#309) e o restante absorvido pelo
> I-10, decidido pelo Hiure depois do teste real no servidor de testes — o
> gargalo é a revisão, não a extração. O bloco F3 não fecha no prazo do
> contrato (31/10); I-6 em diante escorrega.

> **Atualizado 16/11:** com I-10 (#314) e I-6 (#263) em develop, restam **I-7
> (#264) e I-8 (#265)** na trilha F3. Encerrado o bloco, o R4 começa pela
> **#334** (botão "Baixar certidões" — ZIP dos PDFs da cadeia), enfileirada em
> 16/11 pelo Hiure, e só depois seguem os itens 1–11 do R4.

```
Sem 07/09–11/09  R1 fechar ciclo (parcial: validação+release ✅; #187 e
                 milestone seguem no housekeeping) + R2 #13/#179 XLS consolidado ✅
                 (+ #193 rapid win adiantado e fechado 12/09 ✅)
Sem 14/09–18/09  R3.5 hotfix #201 Fases 0+0b + #204 ✅ (12–13/09) · R3 #210 ✅
                 + #213 fase 1 ✅ · #168 ✅ → release v1.0.11 em produção 20/09 ✅
Sem 21/09–25/09  R1 housekeeping (#187, milestone, #168/#201/#204/#210 ✅
                 fechadas 23/09, PR zumbi #103; inventário #215 em paralelo)
                 → R3 #218 → #144
Sem 28/09–02/10  ⚠️ SUPERADO: R9 antecipado (v1.1.0/#132) — avaliação do
                 PR #133 (30/09), D1–D6, merge C1 + escopo C2 (01/10)
Sem 05/10→       R9/v1.1.0 (cont., ~35–50h): C3–C9 + fixtures + reviews
                 + release (GATE-LUANDRO na tag) ✅ 13/10
                 → **trilha F3** (Fase 3 FUNAPE: I-3 → I-8, seção F3)
                 → R4–R8 replanejados (R4 é o próximo bloco do Produto 3)
```

**Reserva de capacidade:** ~20% por sprint para novos relatos de
Maurício/Umbelino (padrão desde o plano geral).

**Premissas do cronograma (revisão Codex 24/09; quantificado pelo Greptile
no PR #221):** as estimativas de R3–R9 somam ~7–8,5 semanas, mas o
horizonte de ~8 semanas (21/09–13/11) com a reserva de ~20%/sprint oferece
**~6,4 semanas de capacidade efetiva** — gap de ~0,6–2,1 semanas, SEM
contar o housekeeping restante do R1, o desfecho do #206 (R3.5), o R7
(gateado) e o eventual reparo #215. É um cronograma **apertado e
otimista**, não um compromisso de entrega. **O que fica de fora do
horizonte se o gap se confirmar:** (1) a semana de reserva do R9
(09/11–13/11) já nasce consumida; (2) o R7 (#150/#151) só entra se o
GATE-CLIENTE responder cedo — senão R8 entra no lugar (regra da seção);
(3) #215 e #202 já estão fora da sequência (gate/congelamento). As datas
a partir do R4 ficam **condicionadas** às estimativas que saírem da
revalidação do #206, das fases 2–3 do #213 e do plano do R7; replanejar
ao fim de cada sprint (regra da seção).

**Fora do escopo:** backlog v2 #61–#72 (TypeScript/Cloudflare) — só depois
do Django estabilizar. #1 segue aberta como guarda-chuva. **Fase 3 (FUNAPE)
#258–#265:** trilha paralela **em execução**, registrada na seção **F3** —
não é escopo do Produto 3/FADESP (decisão do Hiure, 14/10).

---

*Última atualização: 29/10/2026 — **replanejamento da sprint F3 (issue #307).**
A #307 (UX/robustez do OCR no teste ponta a ponta: expectativa de tempo,
progresso com `pages_done=0`, backoff do polling e checagem do worker) entra
como **I-9** e passa na frente do I-6: ordem da sprint **I-9 → I-6 → I-7 →
I-8**. Estado do bloco corrigido contra `origin/develop`: I-3 (#279), I-4
(#288) e I-5 (#291) já mergeados, além dos fixes #280/#282/#299/#300/#304.
Medições do serviço OCR registradas (84 s quente, até ~12 min frio; CPU antigo
~99 s) e worker do test server confirmado ativo em 29/10. **Prazo:** contrato
vence 31/10 e o restante soma 2,5–4 dias — **decisão do Hiure em 29/10:
entregar I-9 + I-6 até 31/10 e deslizar I-7/I-8**. A sequência do Produto 3
(R4 → R5 → R6 → R7 → R8 → R10) **não muda**; o R4 começa ao fechar a F3.*

*Última atualização: 16/10/2026 — **Fase 3 (contrato FUNAPE) registrada como
trilha paralela — nova seção F3.** Motivo: o roadmap dizia "próximo = R4"
(R9/v1.1.0 encerrado em 13/10) enquanto o trabalho real em curso era a série
`fase3-ia-ocr` (#258–#265): I-1 (#258/PR #274) e I-2 (#259/PRs #275+#276)
mergeados em 15–16/10, worker `cadeia_dominial_ocr_worker` de pé contra
`ocr-teste.transistir.com` e evidência de aceite do Produto 2 fechada na #277
(16/10). **Decisão de fila do Hiure em 16/10 (opção (a) do status):** concluir
I-3 → I-8 da trilha F3 e só então retomar o **R4** (próximo bloco executável do
Produto 3, meta v1.2.0). A ordem aprovada do Produto 3 (R4 → R5 → R6 → R7 → R8
→ R10) **não muda**. Pendências do levantamento seguem abertas e não bloqueiam:
artefato de entrega técnica (contrato Etapa 3, cl. 8.4), data de assinatura do
contrato e posição do **#269** (fora da fila).*

*Última atualização: 14/10/2026 — **levantamento do Produto 3 contra o
contrato FADESP 019/2026** (`LEVANTAMENTO_PRODUTO3_CONTRATO.md`, PR #273):
escopo delimitado pelo Hiure a código Django/D3 (fora: FUNAPE Fase 3,
React Flow/v2 — D3 aceito pelo cliente — e Produto 4/manutenção); 40
issues de código abertas, com o mapa por bloco e as condições de gate no
documento. Enfileiradas **#270** (R4 item 10), **#267** (R3 item 16) e
**#266** (R3 item 17) — autorização de 14/10. **A ordem aprovada da fila
não muda** (R4 → R5 → R6 → R7 → R8 → R10 — plano estratégico D1); o
documento não reordena blocos nem antecipa releases. Registrado também o
**v1.1.0 em produção (13/10)** e o fechamento do bloco R9 (status
atualizado na seção R9).*

*Última atualização: 09/10/2026 — ajuste aprovado pelo Hiure: **#271**
(regressão do autocomplete/"memória" de Forma e Título da transmissão,
causada pelo `autocomplete="off"` do #157/PR #158) enfileirada no **R4
item 9** — não é P1 de produção; entra na fila pós-v1.1.0 (R4 faz parte
da sequência do plano estratégico D1: R4 → R5 → ... ).*

*Última atualização: 02/10/2026 (tarde) — **plano estratégico pós-v1.1.0
aprovado na direção pelo Hiure** (`PLANO_ESTRATEGICO_POS_V110.md`, PR
docs/roadmap-plano-estrategico): (D1) fila pós-release = **R4 → R5 → R6 →
R7 (gateado) → R8 → R10**; (D2) **R3 na GELADEIRA** — correções manuais de
cartórios feitas direto em produção sem entrar em commits/teste exigem
revalidação item a item contra dump fresco antes de o bloco voltar à fila
(R3.5 junto, confirmado pelo Hiure); (D3) **dump prod → test server** antes da
validação da v1.1.0 (serve também ao T9). Waves e releases sugeridas
(v1.2.0 R4 · v1.3.0 R5/R6 · v1.4.0 R8/R7 · v1.5.0 R10) no plano.*

*02/10/2026 — ampliação da fila aprovada a pedido do
Hiure: 4 novas funcionalidades (#251 exportar fim de cadeia, #252 opção
"Outra" nos Estados do destacamento, #253 cartório da transmissão sem CRI
+ histórico, #254 badge "Parcialmente sem Origem") no bloco novo R10
(pós-v1.1.0); 8 issues de 29–30/09 incorporadas a R3/R8. Testes da
v1.1.0 seguem em andamento — R9 aberto até a validação terminar.*

*30/09/2026 — reordenação aprovada pelo Hiure: R9
antecipado, PR #133 avaliado e reaproveitado (relatório Opus 5.5), meta
v1.1.0.*

*30/09/2026 — **reordenação da fila aprovada pelo Hiure** (grupo
Transistir_CadDomDev): R9 (#132, PR #133) antecipado para próximo bloco de
execução, com meta de release **v1.1.0**; R4–R8 deslizam na sequência.
PR zumbi #133 avaliado via revisão de compatibilidade Opus 5.5 (develop
+62 commits desde o merge-base): estratégia (a) merge develop → branch de
integração; 15 conflitos, 8 vazamentos silenciosos S1–S8, migrations
0058/0060 irreversíveis; esforço ~35–50h. GATE-PRODUTO evento (1)
CONCLUÍDO: decisões D1–D6 tomadas pelo Hiure em 30/09 (granularidade TI,
D2 acesso ao documento ⇒ edita/exclui, D3 informar existência em outra TI
sem dados, D4 cartório só superuser, D5 XLS exige TI inteira, D6 atribuição
fina antes do go-live).*

*24/09/2026 (rodada 2, PR #221) — P2s do Codex
connector + Greptile incorporados: consumidores da chave canônica
documentados no escopo da regra M>T (tronco inicial sem doc do imóvel +
modal de sequência, `ordenacao_cadeia.py`); responsável do gate #215
definido (**Hiure**, prazo: até 1 sprint após o inventário — decisão do
Hiure no PR); shortfall de capacidade quantificado (7–8,5 sem estimadas
× ~6,4 sem efetivas) com o que fica fora do horizonte explicitado.*

*24/09/2026 — **revisão Codex gpt-6-astra xhigh do
roadmap como norte de desenvolvimento** (rodada 1: 4 PASS / 4 MUST-FIX /
4 NICE — REJEITA; todos os MUST-FIX validados contra código/issues reais
e incorporados nesta revisão): M-1 escopo da regra M>T só entre origens
irmãs (linhas nunca reordenadas globalmente); M-2 "17 docs" marcado como
evidência histórica pré-Fase 0b (comportamento atual: só o tronco
escolhido; `PLANO_ORIGENS_ESCOLHAS.md` parcialmente superado); M-3
critério de saída do R3.5 (#206 corrigida+validada OU encerrada com
evidência); M-4 #150/#132 distinguidos como issues de planejamento —
implementação só após plano aprovado (GATE-PRODUTO com 2 eventos). NICEs:
premissas de capacidade do cronograma, operacionalização do gate #215,
título do #169 corrigido, contagem do R1 (10+1) ajustada.*

*24/09/2026 (mais cedo) — correções do review do PR #220 (Codex
connector 2× P2 + Greptile 1× P2 convergente): #168, #201, #204 e #210 ✅
fechadas no GitHub em 23/09 (R1 item 5; snapshot recontado: 47 abertas,
34 Django); PR #220 aberto em 23/09 (R1 item 8); bloco R3.5 movido para
depois do R3 sem alterar o conteúdo — a ordem no arquivo passa a ser a
ordem de execução (R3 → R3.5 #206 → R4).*

*23/09/2026 — **reordenação da fila aprovada pelo
Hiure** pós-revisão Codex gpt-6-sol (xhigh; rodada 1 REJEITA, 6 MUST-FIX
incorporados na v2): 5 issues incorporadas à fila — #218, #219, #212 (R3,
bugs de produção primeiro), #206 (R3.5, escopo a revalidar), #215 (R4,
gateado na validação do cliente; inventário somente leitura antecipado no
R1); 4 issues para fechamento administrativo no R1 (#168, #201, #204,
#210); #202 (Fases 1–3) congelado até PRD; GATE-CLIENTE previsto para o
início efetivo do R4 (~29/09–03/10). Exceção de gate aprovada: #215 não
bloqueia R4/R5 (escorrega se a validação do cliente atrasar).*

*20/09/2026 — **release v1.0.11 em produção** (PR #217,
tag `v1.0.11`, deploy CI success 18:45 UTC): #201 Fases 0+0b (PRs #203/#205),
#204 XLS A4 paisagem (PR #207), #210 sync cartório (PR #211), #213 fase 1
Pessoas (PR #214), #168 TAB sigla (PR #216). GATE-LUANDRO autorizado pelo
Hiure. #202 (Fases 1–3) e #215 (reparo de dados) seguem na fila.*

*16/09/2026 — #213 enfileirada (relato: autocomplete de
adquirente/transmitente preenche o bloco de nomes compostos e a edição
sobrescreve o registro `Pessoas` da ficha do imóvel) — fase 1 no R3 item 7,
fases 2–3 no R4 item 6, decidir junto com #173.*

*12/09/2026 — #193 fechada (PR #195 validado no test
server); incidente de disco no test server resolvido (prune 51 GB);
R3 exige revalidação contra o código atual; cronograma adiantado ~1 semana.*
