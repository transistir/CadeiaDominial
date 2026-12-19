(function (global) {
  'use strict';

  // #396/#446 — validação segue a regra do backend. A normalização abaixo só
  // remove milhar já inequívoco e zeros à esquerda; entrada ambígua ou inválida
  // permanece como foi digitada para o parser único rejeitar.
  var CASAS = 4;

  function problemaAreaPtBr(valor) {
    var texto = String(valor == null ? '' : valor).trim().replace(/\u00a0/g, ' ');
    if (!texto) return '';
    if (/\s/.test(texto)) return 'Área inválida: não use espaços.';
    if (!/^[0-9.,]+$/.test(texto)) {
      return 'Área inválida: use apenas números e vírgula decimal (ex.: 150,5000).';
    }

    var inteiro, decimais, partes;
    var temVirgula = texto.indexOf(',') !== -1;
    var temPonto = texto.indexOf('.') !== -1;

    if (temVirgula && temPonto) {
      if (texto.lastIndexOf('.') > texto.lastIndexOf(',')) {
        return 'Área inválida: formato com ponto depois da vírgula não é aceito.';
      }
      partes = texto.split(',');
      if (partes.length !== 2) return 'Área inválida: mais de uma vírgula.';
      inteiro = partes[0];
      decimais = partes[1];
      if (!/^[0-9]{1,3}(\.[0-9]{3})+$/.test(inteiro)) {
        return 'Área inválida: separador de milhar fora de grupos de 3.';
      }
    } else if (temPonto) {
      partes = texto.split('.');
      if (partes.length !== 2) {
        if (!/^[0-9]{1,3}(\.[0-9]{3})+$/.test(texto)) {
          return 'Área inválida: separador de milhar fora de grupos de 3.';
        }
        if (texto.replace(/\./g, '').replace(/^0+/, '').length > 8) {
          return 'Área inválida: valor acima do limite da coluna de área.';
        }
        return '';
      }
      inteiro = partes[0];
      decimais = partes[1];
    } else if (temVirgula) {
      partes = texto.split(',');
      if (partes.length !== 2) return 'Área inválida: mais de uma vírgula.';
      inteiro = partes[0];
      decimais = partes[1];
    } else {
      if ((texto.replace(/^0+/, '') || '0').length > 8) {
        return 'Área inválida: valor acima do limite da coluna de área.';
      }
      return '';
    }

    if (!inteiro) return 'Área inválida: falta a parte inteira.';
    if (decimais.length > CASAS) return 'Área inválida: máximo de 4 casas decimais.';
    // `inteiro` no ramo misto ainda tem os pontos de milhar: contá-los
    // fazia `12.345.678,9` (8 dígitos) ser recusado como 10.
    if (((inteiro.replace(/\./g, '')).replace(/^0+/, '') || '0').length > 8) {
      return 'Área inválida: valor acima do limite da coluna de área.';
    }
    // `0.012` não é ambíguo: zero à esquerda não abre grupo de milhar.
    if (decimais.length === 3 && inteiro.length >= 1 && inteiro.length <= 3 &&
        inteiro.charAt(0) !== '0') {
      var comoDecimal = Number(inteiro + '.' + decimais).toFixed(CASAS);
      var comoMilhar = String(Number(inteiro + decimais));
      return 'Área ambígua: ' + texto + ' pode ser ' + comoDecimal +
        ' ha (decimal) ou ' + comoMilhar + ' ha (milhar). Digite ' +
        comoDecimal + ' ou ' + comoMilhar + ' para confirmar.';
    }
    return '';
  }

  function normalizarAreaPtBr(valor) {
    var texto = String(valor == null ? '' : valor).trim().replace(/\u00a0/g, ' ');
    if (!texto || problemaAreaPtBr(texto)) return texto;

    var inteiro, decimais = '';
    if (texto.indexOf(',') !== -1) {
      var comVirgula = texto.split(',');
      inteiro = comVirgula[0].replace(/\./g, '');
      decimais = comVirgula[1];
    } else if ((texto.match(/\./g) || []).length > 1) {
      inteiro = texto.replace(/\./g, '');
    } else {
      var semVirgula = texto.split('.');
      inteiro = semVirgula[0];
      decimais = semVirgula[1] || '';
    }

    inteiro = inteiro.replace(/^0+(?=\d)/, '');
    var candidato = inteiro + (decimais ? ',' + decimais : '');
    if (/^\d{1,3},\d{3}$/.test(candidato)) {
      candidato += '0';
    }
    return problemaAreaPtBr(candidato) ? texto : candidato;
  }

  global.problemaAreaPtBr = problemaAreaPtBr;
  global.normalizarAreaPtBr = normalizarAreaPtBr;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      problemaAreaPtBr: problemaAreaPtBr,
      normalizarAreaPtBr: normalizarAreaPtBr,
    };
  }
})(typeof window !== 'undefined' ? window : globalThis);
