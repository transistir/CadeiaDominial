'use strict';
// Harness Node puro (sem dependências) das origens adicionais do documento
// (fase 3.5) na revisão. Carrega o origem_simples.js REAL e o
// ia_origens_adicionais.js REAL, na ordem do template, contra um DOM mínimo
// com árvore de verdade (getElementById/querySelector/cloneNode) — prova que
// as linhas extras nascem pelo MESMO mecanismo do botão "Adicionar Origem" e
// saem preenchidas com o que foi lido; sem extras, nada acontece.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const RAIZ_JS = path.join(__dirname, '..', '..', '..', 'static', 'dominial', 'js');

let casos = 0;
function caso(nome, funcao) {
    funcao();
    casos += 1;
    console.log('ok -', nome);
}

class No {
    constructor(atributos = {}) {
        this.id = ''; this.name = ''; this.value = ''; this.type = 'text';
        this.checked = false; this.disabled = false; this.readOnly = false;
        this.required = false; this.className = ''; this.textContent = '';
        this.innerHTML = '';
        this._tag = atributos._tag || 'div';
        this.attrs = {}; this.dataset = {}; this.style = {};
        this.filhos = []; this.parentNode = null; this.ouvintes = {};
        this.options = []; this.selectedIndex = 0; this.focado = false;
        const eu = this;
        this.classes = new Set(
            String(this.className).split(/\s+/).filter(Boolean),
        );
        this.classList = {
            add: (nome) => eu.classes.add(nome),
            remove: (nome) => eu.classes.delete(nome),
            contains: (nome) => eu.classes.has(nome),
        };
        Object.assign(this, atributos);
        String(this.className).split(/\s+/).filter(Boolean)
            .forEach((nome) => eu.classes.add(nome));
    }
    setAttribute(nome, valor) { this.attrs[nome] = String(valor); }
    getAttribute(nome) { return nome in this.attrs ? this.attrs[nome] : null; }
    hasAttribute(nome) { return nome in this.attrs; }
    appendChild(filho) { filho.parentNode = this; this.filhos.push(filho); return filho; }
    insertBefore(novo, referencia) {
        novo.parentNode = this;
        const posicao = referencia ? this.filhos.indexOf(referencia) : -1;
        if (posicao < 0) this.filhos.push(novo);
        else this.filhos.splice(posicao, 0, novo);
        return novo;
    }
    get nextSibling() {
        const irmaos = this.parentNode.filhos;
        return irmaos[irmaos.indexOf(this) + 1] || null;
    }
    addEventListener(tipo, funcao) {
        (this.ouvintes[tipo] = this.ouvintes[tipo] || []).push(funcao);
    }
    dispatchEvent(evento) {
        // `this` do listener é o alvo, como no dispatchEvent do navegador —
        // os handlers do origem_simples.js leem `this.value`.
        (this.ouvintes[evento.type] || []).slice()
            .forEach((f) => f.call(this, evento));
        return true;
    }
    focus() { this.focado = true; }
    cloneNode(profundo) { return clonar(this, !!profundo); }
    querySelector(seletor) { return buscar(this, seletor)[0] || null; }
    querySelectorAll(seletor) { return buscar(this, seletor); }
}

const ESCALARES = [
    'id', 'name', 'value', 'type', 'checked', 'disabled', 'readOnly',
    'required', 'className', 'textContent', 'selectedIndex',
];

function clonar(no, profundo) {
    const copia = new No({ _tag: no._tag });
    for (const chave of ESCALARES) copia[chave] = no[chave];
    copia.attrs = { ...no.attrs };
    copia.dataset = { ...no.dataset };
    copia.style = { ...no.style };
    for (const nome of no.classes) copia.classes.add(nome);
    // cloneNode não leva listeners — igual ao navegador.
    if (profundo) no.filhos.forEach((filho) => copia.appendChild(clonar(filho, true)));
    return copia;
}

