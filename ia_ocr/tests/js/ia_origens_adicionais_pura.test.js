'use strict';
// Parte PURA do JS das origens adicionais (fase 3.5), sem DOM: a divisão
// tipo/número da origem lida e a leitura tolerante do JSON da página.
// (Arquivo irmão existe para o limite de 400 linhas, como em
// ocr_revisao_formulario_confirmacoes.test.js.)
const assert = require('node:assert/strict');
const path = require('node:path');

const api = require(path.join(
    __dirname, '..', '..', '..', 'static', 'dominial', 'js', 'ia_origens_adicionais.js',
));

let casos = 0;
function caso(nome, funcao) {
    funcao();
    casos += 1;
    console.log('ok -', nome);
}

caso('dividirTipoNumero: tipo do payload vence e o prefixo sai do número', () => {
    assert.deepEqual(
        api.dividirTipoNumero({ numero: '06.378', tipo: 'matricula' }),
        { tipo: 'M', numero: '06.378' },
    );
    assert.deepEqual(
        api.dividirTipoNumero({ numero: 'T5.555', tipo: 'transcricao' }),
        { tipo: 'T', numero: '5.555' },
    );
    assert.deepEqual(
        api.dividirTipoNumero({ numero: 'M42.718', tipo: 'transcricao' }),
        { tipo: 'M', numero: '42.718' },  // prefixo vence o tipo divergente
    );
    assert.deepEqual(
        api.dividirTipoNumero({ numero: '366' }),
        { tipo: '', numero: '366' },
    );
    assert.deepEqual(
        api.dividirTipoNumero({ numero: ' m7 ' }),
        { tipo: 'M', numero: '7' },
    );
    assert.deepEqual(
        api.dividirTipoNumero({}),
        { tipo: '', numero: '' },
    );
    assert.deepEqual(
        api.dividirTipoNumero({ numero: null, tipo: 'matricula' }),
        { tipo: 'M', numero: '' },
    );
});

caso('lerOrigens: JSON ausente, vazio ou inválido não quebra a página', () => {
    const no = (texto) => ({ textContent: texto });
    assert.deepEqual(api.lerOrigens({ getElementById: () => null }), []);
    assert.deepEqual(api.lerOrigens({ getElementById: () => no('[]') }), []);
    assert.deepEqual(api.lerOrigens({ getElementById: () => no('não é json') }), []);
    assert.deepEqual(api.lerOrigens({ getElementById: () => no('"string"') }), []);
    assert.deepEqual(
        api.lerOrigens({ getElementById: () => no('[{"numero":"1"}]') }),
        [{ numero: '1' }],
    );
});

console.log(`${casos} casos ok`);
