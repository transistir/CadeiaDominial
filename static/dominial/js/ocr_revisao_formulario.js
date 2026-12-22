/**
 * Revisão da extração dentro do formulário de lançamento (I-14 / #341).
 *
 * Carregado SÓ na tela de revisão, depois de lancamento_form.js e
 * origem_simples.js — que continuam intocados e valendo para o formulário
 * manual. Faz três coisas, todas aditivas:
 *
 * 1. Evidência por campo: lê o JSON de #ia-evidencias ({input: {pagina,
 *    trecho, confianca_baixa}}) e põe um selo "p. N" ao lado do input; o
 *    clique abre o trecho lido (já mascarado pelo servidor) e o link da
 *    página — no PDF original (data-url-pdf do banner, âncora #page=N) ou,
 *    sem ele, no texto lido com ?pagina=N.
 * 2. Navegação entre atos sem perder a digitação: o clique numa aba pendente
 *    envia o formulário com `_ir_para`, e o servidor guarda o rascunho na
 *    sessão. Sem JS a aba é um link comum (GET).
 * 3. Número da origem com ponto de milhar ("42.718"): o formulário manual só
 *    aceita dígitos e, ao carregar, reduzia "M42.718" a "42" no campo
 *    visível. Aqui o campo volta a mostrar o número inteiro e, ao digitar, o
 *    ponto é devolvido depois do filtro do formulário manual (que segue
 *    rodando) — só nesta tela.
 */
