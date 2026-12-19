'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(
    __dirname, '..', '..', '..', 'static', 'dominial', 'js', 'area_br.js',
));

const casos = [
    ['remove milhar quando a vírgula confirma o decimal', '1.234,56', '1234,56'],
    ['remove milhar em mais de um ponto', '1.234.567', '1234567'],
    ['remove zeros à esquerda', '007,5', '7,5'],
    ['mantém o ponto único ambíguo', '1.000', '1.000'],
];

for (const [nome, entrada, esperado] of casos) {
    assert.equal(api.normalizarAreaPtBr(entrada), esperado, nome);
    console.log('ok -', nome);
}

assert.equal(api.normalizarAreaPtBr('1.234,56789'), '1.234,56789');
console.log('ok - mantém entrada inválida para o parser rejeitar');
assert.match(api.problemaAreaPtBr('1.000'), /ambígua/);
console.log('ok - mantém ambiguidade do parser único');
