'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(
    __dirname, '..', '..', '..', 'static', 'dominial', 'js', 'area_br.js',
));

const casos = [
    ['remove milhar quando a vírgula confirma o decimal', '1.234,56', '1234,56'],
    ['remove milhar e mantém quatro casas decimais', '1.234,5678', '1234,5678'],
    ['remove milhar em mais de um ponto', '1.234.567', '1234567'],
    ['acrescenta uma casa quando remover zeros cria ambiguidade', '001,234', '1,2340'],
    ['acrescenta uma casa após remover zeros e milhar', '00012.345', '12,3450'],
    ['acrescenta uma casa após remover zeros e milhar mistos', '0.001,234', '1,2340'],
    ['remove zeros à esquerda sem criar ambiguidade', '007,5', '7,5'],
    ['mantém o ponto único ambíguo', '1.000', '1.000'],
];

for (const [nome, entrada, esperado] of casos) {
    const resultado = api.normalizarAreaPtBr(entrada);
    assert.equal(resultado, esperado, nome);
    console.log('ok -', nome);
}

for (const entrada of ['001,234', '00012.345', '0.001,234']) {
    const resultado = api.normalizarAreaPtBr(entrada);
    assert.equal(api.problemaAreaPtBr(resultado), '', entrada);
    console.log('ok - resultado normalizado sem problema:', entrada);
}

assert.equal(api.normalizarAreaPtBr('1.234,56789'), '1.234,56789');
console.log('ok - mantém entrada inválida para o parser rejeitar');
assert.match(api.problemaAreaPtBr('1.000'), /ambígua/);
console.log('ok - mantém ambiguidade do parser único');
