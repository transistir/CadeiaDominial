'use strict';
// Harness Node puro (sem dependências) das confirmações do JS da revisão:
// saída ("Sair da revisão"/"Cancelar"), "Extrair novamente" e "não lançar".
// Continuação de ocr_revisao_formulario.test.js, cortada para o limite de
// 400 linhas por arquivo — mesmo harness: o DOM é um punhado de objetos à
// mão, só o que o JS toca; o módulo exporta a API fora do navegador.
const assert = require('node:assert/strict');
const path = require('node:path');

const api = require(path.join(
    __dirname, '..', '..', '..', 'static', 'dominial', 'js', 'ocr_revisao_formulario.js',
));

class Falso {
    constructor(atributos = {}) {
        Object.assign(this, {
            value: '', id: '', textContent: '', hidden: false, className: '',
            disabled: false,
        }, atributos);
        this.filhos = []; this.parentNode = null;
        this.consultas = {}; this.attrs = {}; this.ouvintes = {};
        const eu = this; this.classes = new Set();
        this.classList = {
            add: (nome) => eu.classes.add(nome),
            remove: (nome) => eu.classes.delete(nome),
            contains: (nome) => eu.classes.has(nome),
        };
    }
    setAttribute(nome, valor) { this.attrs[nome] = String(valor); }
    getAttribute(nome) { return nome in this.attrs ? this.attrs[nome] : null; }
    addEventListener(tipo, funcao) { (this.ouvintes[tipo] = this.ouvintes[tipo] || []).push(funcao); }
    disparar(tipo, evento = {}) { (this.ouvintes[tipo] || []).forEach((f) => f(evento)); }
    querySelectorAll(seletor) { return this.consultas[seletor] || []; }
    querySelector(seletor) { return this.querySelectorAll(seletor)[0] || null; }
}

let casos = 0;
function caso(nome, funcao) {
    funcao();
    casos += 1;
    console.log('ok -', nome);
}

// --- Saída e "Extrair novamente" -----------------------------------------

caso('o link "Sair da revisão" do banner pergunta antes de sair', () => {
    const link = new Falso();
    const doc = { getElementById: (id) => (id === 'ia-sair-revisao' ? link : null) };
    const perguntas = [];
    const janela = {
        confirm: (texto) => { perguntas.push(texto); return false; },
    };

    api.ligarCancelamento(doc, janela);

    const impedidos = [];
    link.disparar('click', { preventDefault: () => impedidos.push(true) });
    assert.deepEqual(impedidos, [true]);
    assert.deepEqual(
        perguntas,
        ['Os atos não salvos serão perdidos. Deseja sair?'],
    );
});

caso('"Extrair novamente" pergunta antes de enviar o POST', () => {
    const form = new Falso();
    const doc = { getElementById: (id) => (id === 'ia-reextrair-form' ? form : null) };
    const perguntas = [];
    const janela = {
        confirm: (texto) => { perguntas.push(texto); return true; },
    };

    api.ligarReextrair(doc, janela);

    const impedidos = [];
    form.disparar('submit', { preventDefault: () => impedidos.push(true) });
    assert.deepEqual(impedidos, []);
    assert.deepEqual(perguntas, [
        'Extrair novamente? A extração atual será substituída: '
        + 'alterações não salvas e atos marcados como "não lançar" '
        + 'serão perdidos. Os atos já salvos não serão duplicados.',
    ]);
});

caso('confirmar o "Extrair novamente" desabilita o botão e um segundo envio não pergunta de novo', () => {
    const form = new Falso();
    const botao = new Falso({ textContent: 'Extrair novamente' });
    form.consultas = { 'button[type="submit"]': [botao] };
    const doc = { getElementById: (id) => (id === 'ia-reextrair-form' ? form : null) };
    let perguntas = 0;
    const janela = { confirm: () => { perguntas += 1; return true; } };

    api.ligarReextrair(doc, janela);

    form.disparar('submit', {});
    assert.equal(botao.disabled, true);
    assert.equal(botao.textContent, 'Extraindo…');

    // Botão desabilitado não gera novo submit no browser; um evento que
    // escapar é cancelado: sem reabrir o confirm, sem reenviar o POST.
    const impedidos = [];
    form.disparar('submit', { preventDefault: () => impedidos.push(true) });
    assert.deepEqual(impedidos, [true]);
    assert.equal(perguntas, 1);
});

caso('recusar o confirm do "Extrair novamente" fica na página com o botão habilitado', () => {
    const form = new Falso();
    const botao = new Falso({ textContent: 'Extrair novamente' });
    form.consultas = { 'button[type="submit"]': [botao] };
    const doc = { getElementById: (id) => (id === 'ia-reextrair-form' ? form : null) };
    const janela = { confirm: () => false };

    api.ligarReextrair(doc, janela);

    const impedidos = [];
    form.disparar('submit', { preventDefault: () => impedidos.push(true) });
    assert.deepEqual(impedidos, [true]);
    assert.equal(botao.disabled, false);
    assert.equal(botao.textContent, 'Extrair novamente');
});

caso('sem o form de reextração, o guardião não se liga', () => {
    const doc = { getElementById: () => null };
    const janela = { confirm: () => { throw new Error('não devia perguntar'); } };

    api.ligarReextrair(doc, janela);
});

console.log(`${casos} casos ok`);
