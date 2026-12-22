'use strict';
// Executa o onsubmit INLINE do card "Extrair novamente" do upload digital
// (templates/dominial/upload_documento_digital.html) — o código renderizado
// chega pelo STDIN (o teste Python extrai o atributo da página e o passa;
// este arquivo NÃO é um harness autônomo como os *.test.js irmãos). O DOM é
// um punhado de objetos à mão: o que se prova é o COMPORTAMENTO prometido —
// segundo envio com o botão em voo sai sem confirm nem reenvio; cancelar
// sai sem desabilitar; aceitar desabilita e troca o texto.
const assert = require('node:assert/strict');
const codigo = require('node:fs').readFileSync(0, 'utf8');

function rodar(estado) {
    const botao = { disabled: estado.disabled, textContent: estado.texto };
    const form = {
        querySelector: (seletor) => (
            seletor === 'button' && estado.temBotao ? botao : null
        ),
    };
    const perguntas = [];
    const confirm = (texto) => { perguntas.push(texto); return estado.aceitar; };
    const resultado = new Function('confirm', codigo).call(form, confirm);
    return { resultado, perguntas, botao };
}

// 1. Segundo submit com o botão desabilitado: return false, SEM confirm.
{
    const r = rodar({
        disabled: true, texto: 'Extraindo…', aceitar: true, temBotao: true,
    });
    assert.equal(r.resultado, false);
    assert.deepEqual(r.perguntas, []);
    assert.equal(r.botao.disabled, true);
    assert.equal(r.botao.textContent, 'Extraindo…');
    console.log('ok - segundo envio com o botão em voo é cancelado sem novo confirm');
}

// 2. Cancelar o confirm: return false e o botão continua intocado.
{
    const r = rodar({
        disabled: false, texto: 'Extrair novamente', aceitar: false, temBotao: true,
    });
    assert.equal(r.resultado, false);
    assert.equal(r.perguntas.length, 1);
    assert.equal(r.botao.disabled, false);
    assert.equal(r.botao.textContent, 'Extrair novamente');
    console.log('ok - cancelar o confirm não desabilita o botão');
}

// 3. Aceitar: o envio segue (sem return false) e o botão vira "Extraindo…".
{
    const r = rodar({
        disabled: false, texto: 'Extrair novamente', aceitar: true, temBotao: true,
    });
    assert.notEqual(r.resultado, false);
    assert.equal(r.perguntas.length, 1);
    assert.equal(r.botao.disabled, true);
    assert.equal(r.botao.textContent, 'Extraindo…');
    console.log('ok - aceitar o confirm desabilita o botão e troca o texto');
}

// 4. Defensivo: sem botão no form, o `b &&` não quebra e o confirm segue.
{
    const r = rodar({
        disabled: false, texto: '', aceitar: true, temBotao: false,
    });
    assert.notEqual(r.resultado, false);
    assert.equal(r.perguntas.length, 1);
    console.log('ok - sem botão, o confirm segue sendo perguntado');
}

console.log('4 casos ok');
