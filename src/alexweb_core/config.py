"""Parâmetros padrão do núcleo analítico.

Os valores aqui são convenções do projeto e podem ser ajustados pelo usuário
quando a interface oferecer essa opção.
"""

from dataclasses import dataclass

MEGABYTE = 1024 * 1024


@dataclass(frozen=True)
class ImportLimits:
    """Limites de segurança e de memória aplicados na importação de arquivos."""

    max_file_bytes: int = 25 * MEGABYTE
    """Tamanho máximo do arquivo enviado."""

    max_rows: int = 200_000
    """Quantidade máxima de registros (linhas de dados, sem o cabeçalho)."""

    max_columns: int = 500
    """Quantidade máxima de colunas."""

    max_uncompressed_bytes: int = 250 * MEGABYTE
    """Tamanho máximo do conteúdo descompactado de um arquivo XLSX (proteção contra zip bomb)."""


DEFAULT_LIMITS = ImportLimits()

DEFAULT_MISSING_TOKENS: tuple[str, ...] = ("NA", "N/A", "null", "None", "nan", "-")
"""Textos interpretados como valor ausente (comparação sem diferenciar maiúsculas e minúsculas).

Células vazias ou formadas apenas por espaços também são tratadas como ausentes, por padrão.
Valores sentinela como 0, 999 ou -1 nunca são tratados como ausentes automaticamente.
"""

CONFORMITY_THRESHOLD: float = 0.95
"""Proporção mínima de valores compatíveis para que um tipo seja sugerido automaticamente.

Abaixo desse limiar a coluna permanece como texto e o usuário pode escolher outro tipo;
os valores incompatíveis passam a ser apontados como não conformes.
"""
