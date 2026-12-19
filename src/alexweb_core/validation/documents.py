"""Validação **estrutural** de CPF, CNPJ e CEP.

Estruturalmente válido significa que o formato e os dígitos verificadores conferem. **Não
significa que o documento exista, esteja ativo ou pertença a quem o informou**: isso só
pode ser confirmado em fontes oficiais.
"""

import re

_CPF = re.compile(r"^\d{3}\.?\d{3}\.?\d{3}-?\d{2}$")
# CNPJ numérico ou alfanumérico (Receita Federal, a partir de julho de 2026): 12 posições
# com letras maiúsculas ou dígitos e 2 dígitos verificadores numéricos.
_CNPJ = re.compile(r"^[0-9A-Z]{2}\.?[0-9A-Z]{3}\.?[0-9A-Z]{3}/?[0-9A-Z]{4}-?\d{2}$")
_CEP = re.compile(r"^\d{5}-?\d{3}$")


def _strip(text: str) -> str:
    return re.sub(r"[.\-/\s]", "", text)


def cpf_check_digits(base: str) -> str:
    """Dígitos verificadores dos 9 primeiros dígitos do CPF.

    Cada dígito é multiplicado por pesos decrescentes (10 a 2; depois 11 a 2, incluindo
    o primeiro verificador). Verificador = 11 − (soma mod 11), ou 0 se o resultado for 10
    ou 11.
    """
    digits = [int(c) for c in base]
    for size in (9, 10):
        total = sum(d * w for d, w in zip(digits, range(size + 1, 1, -1), strict=True))
        rest = total % 11
        digits.append(0 if rest < 2 else 11 - rest)
    return f"{digits[9]}{digits[10]}"


def is_valid_cpf(text: str) -> bool:
    """CPF com 11 dígitos (pontuado ou não), verificadores corretos e dígitos não todos iguais."""
    text = text.strip()
    if not _CPF.match(text):
        return False
    digits = _strip(text)
    if len(set(digits)) == 1:
        return False
    return cpf_check_digits(digits[:9]) == digits[9:]


def cnpj_check_digits(base: str) -> str:
    """Dígitos verificadores das 12 primeiras posições do CNPJ (numérico ou alfanumérico).

    O valor de cada caractere é o seu código ASCII menos 48 (``0``–``9`` valem 0–9, ``A``
    vale 17). Pesos 5,4,3,2,9,8,7,6,5,4,3,2 (depois 6,5,4,…, incluindo o primeiro
    verificador). Verificador = 11 − (soma mod 11), ou 0 se o resto for 0 ou 1.
    """
    values = [ord(c) - 48 for c in base]
    for weights in ((5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)):
        rest = sum(v * w for v, w in zip(values, weights, strict=True)) % 11
        values.append(0 if rest < 2 else 11 - rest)
    return f"{values[12]}{values[13]}"


def is_valid_cnpj(text: str) -> bool:
    """CNPJ com 14 posições (pontuado ou não), verificadores corretos e não todo repetido."""
    text = text.strip().upper()
    if not _CNPJ.match(text):
        return False
    chars = _strip(text)
    if len(set(chars)) == 1:
        return False
    return cnpj_check_digits(chars[:12]) == chars[12:]


def is_valid_cep(text: str) -> bool:
    """CEP com 8 dígitos (``12345-678`` ou ``12345678``), diferente de ``00000-000``.

    O CEP não tem dígito verificador: a validação é apenas de formato.
    """
    text = text.strip()
    return bool(_CEP.match(text)) and _strip(text) != "00000000"
