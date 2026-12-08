"""Estruturas de dados da importação."""

from dataclasses import dataclass, field
from enum import StrEnum

import pandas as pd

from alexweb_core.config import DEFAULT_MISSING_TOKENS


class FileFormat(StrEnum):
    """Formatos de arquivo aceitos."""

    CSV = "csv"
    XLSX = "xlsx"


class IngestionError(Exception):
    """Erro de importação com mensagem compreensível para o usuário.

    Attributes:
        code: identificador estável do erro (útil para testes e tradução).
        message: explicação em português, pronta para ser exibida.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ImportNotice:
    """Aviso gerado durante a importação. Não impede o uso da base."""

    code: str
    message: str


@dataclass(frozen=True)
class EncodingGuess:
    """Resultado da detecção de codificação de um arquivo de texto."""

    encoding: str
    reason: str


@dataclass(frozen=True)
class DelimiterGuess:
    """Resultado da detecção do separador de um arquivo CSV.

    Attributes:
        delimiter: separador escolhido.
        consistency: proporção de registros da amostra com o número de campos mais
            frequente (1,0 = todos os registros têm a mesma quantidade de campos).
        fields: número de campos mais frequente com esse separador.
    """

    delimiter: str
    consistency: float
    fields: int


@dataclass(frozen=True)
class SheetInfo:
    """Aba de uma pasta de trabalho do Excel."""

    name: str
    hidden: bool


@dataclass(frozen=True)
class ImportOptions:
    """Escolhas do usuário para a leitura do arquivo.

    Valores ``None`` significam "detectar automaticamente".
    """

    encoding: str | None = None
    delimiter: str | None = None
    sheet: str | None = None
    missing_tokens: tuple[str, ...] = DEFAULT_MISSING_TOKENS
    whitespace_as_missing: bool = True
    header_row: int | None = None
    """Posição (a partir de 0) da linha do cabeçalho; ``None`` detecta automaticamente."""
    drop_empty_rows: bool = True
    """Remove registros sem nenhum valor (linhas em branco entre os dados)."""
    drop_empty_columns: bool = False
    """Remove colunas sem nenhum valor. Desligado por padrão: uma coluna inteiramente
    vazia é um achado de qualidade (completude) e sua remoção deve ser uma escolha."""


@dataclass
class ImportResult:
    """Base importada e todas as informações sobre como ela foi lida.

    Todas as colunas de ``data`` são texto (``string``), com ``pd.NA`` nos valores
    ausentes. O reconhecimento de números, datas e demais tipos acontece numa etapa
    posterior, para que nenhuma informação seja perdida na leitura (por exemplo,
    zeros à esquerda de CPF e CEP).
    """

    data: pd.DataFrame
    file_name: str
    file_size: int
    file_format: FileFormat
    encoding: EncodingGuess | None = None
    delimiter: DelimiterGuess | None = None
    sheet: str | None = None
    sheets: list[SheetInfo] = field(default_factory=list)
    missing_by_token: dict[str, int] = field(default_factory=dict)
    notices: list[ImportNotice] = field(default_factory=list)
    header_row: int = 0
    """Posição (a partir de 0) da linha usada como cabeçalho."""
    top_rows: list[str] = field(default_factory=list)
    """Resumo das primeiras linhas do arquivo, para a escolha do cabeçalho."""
    empty_rows: int = 0
    """Registros sem nenhum valor encontrados (removidos ou não, conforme as opções)."""
    empty_columns: list[str] = field(default_factory=list)
    """Colunas sem nenhum valor encontradas (removidas ou não, conforme as opções)."""

    @property
    def n_rows(self) -> int:
        return len(self.data)

    @property
    def n_columns(self) -> int:
        return self.data.shape[1]

    @property
    def missing_cells(self) -> int:
        return int(self.data.isna().sum().sum())
