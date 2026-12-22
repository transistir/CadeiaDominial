'use strict';
// Casos das origens adicionais do documento (fase 3.5) na revisão, sobre o
// harness compartilhado (ia_origens_adicionais_harness.js): carrega o
// origem_simples.js REAL e o ia_origens_adicionais.js REAL, na ordem do
// template, contra um DOM mínimo com árvore de verdade — prova que as linhas
// extras nascem pelo MESMO mecanismo do botão "Adicionar Origem" e saem
// preenchidas com o que foi lido; sem extras, nada acontece.
// (Os casos da CARGA da página — evidência herdada, .error, foco — estão em
// ia_origens_adicionais_carregamento.test.js.)
const assert = require('node:assert/strict');

const { EXTRAS, montarDocumento, rodarScripts } = require(
    './ia_origens_adicionais_harness.js',
);

let casos = 0;
function caso(nome, funcao) {
    funcao();
    casos += 1;
    console.log('ok -', nome);
}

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
