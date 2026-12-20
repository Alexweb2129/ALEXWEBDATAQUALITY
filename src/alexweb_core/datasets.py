"""Bases de exemplo: referência clássica e dados sintéticos com problemas conhecidos.

- **Quarteto de Anscombe** (Anscombe, F. J., 1973, *Graphs in Statistical Analysis*,
  The American Statistician 27(1), 17–21; dados de domínio público): quatro conjuntos
  com média e variância praticamente iguais e distribuições muito diferentes. Mostra por
  que medidas resumo não dispensam gráficos.
- **Vendas fictícias**: gerador determinístico (mesma semente, mesma base) no formato
  brasileiro, com problemas de qualidade inseridos de propósito e em quantidade
  conhecida, usados nos testes e na demonstração do aplicativo.

Todos os nomes, CPFs e valores são fictícios.
"""

import csv
import datetime as dt
import io
import random

import pandas as pd

ANSCOMBE_X = (10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5)
ANSCOMBE = {
    "I": (
        ANSCOMBE_X,
        (8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68),
    ),
    "II": (
        ANSCOMBE_X,
        (9.14, 8.14, 8.74, 8.77, 9.26, 8.10, 6.13, 3.10, 9.13, 7.26, 4.74),
    ),
    "III": (
        ANSCOMBE_X,
        (7.46, 6.77, 12.74, 7.11, 7.81, 8.84, 6.08, 5.39, 8.15, 6.42, 5.73),
    ),
    "IV": (
        (8, 8, 8, 8, 8, 8, 8, 19, 8, 8, 8),
        (6.58, 5.76, 7.71, 8.84, 8.47, 7.04, 5.25, 12.50, 5.56, 7.91, 6.89),
    ),
}


def anscombe_quartet() -> pd.DataFrame:
    """Quarteto de Anscombe em formato largo: x1, y1, …, x4, y4 (11 linhas)."""
    columns = {}
    for number, (x, y) in enumerate(ANSCOMBE.values(), start=1):
        columns[f"x{number}"] = list(x)
        columns[f"y{number}"] = list(y)
    return pd.DataFrame(columns)


def anscombe_csv() -> bytes:
    """Quarteto de Anscombe como CSV brasileiro (``;`` e vírgula decimal)."""
    frame = anscombe_quartet()
    text = frame.to_csv(sep=";", index=False, decimal=",")
    return text.encode("utf-8")


# --- Vendas fictícias --------------------------------------------------------------------

SALES_ROWS = 300
SALES_SEED = 2024

_UFS = ("SP", "RJ", "MG", "BA", "PR", "RS", "PE", "CE", "SC", "GO")
_UF_WEIGHTS = (30, 14, 12, 8, 7, 7, 6, 6, 5, 5)
_CHANNELS = ("loja", "site", "app")
_SATISFACTION = ("ruim", "regular", "bom", "ótimo")
_NOTES = (
    "entrega agendada para a manhã",
    "embalagem para presente",
    "retirada na loja",
    "cliente pediu nota fiscal por e-mail",
    "troca de tamanho solicitada",
)

SALES_ISSUES = {
    "ausentes_uf": 9,
    "ausentes_satisfacao": 15,
    "data_inexistente": 1,
    "quantidade_negativa": 1,
    "valores_extremos": 2,
    "registros_duplicados": 3,
    "variantes_de_caixa": 4,
    "espacos_extras": 3,
    "data_em_outro_formato": 2,
    "cpf_invalido": 2,
}
"""Problemas inseridos na base de vendas, com a quantidade exata de cada um."""


def _cpf(rng: random.Random) -> str:
    """CPF fictício com dígitos verificadores válidos."""
    digits = [rng.randint(0, 9) for _ in range(9)]
    for size in (9, 10):
        total = sum(d * w for d, w in zip(digits, range(size + 1, 1, -1), strict=True))
        digits.append((total * 10 % 11) % 10)
    text = "".join(map(str, digits))
    return f"{text[:3]}.{text[3:6]}.{text[6:9]}-{text[9:]}"