function atributo(no, nome) {
    if (nome in no.attrs) return no.attrs[nome];
    if (nome === 'id') return no.id === '' ? undefined : no.id;
    if (nome === 'name') return no.name === '' ? undefined : no.name;
    if (nome === 'class') return no.classes.size ? [...no.classes].join(' ') : undefined;
    return undefined;
}

function casarUm(no, seletor) {
    let resto = seletor;
    const etiqueta = /^[a-zA-Z][a-zA-Z0-9]*/.exec(resto);
    if (etiqueta) {
        if (no._tag.toLowerCase() !== etiqueta[0].toLowerCase()) return false;
        resto = resto.slice(etiqueta[0].length);
    }
    let m;
    while (resto.length) {
        if (resto[0] === '.') {
            m = /^\.([a-zA-Z0-9_-]+)/.exec(resto);
            if (!no.classes.has(m[1])) return false;
        } else if (resto[0] === '#') {
            m = /^#([a-zA-Z0-9_-]+)/.exec(resto);
            if (no.id !== m[1]) return false;
        } else if (resto[0] === '[') {
            m = /^\[([a-zA-Z-]+)(?:([~^$|*]?=)("([^"]*)"|'([^']*)'|([^\]]*?)))?\s*\]/.exec(resto);
            const [, attr, op, , aspasDuplas, aspasSimples, nua] = m;
            const valor = atributo(no, attr);
            if (valor === undefined || valor === null) return false;
            if (op) {
                const esperado = aspasDuplas !== undefined ? aspasDuplas
                    : aspasSimples !== undefined ? aspasSimples : nua;
                if (op === '=') { if (valor !== esperado) return false; }
                else if (op === '^=') { if (!String(valor).startsWith(esperado)) return false; }
                else return false;
            }
        } else if (resto.startsWith(':checked')) {
            if (no.checked !== true) return false;
        } else {
            return false;  // seletor além do vocabulário do harness
        }
        resto = resto.slice(m ? m[0].length : 1);
    }
    return true;
}

function casar(no, seletor) {
    return seletor.split(',')
        .map((parte) => parte.trim())
        .filter(Boolean)
        .some((parte) => casarUm(no, parte));
}

function buscar(raiz, seletor) {
    const achados = [];
    (function andar(no) {
        for (const filho of no.filhos) {
            if (casar(filho, seletor)) achados.push(filho);
            andar(filho);
        }
    })(raiz);
    return achados;
}

// A linha 0 como o template da revisão renderiza para o A3 da M237
// (origem T4321, livro 3, folha 12, sem cartório).
function montarLinhaZero(container) {
    const item = container.appendChild(new No({
        _tag: 'div', className: 'origem-item', attrs: { 'data-origem-index': '0' },
    }));
    const campoTipo = item.appendChild(new No({ _tag: 'div', className: 'origem-field' }));
    const parTipoNumero = campoTipo.appendChild(new No({ _tag: 'div' }));
    const selectTipo = parTipoNumero.appendChild(new No({
        _tag: 'select', id: 'tipo_origem_0', name: 'tipo_origem_0', value: 'T',
    }));
    const numero = parTipoNumero.appendChild(new No({
        _tag: 'input', type: 'text', id: 'numero_origem_0',
        name: 'numero_origem_0', value: '4321', disabled: true,
    }));
    numero.classes.add('origem-numero-input');
    campoTipo.appendChild(new No({
        _tag: 'input', type: 'hidden', id: 'origem_completa_hidden_0',
        name: 'origem_completa[]', value: 'T4321',
    }));
    const campoCartorio = item.appendChild(new No({ _tag: 'div', className: 'cartorio-field' }));
    const autocomplete = campoCartorio.appendChild(new No({ _tag: 'div' }));
    autocomplete.appendChild(new No({
        _tag: 'input', type: 'text', id: 'cartorio_origem_nome_0',
        name: 'cartorio_origem_nome[]', value: '',
    }));
    autocomplete.appendChild(new No({
        _tag: 'input', type: 'hidden', id: 'cartorio_origem_0',
        name: 'cartorio_origem[]', value: '',
    }));
    item.appendChild(new No({
        _tag: 'input', type: 'text', id: 'livro_origem_0',
        name: 'livro_origem[]', value: '3',
    }));
    item.appendChild(new No({
        _tag: 'input', type: 'text', id: 'folha_origem_0',
        name: 'folha_origem[]', value: '12',
    }));
    const caixaFim = item.appendChild(new No({
        _tag: 'input', type: 'checkbox', id: 'fim_cadeia_0',
        name: 'fim_cadeia[]', value: '0', checked: false,
    }));
    caixaFim.classes.add('fim-cadeia-toggle');
    item.appendChild(new No({
        _tag: 'button', type: 'button', className: 'btn btn-sm btn-danger',
    }));
    return item;
}

function montarDocumento(extras) {
    const raiz = new No({ _tag: 'document' });
    const formulario = raiz.appendChild(new No({ _tag: 'form', id: 'lancamento-form' }));
    const container = formulario.appendChild(new No({
        _tag: 'div', id: 'origens-container',
    }));
    montarLinhaZero(container);
    const selectTipoLancamento = formulario.appendChild(new No({
        _tag: 'select', id: 'tipo_lancamento', name: 'tipo_lancamento',
        selectedIndex: 2,
    }));
    selectTipoLancamento.options = [
        new No({ value: '' }),
        new No({ value: '7', attrs: { 'data-tipo': 'registro' } }),
        new No({ value: '9', attrs: { 'data-tipo': 'inicio_matricula' } }),
    ];
    if (extras !== undefined) {
        formulario.appendChild(new No({
            _tag: 'script', id: 'ia-origens-adicionais',
            type: 'application/json', textContent: JSON.stringify(extras),
        }));
    }
    const aoCarregar = [];
    return {
        raiz,
        container,
        readyState: 'loading',
        addEventListener: (nome, funcao) => {
            if (nome === 'DOMContentLoaded') aoCarregar.push(funcao);
        },
        getElementById: (id) => buscar(raiz, `[id="${id}"]`)[0] || null,
        querySelector: (seletor) => buscar(raiz, seletor)[0] || null,
        querySelectorAll: (seletor) => buscar(raiz, seletor),
        createElement: (etiqueta) => new No({ _tag: etiqueta }),
        aoCarregar,
    };
}

function rodarScripts(documento, nomes) {
    const erros = [];
    const fila = [];
    let ordem = 0;
    const contexto = {
        document: documento,
        console: { log() {}, warn() {}, error() {} },
        setTimeout: (funcao, ms) => {
            ordem += 1;
            fila.push({ ordem, funcao });
            return ordem;
        },
        clearTimeout() {},
        Event: class {
            constructor(tipo, init) { this.type = tipo; this.bubbles = !!(init && init.bubbles); }
        },
    };
    contexto.window = contexto;
    vm.createContext(contexto);
    for (const nome of nomes) {
        vm.runInContext(
            fs.readFileSync(path.join(RAIZ_JS, nome), 'utf8'),
            contexto, { filename: nome },
        );
    }
    const comErros = (funcao) => {
        try {
            funcao();
        } catch (erro) {
            erros.push(String((erro && erro.stack) || erro));
        }
    };
    documento.aoCarregar.forEach((funcao) => comErros(funcao));
    while (fila.length) comErros(fila.shift().funcao);
    return { erros, contexto };
}

const EXTRAS = [
    {
        numero: '06.378', tipo: 'matricula', livro: '2', folha: '',
        data: '2023-11-23', cartorio: 'REGISTRO DE IMÓVEIS DE GUARANTÃ',
        evidencia_pagina: 2,
    },
    {
        numero: 'T5.555', tipo: 'transcricao', livro: '7', folha: '44',
        cartorio: 'CRI DE OUTRA COMARCA', evidencia_pagina: 3,
    },
];

caso('linhas extras nascem pelo Adicionar Origem e saem preenchidas na ordem', () => {
    const documento = montarDocumento(EXTRAS);
    const { erros } = rodarScripts(
        documento, ['origem_simples.js', 'ia_origens_adicionais.js'],
    );

    assert.deepEqual(erros, []);
    const itens = documento.container.querySelectorAll('.origem-item');
    assert.equal(itens.length, 3);
    assert.deepEqual(
        itens.map((item) => item.getAttribute('data-origem-index')),
        ['0', '1', '2'],
    );
    const campo = (id) => documento.getElementById(id);
    // Primeira extra: matrícula com ponto de milhar preservado.
    assert.equal(campo('tipo_origem_1').value, 'M');
    assert.equal(campo('numero_origem_1').value, '06.378');
    assert.equal(campo('numero_origem_1').disabled, false);
    assert.equal(campo('origem_completa_hidden_1').value, 'M06.378');
    assert.equal(campo('cartorio_origem_nome_1').value, 'REGISTRO DE IMÓVEIS DE GUARANTÃ');
    assert.equal(campo('cartorio_origem_1').value, '');  // nenhum cadastro inventado
    assert.equal(campo('livro_origem_1').value, '2');
    assert.equal(campo('folha_origem_1').value, '');
    // Segunda extra: transcrição.
    assert.equal(campo('tipo_origem_2').value, 'T');
    assert.equal(campo('numero_origem_2').value, '5.555');
    assert.equal(campo('origem_completa_hidden_2').value, 'T5.555');
    assert.equal(campo('cartorio_origem_nome_2').value, 'CRI DE OUTRA COMARCA');
    assert.equal(campo('livro_origem_2').value, '7');
    assert.equal(campo('folha_origem_2').value, '44');
    // Checkboxes de fim de cadeia renumerados para a posição das linhas.
    assert.equal(campo('fim_cadeia_1').value, '1');
    assert.equal(campo('fim_cadeia_2').value, '2');
    // A linha do A3 segue intacta.
    assert.equal(campo('origem_completa_hidden_0').value, 'T4321');
});

caso('sem extras o formulário não é tocado', () => {
    for (const extras of [undefined, []]) {
        const documento = montarDocumento(extras);
        const { erros } = rodarScripts(
            documento, ['origem_simples.js', 'ia_origens_adicionais.js'],
        );
        assert.deepEqual(erros, []);
        assert.equal(documento.container.querySelectorAll('.origem-item').length, 1);
    }
});

caso('origem sem tipo decide pelo prefixo do número; sem os dois fica em branco', () => {
    const documento = montarDocumento([
        { numero: 'T366', livro: 'C' },
        { numero: 'M42.718', cartorio: 'CRI SEM TIPO' },
        { cartorio: 'SÓ O CARTÓRIO' },
        { numero: '  77  ', tipo: 'outro' },
    ]);
    const { erros } = rodarScripts(
        documento, ['origem_simples.js', 'ia_origens_adicionais.js'],
    );

    assert.deepEqual(erros, []);
    const campo = (id) => documento.getElementById(id);
    assert.equal(campo('tipo_origem_1').value, 'T');
    assert.equal(campo('numero_origem_1').value, '366');
    assert.equal(campo('origem_completa_hidden_1').value, 'T366');
    assert.equal(campo('tipo_origem_2').value, 'M');
    assert.equal(campo('numero_origem_2').value, '42.718');
    assert.equal(campo('tipo_origem_3').value, '');
    assert.equal(campo('numero_origem_3').value, '');
    assert.equal(campo('cartorio_origem_nome_3').value, 'SÓ O CARTÓRIO');
    assert.equal(campo('origem_completa_hidden_3').value, '');
    assert.equal(campo('tipo_origem_4').value, '');
    assert.equal(campo('numero_origem_4').value, '77');
    assert.equal(campo('origem_completa_hidden_4').value, '');
});

console.log(`${casos} casos ok`);
