/**
 * Origens adicionais lidas do documento (fase 3.5 do /v1/extract) na revisão.
 *
 * O envelope traz ``origens_por_ato``: a lista COMPLETA de origens de cada
 * ato. O A3 só modela a PRIMEIRA — que o prefill já põe na linha 0 do
 * formulário — então o servidor entrega as DEMAIS (índice >= 1) no JSON de
 * #ia-origens-adicionais e este script cria UMA linha por origem extra, pelo
 * MESMO mecanismo do botão "Adicionar Origem" do formulário manual
 * (adicionarOrigemSimples, do origem_simples.js), preenchendo o que foi
 * lido: tipo (M/T), número sem o prefixo (preservando o ponto de milhar),
 * cartório — só o NOME; nenhum cadastro é inventado —, livro e folha. Data
 * da origem não tem campo no formulário e não é preenchida. O `id` do
 * cartório fica vazio: a validação de cartório existente segue valendo.
 *
 * Nada é gravado aqui: o POST normal da revisão leva as linhas como as do
 * formulário manual e salva N LancamentoOrigem em ordem. Carregado SÓ na
 * tela de revisão com extras, DEPOIS de lancamento_form.js e
 * origem_simples.js (e do ocr_revisao_formulario.js). Sem extras, o bloco
 * nem existe na página e nada roda.
 */
(function () {
    'use strict';

    // `tipo` do payload → prefixo do formulário; sem `tipo`, o prefixo do
    // próprio número decide. Com prefixo no número, ele sempre sai do valor.
    var TIPO_PELO_NOME = { matricula: 'M', transcricao: 'T' };
    var PREFIXO_NO_NUMERO = /^([MTmt])\s*(?=[.\d])/;

    function lerOrigens(doc) {
        var no = doc.getElementById('ia-origens-adicionais');
        if (!no) return [];
        try {
            var dados = JSON.parse(no.textContent);
            return Array.isArray(dados) ? dados : [];
        } catch (erro) {
            return [];
        }
    }

    // ``(tipo, numero)`` da origem lida: número SEM o prefixo M/T, com a
    // pontuação que veio (mesmas regras do campo manual: dígitos e ponto).
    // O prefixo presente no número vence um `tipo` divergente — é ele que
    // está grudado no número lido; sem prefixo nem `tipo`, o revisor escolhe.
    function dividirTipoNumero(origem) {
        var numero = String(origem.numero == null ? '' : origem.numero).trim();
        var tipo = TIPO_PELO_NOME[origem.tipo] || '';
        var achado = PREFIXO_NO_NUMERO.exec(numero);
        if (achado) {
            tipo = achado[1].toUpperCase();
            numero = numero.slice(achado[0].length);
        }
        return { tipo: tipo, numero: numero };
    }

    function proximoIndice(doc) {
        var indice = 0;
        while (doc.getElementById('tipo_origem_' + indice)) indice++;
        return indice;
    }

    // A linha extra nasce do cloneNode da linha 0 — que o
    // ocr_revisao_formulario.js JÁ povoou com os selos de evidência DOS
    // CAMPOS DELA: sem removê-los, a extra mostrava a evidência errada
    // (a da linha 0). A linha 0 mantém os seus.
    function limparEvidenciaHerdada(item) {
        var herdados = item.querySelectorAll(
            '.ia-evidencia-selo, .ia-evidencia-detalhe',
        );
        for (var i = 0; i < herdados.length; i++) {
            var pai = herdados[i].parentNode;
            if (pai) pai.removeChild(herdados[i]);
        }
    }

    // Preenche a linha ``indice`` recém-criada. Os valores vão ANTES do
    // 'change' no select: a validação do início de matrícula roda nele e,
    // com o número ainda vazio, marcaria tipo/número como .error — e não
    // rodaria de novo depois do valor posto. O hidden da origem é refeito
    // no fim, com tudo já preenchido.
    function preencherLinha(doc, janela, indice, origem) {
        var decidido = dividirTipoNumero(origem);
        var tipo = doc.getElementById('tipo_origem_' + indice);
        var numero = doc.getElementById('numero_origem_' + indice);
        if (!tipo || !numero) return;
        tipo.value = decidido.tipo;
        numero.value = decidido.numero;
        var cartorio = doc.getElementById('cartorio_origem_nome_' + indice);
        if (cartorio) cartorio.value = origem.cartorio || '';
        var livro = doc.getElementById('livro_origem_' + indice);
        if (livro) livro.value = origem.livro || '';
        var folha = doc.getElementById('folha_origem_' + indice);
        if (folha) folha.value = origem.folha || '';
        if (decidido.tipo && typeof janela.Event === 'function') {
            tipo.dispatchEvent(new janela.Event('change', { bubbles: true }));
        } else if (decidido.numero) {
            // Sem tipo decidido, ninguém habilita o número por nós — mas o
            // valor lido precisa chegar visível e no POST.
            numero.disabled = false;
        }
        if (typeof janela.atualizarOrigemCompleta === 'function') {
            janela.atualizarOrigemCompleta(indice);
        }
    }

    function criarLinhas(doc, janela, origens) {
        var criadas = [];
        if (typeof janela.adicionarOrigemSimples !== 'function') return criadas;
        // Criação PROGRAMÁTICA: adicionarOrigemSimples foca o select do tipo
        // e o change foca o número — sem a supressão, o foco/rolagem da
        // página pulava para a última extra ao carregar, por cima do banner
        // e dos avisos. O clique manual (flag false) segue focando.
        janela.suprimirFocoOrigem = true;
        try {
            for (var i = 0; i < origens.length; i++) {
                var indice = proximoIndice(doc);
                janela.adicionarOrigemSimples();
                var item = doc.querySelector(
                    '[data-origem-index="' + indice + '"]',
                );
                if (!item || !doc.getElementById('tipo_origem_' + indice)) {
                    return criadas;
                }
                limparEvidenciaHerdada(item);
                preencherLinha(doc, janela, indice, origens[i]);
                criadas.push(indice);
            }
        } finally {
            janela.suprimirFocoOrigem = false;
        }
        return criadas;
    }

    function iniciar(doc, janela) {
        var origens = lerOrigens(doc);
        if (!origens.length) return [];
        return criarLinhas(doc, janela, origens);
    }

    var api = {
        iniciar: iniciar,
        lerOrigens: lerOrigens,
        dividirTipoNumero: dividirTipoNumero,
        preencherLinha: preencherLinha,
        criarLinhas: criarLinhas,
    };
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    if (typeof window !== 'undefined') {
        window.IaOrigensAdicionais = api;
        // Depois do DOMContentLoaded do origem_simples.js (script anterior na
        // página): é ele que prepara a linha 0 e o botão que clonamos.
        var naPagina = function () { iniciar(document, window); };
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', naPagina);
        } else {
            naPagina();
        }
    }
})();