def _money(value: float) -> str:
    return f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def sales_records(
    rows: int = SALES_ROWS, seed: int = SALES_SEED, issues: bool = True
) -> list[dict[str, str]]:
    """Registros de vendas fictícias, como texto, com os problemas de ``SALES_ISSUES``.

    Com ``issues=False``, devolve os mesmos registros antes da inserção dos problemas:
    comparar as duas versões mostra exatamente onde cada problema foi plantado.
    """
    rng = random.Random(seed)
    start = dt.date(2024, 1, 1)
    records = []
    for number in range(1, rows + 1):
        quantity = min(10, max(1, round(rng.lognormvariate(0.7, 0.6))))
        price = round(rng.lognormvariate(4.2, 0.7), 2)
        date = start + dt.timedelta(days=rng.randrange(366))
        records.append(
            {
                "id_pedido": str(number),
                "data_pedido": date.strftime("%d/%m/%Y"),
                "cliente_cpf": _cpf(rng),
                "uf": rng.choices(_UFS, _UF_WEIGHTS)[0],
                "canal": rng.choice(_CHANNELS),
                "quantidade": str(quantity),
                "preco_unitario": _money(price),
                "valor_total": _money(quantity * price),
                "pago": rng.choice(("sim", "sim", "sim", "não")),
                "satisfacao": rng.choices(_SATISFACTION, (1, 2, 4, 3))[0],
                "observacao": rng.choice(_NOTES) if rng.random() < 0.3 else "",
            }
        )

    if not issues:
        return records

    # Problemas de qualidade, em posições sorteadas sem repetição.
    positions = rng.sample(range(rows), sum(SALES_ISSUES.values()))
    take = iter(positions)
    for _ in range(SALES_ISSUES["ausentes_uf"]):
        records[next(take)]["uf"] = ""
    for _ in range(SALES_ISSUES["ausentes_satisfacao"]):
        records[next(take)]["satisfacao"] = "NA"
    records[next(take)]["data_pedido"] = "31/02/2024"
    records[next(take)]["quantidade"] = "-2"
    for extreme in (250_000.0, 480_000.0):  # erros de digitação típicos (zeros a mais)
        records[next(take)]["valor_total"] = _money(extreme)
    for _ in range(SALES_ISSUES["variantes_de_caixa"]):  # "Site", "LOJA"...
        record = records[next(take)]
        record["canal"] = record["canal"].upper() if rng.random() < 0.5 else record["canal"].title()
    for _ in range(SALES_ISSUES["espacos_extras"]):
        records[next(take)]["uf"] += " "  # "SP " (posições distintas: a UF está preenchida)
    for _ in range(SALES_ISSUES["data_em_outro_formato"]):  # ISO em vez de dd/mm/aaaa
        record = records[next(take)]
        day, month, year = record["data_pedido"].split("/")
        record["data_pedido"] = f"{year}-{month}-{day}"
    for _ in range(SALES_ISSUES["cpf_invalido"]):  # último dígito verificador trocado
        record = records[next(take)]
        last = int(record["cliente_cpf"][-1])
        record["cliente_cpf"] = record["cliente_cpf"][:-1] + str((last + 1) % 10)
    for _ in range(SALES_ISSUES["registros_duplicados"]):
        records.append(dict(records[next(take)]))
    return records


def sales_csv(rows: int = SALES_ROWS, seed: int = SALES_SEED) -> bytes:
    """Vendas fictícias como CSV brasileiro (``;``, vírgula decimal, UTF-8)."""
    records = sales_records(rows, seed)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(records[0]), delimiter=";", lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue().encode("utf-8")


SAMPLE_DATASETS = {
    "vendas_ficticias.csv": (
        "Vendas fictícias: 303 registros com problemas de qualidade conhecidos",
        sales_csv,
    ),
    "quarteto_de_anscombe.csv": (
        "Quarteto de Anscombe: base estatística clássica (1973)",
        anscombe_csv,
    ),
}
"""Bases oferecidas na importação: nome do arquivo → (descrição, gerador dos bytes)."""