(function () {
    'use strict';

    var ORIGEM_COMPLETA = /^[MT](\d+(?:\.\d+)*)$/;
    var NOME_DE_INPUT = /^[a-z_]+(?:\[\d+\])?$/;

    function lerEvidencias(doc) {
        var no = doc.getElementById('ia-evidencias');
        if (!no) return {};
        try {
            var dados = JSON.parse(no.textContent);
            return dados && typeof dados === 'object' ? dados : {};
        } catch (erro) {
            return {};
        }
    }

    // --- 3. Número da origem com ponto ------------------------------------

    function restaurarNumerosDeOrigem(doc) {
        var itens = doc.querySelectorAll('.origem-item');
        for (var i = 0; i < itens.length; i++) {
            var oculto = itens[i].querySelector('input[name="origem_completa[]"]');
            var numero = itens[i].querySelector('.origem-numero-input');
            if (!oculto || !numero) continue;
            var achado = ORIGEM_COMPLETA.exec((oculto.value || '').trim());
            if (achado && numero.value !== achado[1]) numero.value = achado[1];
        }
    }

    function ehNumeroDeOrigem(alvo) {
        return !!(alvo && alvo.classList && alvo.classList.contains('origem-numero-input'));
    }

    // Os handlers do formulário manual continuam rodando (o filtro "só
    // dígitos" e a validação do início de matrícula, no próprio input): o
    // que muda é o resultado. Na captura guardo o que foi digitado, já
    // limpo de tudo que não é dígito ou ponto; na bolha — depois do filtro
    // manual ter tirado o ponto — devolvo esse texto e reconstruo o texto
    // oculto da origem.
    function lembrarDigitacaoDaOrigem(evento) {
        var alvo = evento.target;
        if (ehNumeroDeOrigem(alvo)) {
            alvo.iaDigitado = String(alvo.value).replace(/[^0-9.]/g, '');
        }
    }

    function reaplicarDigitacaoDaOrigem(evento, janela) {
        var alvo = evento.target;
        if (!ehNumeroDeOrigem(alvo) || typeof alvo.iaDigitado !== 'string') return;
        var digitado = alvo.iaDigitado;
        alvo.iaDigitado = undefined;
        if (alvo.value !== digitado) alvo.value = digitado;
        var indice = /_(\d+)$/.exec(alvo.id || '');
        if (indice && typeof janela.atualizarOrigemCompleta === 'function') {
            janela.atualizarOrigemCompleta(parseInt(indice[1], 10));
        }
    }

    // --- 1. Evidência por campo -------------------------------------------

    // O formulário repete o bloco de partes em cada seção do tipo do ato (os
    // três têm `transmitente_nome[]`), e só a seção do tipo selecionado fica
    // ativa. A posição "i" vale DENTRO de cada seção: pegar o i-ésimo da página
    // inteira caía na cópia do bloco de Averbação mesmo ao revisar um Registro.
    var SECOES_DE_PARTES = ['campos-averbacao', 'campos-registro', 'campos-inicio-matricula'];
    // Inputs da origem sem "[]": o índice vem no id (`numero_origem_0`), não no nome.
    var ORIGEM_PELO_ID = /^(?:tipo_origem|numero_origem)$/;

    function secaoDoCampo(campo) {
        for (var no = campo.parentNode; no; no = no.parentNode) {
            if (SECOES_DE_PARTES.indexOf(no.id) >= 0) return no.id;
        }
        return '';
    }

    // Um campo por seção (o da posição pedida): o selo acompanha o input
    // certo seja qual for o tipo selecionado, inclusive se o revisor o trocar.
    function camposDeLista(form, base, posicao) {
        var lista = form.querySelectorAll('[name="' + base + '[]"]');
        var grupos = {};
        var ordem = [];
        for (var i = 0; i < lista.length; i++) {
            var secao = secaoDoCampo(lista[i]);
            if (!grupos[secao]) {
                grupos[secao] = [];
                ordem.push(secao);
            }
            grupos[secao].push(lista[i]);
        }
        var campos = [];
        ordem.forEach(function (secao) {
            if (grupos[secao][posicao]) campos.push(grupos[secao][posicao]);
        });
        return campos;
    }

    function camposDoInput(form, nome) {
        if (!NOME_DE_INPUT.test(nome)) return [];
        var posicao = /^(.*)\[(\d+)\]$/.exec(nome);
        if (posicao) {
            var indice = parseInt(posicao[2], 10);
            if (ORIGEM_PELO_ID.test(posicao[1])) {
                var campo = form.querySelector('#' + posicao[1] + '_' + indice);
                return campo ? [campo] : [];
            }
            return camposDeLista(form, posicao[1], indice);
        }
        // O `area` do POST é o hidden preenchido no envio; quem o usuário vê
        // são os campos area_<id> de cada seção.
        var seletor = nome === 'area' ? '[name^="area_area_"]' : '[name="' + nome + '"]';
        return Array.prototype.slice.call(form.querySelectorAll(seletor));
    }

    function criarSelo(doc, info, urlTexto, urlPdf) {
        var selo = doc.createElement('button');
        selo.type = 'button';
        selo.className = 'ia-evidencia-selo' + (info.confianca_baixa ? ' ia-evidencia-baixa' : '');
        selo.textContent = info.pagina ? 'p. ' + info.pagina : 'trecho';
        selo.title = info.confianca_baixa
            ? 'Leitura de baixa confiança — confira este valor'
            : 'De onde este valor foi lido';
        selo.setAttribute('aria-expanded', 'false');

        var detalhe = doc.createElement('span');
        detalhe.className = 'ia-evidencia-detalhe';
        detalhe.hidden = true;
        if (info.trecho) {
            var trecho = doc.createElement('q');
            trecho.textContent = info.trecho;  // textContent: nada vira HTML
            detalhe.appendChild(trecho);
        }
        if (info.pagina && (urlPdf || urlTexto)) {
            var link = doc.createElement('a');
            // Com PDF do job: âncora #page=N no PDF original; sem ele, o
            // fallback histórico é o texto lido com ?pagina=N.
            link.href = (urlPdf || urlTexto)
                + (urlPdf ? '#page=' : '?pagina=')
                + encodeURIComponent(info.pagina);
            link.target = '_blank';
            link.rel = 'noopener';
            link.textContent = ' ver a página ' + info.pagina;
            detalhe.appendChild(link);
        }

        selo.addEventListener('click', function () {
            var aberto = detalhe.hidden;
            detalhe.hidden = !aberto;
            selo.setAttribute('aria-expanded', aberto ? 'true' : 'false');
        });
        return { selo: selo, detalhe: detalhe };
    }

    function anexarEvidencias(doc, form, evidencias, urlTexto, urlPdf) {
        Object.keys(evidencias).forEach(function (nome) {
            camposDoInput(form, nome).forEach(function (campo) {
                var par = criarSelo(doc, evidencias[nome], urlTexto, urlPdf);
                var pai = campo.parentNode;
                pai.insertBefore(par.selo, campo.nextSibling);
                pai.insertBefore(par.detalhe, par.selo.nextSibling);
                campo.addEventListener('focus', function () {
                    par.selo.classList.add('ia-evidencia-foco');
                });
                campo.addEventListener('blur', function () {
                    par.selo.classList.remove('ia-evidencia-foco');
                });
            });
        });
    }

    // --- 2. Navegação entre atos ------------------------------------------

    function navegarPara(doc, janela, form, indice) {
        var campo = form.querySelector('input[name="_ir_para"]');
        if (!campo) {
            campo = doc.createElement('input');
            campo.type = 'hidden';
            campo.name = '_ir_para';
            form.appendChild(campo);
        }
        campo.value = String(indice);
        // Os handlers de envio do formulário manual copiam a área para o
        // hidden `area` (precisa rodar) e validam campo obrigatório (não
        // pode barrar a navegação, nem abrir alert): dispara o evento só
        // para eles rodarem e envia por form.submit(), que ignora o resultado.
        var alertaOriginal = janela.alert;
        janela.alert = function () {};
        try {
            form.dispatchEvent(new janela.Event('submit', { bubbles: true, cancelable: true }));
        } finally {
            janela.alert = alertaOriginal;
        }
        form.submit();
    }

    function ligarAbas(doc, janela, form) {
        var abas = doc.querySelectorAll('a[data-ir-para]');
        for (var i = 0; i < abas.length; i++) {
            (function (aba) {
                aba.addEventListener('click', function (evento) {
                    // Ctrl/Cmd/Shift/botão do meio: o navegador abre em outra aba (GET).
                    if (evento.button || evento.metaKey || evento.ctrlKey || evento.shiftKey) return;
                    evento.preventDefault();
                    navegarPara(doc, janela, form, aba.getAttribute('data-ir-para'));
                });
            })(abas[i]);
        }
    }

    // --- 4. Saída, reextração e "não lançar" com confirmação --------------
    //
    // Ajustes pós-entrega dos analistas: sair da revisão perde os atos não
    // salvos (o rascunho da sessão não volta sozinho para a tela do
    // documento), então o clique no "Sair da revisão" do banner e no
    // "Cancelar" do formulário pergunta antes de sair; o "Extrair
    // novamente" do banner confirma o POST que substitui a extração; e
    // marcar "Não lançar este ato" confirma o descarte. O confirm é da
    // JANELA passada ao iniciar — os testes injetam o dele. A
    // neutralização do window.alert na navegação por abas (navegarPara) não
    // muda; o descarte se distingue dela pelo evento REAL de submit
    // (isTrusted), porque a navegação dispara um submit sintético só para
    // os handlers do formulário manual rodarem.

    var MENSAGEM_CANCELAR = (
        'Os atos não salvos serão perdidos. Deseja sair?'
    );
    var MENSAGEM_NAO_LANCAR = (
        'Este ato não será lançado e deixará de contar como pendência. Confirmar?'
    );
    // O MESMO texto é repetido inline no card do arquivo (upload_documento_
    // digital.html), que não carrega este script — e na página do ato
    // descartado, para a saída.
    var MENSAGEM_REEXTRAIR = (
        'Extrair novamente? A extração atual será substituída: '
        + 'alterações não salvas e atos marcados como "não lançar" '
        + 'serão perdidos. Os atos já salvos não serão duplicados.'
    );

    var IDS_DE_SAIDA = ['ia-sair-revisao', 'ia-cancelar'];

    function ligarCancelamento(doc, janela) {
        for (var i = 0; i < IDS_DE_SAIDA.length; i++) {
            var link = doc.getElementById(IDS_DE_SAIDA[i]);
            if (!link) continue;
            link.addEventListener('click', function (evento) {
                if (!janela.confirm(MENSAGEM_CANCELAR)) evento.preventDefault();
            });
        }
    }

    function ligarReextrair(doc, janela) {
        var form = doc.getElementById('ia-reextrair-form');
        if (!form) return;
        form.addEventListener('submit', function (evento) {
            var botao = form.querySelector('button[type="submit"]');
            // Já em voo: sem novo confirm E sem reenviar — o envio que
            // escapar é cancelado.
            if (botao && botao.disabled) { evento.preventDefault(); return; }
            if (!janela.confirm(MENSAGEM_REEXTRAIR)) {
                evento.preventDefault();
                return;
            }
            // Um clique só: com o botão desabilitado o duplo clique não
            // submete de novo enquanto o POST de reextração está a caminho.
            if (!botao) return;
            botao.disabled = true;
            botao.textContent = 'Extraindo…';
        });
    }

    function ligarNaoLancar(doc, janela, form) {
        // O checkbox vive no banner, FORA do <form> (associado por form=):
        // buscá-lo só no formulário não o encontraria.
        var caixa = doc.querySelector('input[name="_descartar_ato"]');
        if (!caixa) return;
        // "Não lançar" é DESCARTE, não lançamento: o ato pode estar
        // incompleto (sem data, sem número, sem cartório selecionado) e é
        // justamente por isso que o analista o descarta. Com a caixa
        // marcada a validação nativa do browser (campos required) não pode
        // barrar o envio; o formulário manual confere o mesmo estado para
        // pular a validação dele (lancamento_form.js).
        var sincronizarValidacao = function () {
            form.noValidate = caixa.checked;
            form.setAttribute(
                'data-descartar-ato', caixa.checked ? '1' : '',
            );
        };
        caixa.addEventListener('change', sincronizarValidacao);
        sincronizarValidacao();
        form.addEventListener('submit', function (evento) {
            if (evento.isTrusted === false) return;  // navegação por abas
            if (!caixa.checked) return;
            if (!janela.confirm(MENSAGEM_NAO_LANCAR)) evento.preventDefault();
        });
    }

    function iniciar(doc, janela) {
        var form = doc.getElementById('lancamento-form');
        if (!form) return;
        var banner = doc.getElementById('ia-revisao-banner');
        var urlTexto = banner ? banner.getAttribute('data-url-texto') : '';
        var urlPdf = banner ? banner.getAttribute('data-url-pdf') || '' : '';
        restaurarNumerosDeOrigem(doc);
        doc.addEventListener('input', lembrarDigitacaoDaOrigem, true);
        doc.addEventListener('input', function (evento) {
            reaplicarDigitacaoDaOrigem(evento, janela);
        }, false);
        anexarEvidencias(doc, form, lerEvidencias(doc), urlTexto, urlPdf);
        ligarAbas(doc, janela, form);
        ligarCancelamento(doc, janela);
        ligarReextrair(doc, janela);
        ligarNaoLancar(doc, janela, form);
    }

    var api = {
        iniciar: iniciar,
        restaurarNumerosDeOrigem: restaurarNumerosDeOrigem,
        lembrarDigitacaoDaOrigem: lembrarDigitacaoDaOrigem,
        reaplicarDigitacaoDaOrigem: reaplicarDigitacaoDaOrigem,
        camposDoInput: camposDoInput,
        anexarEvidencias: anexarEvidencias,
        navegarPara: navegarPara,
        ligarCancelamento: ligarCancelamento,
        ligarReextrair: ligarReextrair,
        ligarNaoLancar: ligarNaoLancar,
    };
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    if (typeof window !== 'undefined') {
        window.OcrRevisaoFormulario = api;
        // Depois do DOMContentLoaded do origem_simples.js (registrado antes
        // deste script): é ele que reduz "M42.718" a "42" no campo visível, e
        // a restauração tem que vir por cima.
        var naPagina = function () { iniciar(document, window); };
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', naPagina);
        } else {
            naPagina();
        }
    }
})();
