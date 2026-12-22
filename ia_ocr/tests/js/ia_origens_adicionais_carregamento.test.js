'use strict';
// A carga da página de revisão COM origens extras, na ordem REAL dos scripts
// do template (origem_simples.js → ocr_revisao_formulario.js →
// ia_origens_adicionais.js) e com evidência anexada à linha 0 antes da
// clonagem — os três ajustes da re-visão:
//   - os selos de evidência da linha 0 não podem vazar para as extras
//     clonadas (o cloneNode copia os filhos já anexados);
//   - campos preenchidos não podem ficar marcados como .error (a validação
//     do início de matrícula roda no change do tipo);
//   - a criação programática não pode roubar o foco/rolagem da página
//     (adicionarOrigemSimples foca o select; o change foca o número) — o
//     clique manual continua focando.
const assert = require('node:assert/strict');

const {
    EXTRAS, FOCOS, montarDocumento, rodarScripts,
} = require('./ia_origens_adicionais_harness.js');

const ORDEM_DO_TEMPLATE = [
    'origem_simples.js', 'ocr_revisao_formulario.js', 'ia_origens_adicionais.js',
];

// Evidência da PRIMEIRA origem, como o prefill publica para os campos da
// linha 0 — o ocr_revisao_formulario.js anexa os selos ANTES de o
// ia_origens_adicionais.js clonar a linha.
const EVIDENCIAS_DA_LINHA_0 = {
    'tipo_origem[0]': { pagina: 1, trecho: 'Transcrição nº 4321' },
    'numero_origem[0]': { pagina: 1, trecho: 'livro 3, folha 12' },
};

let casos = 0;
function caso(nome, funcao) {
    funcao();
    casos += 1;
    console.log('ok -', nome);
}

const itemDaLinha = (documento, indice) =>
    documento.querySelector(`[data-origem-index="${indice}"]`);

const selos = (documento, indice) =>
    itemDaLinha(documento, indice)
        .querySelectorAll('.ia-evidencia-selo, .ia-evidencia-detalhe');

caso('linhas extras não herdam os selos de evidência da linha 0', () => {
    const documento = montarDocumento(EXTRAS, EVIDENCIAS_DA_LINHA_0);
    const { erros } = rodarScripts(documento, ORDEM_DO_TEMPLATE);

    assert.deepEqual(erros, []);
    // Linha 0 mantém os SEUS selos e detalhes (um par por campo com evidência).
    assert.equal(selos(documento, 0).length, 4);
    // As extras não têm nenhum selo/detalhe herdado da clonagem.
    for (const indice of [1, 2]) {
        assert.equal(selos(documento, indice).length, 0, `linha ${indice}`);
    }
    // Nada sobrou solto: só os 2 pares da linha 0 no documento inteiro.
    assert.equal(documento.querySelectorAll('.ia-evidencia-selo').length, 2);
    assert.equal(documento.querySelectorAll('.ia-evidencia-detalhe').length, 2);
    assert.equal(FOCOS.length, 0);
});

caso('campos preenchidos não ficam marcados como .error', () => {
    const documento = montarDocumento(EXTRAS);
    const { erros } = rodarScripts(documento, ORDEM_DO_TEMPLATE);

    assert.deepEqual(erros, []);
    for (const indice of [1, 2]) {
        for (const campo of ['tipo_origem_', 'numero_origem_']) {
            assert.equal(
                documento.getElementById(campo + indice).classes.has('error'),
                false,
                `${campo}${indice}`,
            );
        }
    }
    // Preenchidos antes da validação do change: valores e hiddens corretos,
    // com o ponto de milhar preservado.
    assert.equal(documento.getElementById('tipo_origem_1').value, 'M');
    assert.equal(documento.getElementById('numero_origem_1').value, '06.378');
    assert.equal(documento.getElementById('origem_completa_hidden_1').value, 'M06.378');
    assert.equal(documento.getElementById('origem_completa_hidden_2').value, 'T5.555');
});

caso('carga programática não foca nada; clique manual continua focando', () => {
    const documento = montarDocumento(EXTRAS);
    const { contexto, erros } = rodarScripts(documento, ORDEM_DO_TEMPLATE);

    assert.deepEqual(erros, []);
    assert.deepEqual(FOCOS.slice(), [], 'nenhum .focus() ao carregar com extras');
    assert.equal(FOCOS.length, 0);

    // Clique manual no "Adicionar Origem": o foco do select novo continua.
    FOCOS.length = 0;
    contexto.window.adicionarOrigemSimples();
    assert.deepEqual(FOCOS.slice(), ['tipo_origem_3']);

    // Trocar o tipo à mão continua focando o número.
    const tipo = documento.getElementById('tipo_origem_3');
    tipo.value = 'M';
    tipo.dispatchEvent(new contexto.Event('change', { bubbles: true }));
    assert.deepEqual(FOCOS.slice(), ['tipo_origem_3', 'numero_origem_3']);
});

console.log(`${casos} casos ok`);
