"""Área lida no documento → hectares com 4 casas (#373).

Decisão de produto (Hiure, 21/11/2026): a área é sempre persistida em
**hectares com 4 casas decimais**, arredondando com ``ROUND_HALF_UP`` (não
é o *banker's rounding* do ``Decimal`` padrão).

O parser não procura "o primeiro número": extrai **pares número+unidade**
(``120,00 m²``, ``169 hectares``, ``9 ares``, ``40 ca.``) e só converte
quando a expressão inteira é inequívoca:

- ``m²``/``m2`` → divide por 10.000;
- ``ha``/``ha.``/``has``/``há``/``hectare(s)`` → valor como está;
- composto ``"<N> hectares, <A> ares e <C> centiares"`` (``ha``/``a``/``ca``)
  → ``N + A/100 + C/10000``; ``A`` e ``C`` só valem de 0 a 99 e, no
  composto, o ponto de ``N`` é milhar (``1.069 hectares`` → 1069);
- composto ``"<N> ha e <M> m²"`` (regra do dono, extração real T3046) →
  ``N + M/10000`` (``12 ha e 5.000 m²`` → 12,5000 ha); os dois números
  seguem a regra do composto (ponto de milhar, vírgula decimal) e o enum
  do A3 só pode ser ``ha`` ou vazio;
- ``alqueires`` (falta o fator aprovado), unidade ausente, zero, negativo,
  número fora do par ou dois pares → ``None``.

Número pt-BR estrito: com vírgula o ponto é milhar em grupos de 3 (primeiro
grupo de 1 a 3 dígitos); sem vírgula, ponto agrupando 3 em 3 é **ambíguo**
(milhar ou decimal) e devolve ``None``; mais de um separador do mesmo tipo,
vírgula solta e texto vazio também. O número precisa começar fora de letra
(``l20``/``O50`` não são número) e não pode começar em separador decimal
(``,5``/``.5``): o separador sem parte inteira é OCR quebrado. Dígito não
ASCII (``１``, ``١``) no texto também recusa a conversão — ``[0-9]`` do
regex só garantiria o sufixo ASCII. A sobra fora do par/composto só pode ser
espaço, pontuação ou palavra sem dígito nem unidade: ``120 m²/ha``,
``169 ha, 9 a e quarenta ca``, ``169 ha e nove a`` e ``169 ha e 9 are``
(singular ``are`` não é consumido pelo composto) são ambíguos. O ``a``
logo antes do número é preposição (``equivalente a 12,50 ha``), não ares.
Unidade do texto divergente do enum do A3 devolve ``None``. O
``normalized`` do A3, quando informado, é só conferência: o valor gravado
vem sempre do texto. Em ``hectares_confirmados`` o canônico já está em
hectares e a conferência é por **igualdade após quantizar**; nos demais
caminhos (``m²``, unidade ausente, composto) ``converter_para_hectares``
compara com tolerância de meio quantum. Divergência devolve ``None``: quem
chama trata como pendência do revisor, nunca como zero. As funções não
levantam exceção — dado de OCR é entrada hostil.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext

from .area_ha_padroes import (
    _ALQUEIRE,
    _COMPOSTO,
    _COMPOSTO_HA_M2,
    _DIGITO,
    _MENOS,
    _PAR,
    _PREPOSICAO_A,
    _UNIDADE_NA_SOBRA,
    _codigo_da_unidade,
    _unidade_do_enum,
)

CASAS_DECIMAIS = 4
_QUANTUM = Decimal('0.0001')
_MAXIMO = Decimal('99999999.9999')
_M2_POR_HA = Decimal(10000)
_ARES_POR_HA = Decimal(100)
_CENTIARES_POR_HA = Decimal(10000)
# Mantida: `_bate_com_normalizado` (via `converter_para_hectares` com
# `normalizado`) ainda compara com tolerância; `hectares_confirmados` usa
# igualdade pós-quantização.
_TOLERANCIA = Decimal('0.00005')
# O A3 pode trazer o próprio valor em notação científica ("1E+5"). É número
# de máquina, não prosa pt-BR: só confirma o canônico quando é o mesmo valor.
_NUMERO_CIENTIFICO = re.compile(r'[+-]?[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+')


def converter_para_hectares(raw, unidade, normalizado=None):
    """Converte a área lida para ``Decimal`` em ha (4 casas), ou ``None``.

    ``raw`` é o texto do documento, ``unidade`` o enum do A3
    (``'ha'``/``'m2'``/``'alqueires'``/``None``...) e ``normalizado`` o
    ``normalized`` numérico do A3, quando houver: o valor convertido precisa
    bater com ele. Devolve ``None`` sempre que a conversão não é inequívoca —
    o chamador marca a pendência e deixa o revisor decidir. Nunca levanta
    exceção.
    """
    try:
        # A quantização também fica dentro da proteção: um número com mais
        # dígitos que a precisão do contexto estoura ``InvalidOperation``.
        return _normalizar(_converter(raw, unidade, normalizado))
    except (ArithmeticError, TypeError, ValueError):
        return None


def quantizar_hectares(valor):
    """Valor do A3 em hectares → texto com no máximo 4 casas, ou ``None``.

    Só reescreve quando o valor tem mais de 4 casas (o campo do formulário
    recusa o excedente, sem pendência que explique); o que já cabe volta em
    **notação fixa** (``'1E+5'`` → ``'100000'``), sem ``E``/``e`` e sem
    inventar casas.
    """
    try:
        numero = _decimal_do_normalizado(valor)
        if numero is None:
            return None
        expoente = numero.as_tuple().exponent
        if isinstance(expoente, int) and expoente >= -CASAS_DECIMAIS:
            return format(numero, 'f')
        with localcontext() as contexto:
            contexto.prec = 50
            quantizado = numero.quantize(_QUANTUM, rounding=ROUND_HALF_UP)
        return f'{quantizado:.4f}'
    except (ArithmeticError, TypeError, ValueError):
        return None


def hectares_confirmados(raw, normalizado):
    """``normalized`` do A3 em ha, quantizado e conferido com o texto.

    Regras (#373, 3ª revisão):

    - canônico não numérico, ``<= 0`` ou acima do limite (conferido
      **antes** de quantizar, para o arredondamento não trazer um valor
      fora do campo para dentro) → ``None``;
    - ``raw`` vazio/nulo: não há o que confrontar → o canônico quantizado;
    - ``raw`` presente: **só** vale quando converte de forma inequívoca
      (``converter_para_hectares``) e o valor convertido, quantizado com
      ``ROUND_HALF_UP``, é **igual** ao canônico quantizado. A exceção é o
      próprio valor em notação científica (``'1E+5'``): é número de
      máquina, não prosa pt-BR, e confirma o canônico por igualdade;
    - texto ilegível/ambíguo **não** é "consertado" pelo canônico: vira
      pendência do revisor (``None``).
    """
    canonico = _decimal_do_normalizado(normalizado)
    if canonico is None or canonico <= 0 or canonico > _MAXIMO:
        # O limite vale para o canônico original: um valor acima do campo
        # não pode entrar só porque arredonda para dentro dele.
        return None
    quantizado = quantizar_hectares(normalizado)
    if quantizado is None:
        return None
    esperado = _decimal_do_normalizado(quantizado)
    if esperado is None or esperado <= 0:
        return None
    if not isinstance(raw, str) or not raw.strip():
        return quantizado
    try:
        convertido = _normalizar(_converter(raw, 'ha', None))
        if convertido is None and _NUMERO_CIENTIFICO.fullmatch(raw.strip()):
            convertido = _normalizar(_decimal_do_normalizado(raw.strip()))
        if convertido is None or convertido != esperado:
            return None
    except (ArithmeticError, TypeError, ValueError):
        return None
    return quantizado


def _converter(raw, unidade, normalizado):
    if not isinstance(raw, str):
        return None
    texto = raw.strip()
    if not texto:
        return None
    if any(caractere.isdecimal() and not caractere.isascii()
           for caractere in texto):
        # Dígito de outro alfabeto ("１２０", "١٢٠"): [0-9] casaria só o
        # sufixo ASCII e inventaria um valor. O "²" de m² não é isdecimal.
        return None
    codigo = _unidade_do_enum(unidade)
    if codigo == 'alqueires' or _ALQUEIRE.search(texto):
        # Sem fator aprovado: converter seria inventar unidade.
        return None
    with localcontext() as contexto:
        contexto.prec = 50
        composto = _COMPOSTO.search(texto)
        if composto is not None:
            return _hectares_do_composto(
                texto, composto, codigo, normalizado,
            )
        composto_m2 = _COMPOSTO_HA_M2.search(texto)
        if composto_m2 is not None:
            return _hectares_do_composto_ha_m2(
                texto, composto_m2, codigo, normalizado,
            )
        pares = list(_PAR.finditer(texto))
        if len(pares) != 1:
            # Nenhum par ou mais de um (duas unidades diferentes): ambíguo.
            return None
        return _hectares_do_par(texto, pares[0], codigo, normalizado)


def _hectares_do_composto(texto, composto, codigo, normalizado):
    """``N hectares, A ares e C centiares`` → hectares."""
    if codigo not in (None, 'ha'):
        return None
    hectares = _numero_composto(composto.group('hectares'))
    ares = _numero(composto.group('ares'))
    texto_centiares = composto.group('centiares')
    centiares = _numero(texto_centiares) if texto_centiares else Decimal(0)
    if hectares is None or ares is None or centiares is None:
        return None
    if not (0 <= ares <= 99 and 0 <= centiares <= 99):
        return None
    if _sobra_unidade(texto, composto) or _tem_menos(texto, composto.end()):
        return None
    valor = (
        hectares
        + ares / _ARES_POR_HA
        + centiares / _CENTIARES_POR_HA
    )
    if not _bate_com_normalizado(normalizado, valor, 'ha'):
        return None
    return valor


def _hectares_do_composto_ha_m2(texto, composto, codigo, normalizado):
    """``N ha e M m²`` → ``N + M/10000`` (regra do dono, T3046).

    Os dois números usam a leitura do composto (ponto de milhar:
    ``1.069 ha e 5.000 m²`` → 1069,5 ha). ``m²`` no enum do A3 diverge do
    ``ha`` do texto e recusa, como no composto ha/a/ca. Limites também
    espelham o ha/a/ca: ``N`` tem de ser inteiro e ``0 <= M < 10.000`` —
    "12,5 ha, 125.000 m²" (mesma área repetida em outra unidade) dobraria
    a soma e "12,5 ha e 5.000 m²" somaria partes que se sobrepõem.
    """
    if codigo not in (None, 'ha'):
        return None
    hectares = _numero_composto(composto.group('hectares'))
    metros = _numero_composto(composto.group('metros'))
    if hectares is None or metros is None:
        return None
    if hectares != hectares.to_integral_value() or not (
        0 <= metros < _M2_POR_HA
    ):
        return None
    if _sobra_unidade(texto, composto) or _tem_menos(texto, composto.end()):
        return None
    valor = hectares + metros / _M2_POR_HA
    if not _bate_com_normalizado(normalizado, valor, 'ha'):
        return None
    return valor


def _hectares_do_par(texto, par, codigo, normalizado):
    """Par único ``N ha``/``N m²`` → hectares; ares/centiares/alqueires → None."""
    if _tem_menos(texto, par.end()) or _sobra_unidade(texto, par):
        return None
    numero = _numero(par.group('numero'))
    if numero is None:
        return None
    do_texto = _codigo_da_unidade(par.group('unidade'))
    if do_texto not in ('ha', 'm2'):
        return None
    if codigo is not None and codigo != do_texto:
        return None
    valor = numero / _M2_POR_HA if do_texto == 'm2' else numero
    if not _bate_com_normalizado(normalizado, valor, do_texto):
        return None
    return valor


def _sobra_unidade(texto, achado):
    """Fora do par/composto: dígito, unidade ou ``/`` → expressão ambígua.

    O ``a`` isolado que termina o texto imediatamente antes do número é
    preposição ("equivalente a 12,50 ha") e sai antes do teste. Qualquer
    outro ``a`` sem ponto na sobra é ares ("169 ha e nove a" → ambíguo).
    """
    antes = texto[:achado.start()]
    preposicao = _PREPOSICAO_A.search(antes)
    if preposicao is not None:
        antes = antes[:preposicao.start()]
    resto = antes + texto[achado.end():]
    return (
        bool(_DIGITO.search(resto))
        or '/' in resto
        or bool(_UNIDADE_NA_SOBRA.search(resto))
    )


def _tem_menos(texto, fim):
    """``-``/``−`` no trecho numérico ou antes dele → sinal, nunca absoluto."""
    return bool(_MENOS.search(texto[:fim]))


def _bate_com_normalizado(normalizado, valor, codigo):
    """Sem ``normalized`` numérico não há confronto; divergência → não bate."""
    esperado = _decimal_do_normalizado(normalizado)
    if esperado is None:
        return True
    if codigo == 'm2':
        esperado = esperado / _M2_POR_HA
    return abs(esperado - valor) <= _TOLERANCIA


def _numero_composto(texto):
    """Hectares do composto: ponto é milhar; vírgula é decimal."""
    if ',' in texto:
        return _numero(texto)
    if '.' in texto:
        grupos = texto.split('.')
        if not 1 <= len(grupos[0]) <= 3:
            return None
        if any(len(grupo) != 3 for grupo in grupos[1:]):
            return None
        return Decimal(''.join(grupos))
    return Decimal(texto) if texto.isdigit() else None


def _numero(texto):
    """Número pt-BR → ``Decimal``; formato ambíguo/inválido → ``None``.

    Com vírgula, o ponto é separador de milhar e precisa agrupar de 3 em 3,
    com o primeiro grupo de 1 a 3 dígitos (``"12.345,67"``). Sem vírgula,
    ponto agrupando 3 em 3 (``"1.234"``) é ambíguo — milhar ou decimal —
    e devolve ``None``; ponto com outra quantidade de casas é decimal.
    """
    if not isinstance(texto, str):
        return None
    texto = texto.strip()
    if not texto:
        return None
    if ',' in texto:
        if texto.count(',') != 1:
            return None
        inteira, _, fracionaria = texto.partition(',')
        if not inteira or not fracionaria or not fracionaria.isdigit():
            return None
        if '.' in inteira:
            grupos = inteira.split('.')
            if not 1 <= len(grupos[0]) <= 3:
                return None
            if any(len(grupo) != 3 for grupo in grupos[1:]):
                return None
            inteira = ''.join(grupos)
        if not inteira.isdigit():
            return None
        canonico = f'{inteira}.{fracionaria}'
    elif '.' in texto:
        if texto.count('.') != 1:
            return None
        inteira, _, fracionaria = texto.partition('.')
        if not inteira.isdigit() or not fracionaria.isdigit():
            return None
        if len(fracionaria) == 3 and len(inteira) <= 3:
            return None
        canonico = texto
    else:
        if not texto.isdigit():
            return None
        canonico = texto
    try:
        numero = Decimal(canonico)
    except ArithmeticError:
        return None
    return numero if numero.is_finite() else None


def _decimal_do_normalizado(valor):
    """``normalized`` do A3 → ``Decimal``; não numérico/ausente → ``None``."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, Decimal):
        numero = valor
    elif isinstance(valor, (int, float)):
        numero = Decimal(str(valor))
    elif isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return None
        try:
            numero = Decimal(texto)
        except ArithmeticError:
            return None
    else:
        return None
    return numero if numero.is_finite() else None


def _normalizar(numero):
    """4 casas, ``ROUND_HALF_UP``; zero/negativo/fora do campo → ``None``."""
    if numero is None or not numero.is_finite():
        return None
    with localcontext() as contexto:
        contexto.prec = 50
        hectare = numero.quantize(_QUANTUM, rounding=ROUND_HALF_UP)
    if hectare <= 0 or hectare > _MAXIMO:
        return None
    return hectare
