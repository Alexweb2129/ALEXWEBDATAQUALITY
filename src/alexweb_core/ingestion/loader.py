"""Ponto de entrada da importação: identifica o formato, lê e normaliza a base."""

from pathlib import PurePath

from alexweb_core.config import DEFAULT_LIMITS, ImportLimits
from alexweb_core.ingestion import excel_reader
from alexweb_core.ingestion.csv_reader import read_csv_text
from alexweb_core.ingestion.headers import normalize_headers
from alexweb_core.ingestion.missing import apply_missing_tokens
from alexweb_core.ingestion.models import (
    DelimiterGuess,
    EncodingGuess,
    FileFormat,
    ImportNotice,
    ImportOptions,
    ImportResult,
    IngestionError,
    SheetInfo,
)
from alexweb_core.ingestion.structure import empty_rows_and_columns, split_header, top_rows
from alexweb_core.ingestion.text import decode_text, detect_delimiter, detect_encoding

TEXT_EXTENSIONS = {".csv", ".txt", ".tsv"}
EXCEL_EXTENSIONS = {".xlsx"}
ACCEPTED_EXTENSIONS = TEXT_EXTENSIONS | EXCEL_EXTENSIONS

_ZIP_SIGNATURE = b"PK\x03\x04"
_OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # formato binário antigo do Office


def _mb(size: int) -> str:
    return f"{size / 1024 / 1024:.0f} MB"


def detect_format(file_name: str, data: bytes, limits: ImportLimits = DEFAULT_LIMITS) -> FileFormat:
    """Identifica o formato pelo conteúdo do arquivo, conferindo a extensão.

    O conteúdo prevalece sobre a extensão: um arquivo Excel renomeado para ``.csv``
    é lido como Excel.
    """
    extension = PurePath(file_name).suffix.lower()
    if not data:
        raise IngestionError("arquivo_vazio", "O arquivo está vazio.")
    if len(data) > limits.max_file_bytes:
        raise IngestionError(
            "arquivo_grande",
            f"O arquivo tem {_mb(len(data))}; o limite é {_mb(limits.max_file_bytes)}.",
        )
    if extension in {".xlsm", ".xlsb"}:
        raise IngestionError(
            "formato_nao_suportado",
            "Arquivos do Excel com macros ou em formato binário não são aceitos. "
            "Salve uma cópia como .xlsx e tente novamente.",
        )
    if data.startswith(_OLE_SIGNATURE) or extension == ".xls":
        raise IngestionError(
            "xls_antigo",
            "O formato Excel 97-2003 (.xls) não é suportado. "
            "Abra o arquivo no Excel e salve como .xlsx.",
        )
    if data.startswith(_ZIP_SIGNATURE):
        return FileFormat.XLSX
    if extension in EXCEL_EXTENSIONS:
        raise IngestionError(
            "xlsx_corrompido", "O arquivo Excel está danificado ou não é um .xlsx válido."
        )
    if extension not in TEXT_EXTENSIONS:
        raise IngestionError(
            "formato_nao_suportado",
            "Formato não suportado. Envie um arquivo CSV (.csv, .txt, .tsv) ou Excel (.xlsx).",
        )
    return FileFormat.CSV


def inspect_csv(data: bytes, encoding: str | None = None) -> tuple[EncodingGuess, DelimiterGuess]:
    """Detecta codificação e separador de um CSV, sem ler a base inteira."""
    guess = EncodingGuess(encoding, "escolhida pelo usuário") if encoding else detect_encoding(data)
    text = decode_text(data, guess.encoding)
    return guess, detect_delimiter(text)


def list_excel_sheets(data: bytes, limits: ImportLimits = DEFAULT_LIMITS) -> list[SheetInfo]:
    """Lista as abas de dados de um arquivo .xlsx."""
    return excel_reader.list_sheets(data, limits)


def load_file(
    file_name: str,
    data: bytes,
    options: ImportOptions | None = None,
    limits: ImportLimits = DEFAULT_LIMITS,
) -> ImportResult:
    """Importa um arquivo CSV ou XLSX.

    Etapas: identificação do formato → leitura como texto → nomes de colunas únicos →
    identificação de valores ausentes. Nenhum tipo de dado é inferido aqui.

    Raises:
        IngestionError: quando o arquivo não pode ser importado. A mensagem explica o
            motivo ao usuário.
    """
    options = options or ImportOptions()
    file_format = detect_format(file_name, data, limits)
    notices: list[ImportNotice] = []
    result_kwargs: dict = {}

    if file_format is FileFormat.CSV:
        encoding = (
            EncodingGuess(options.encoding, "escolhida pelo usuário")
            if options.encoding
            else detect_encoding(data)
        )
        text = decode_text(data, encoding.encoding)
        if options.delimiter:
            delimiter = DelimiterGuess(options.delimiter, 1.0, 0)
        else:
            delimiter = detect_delimiter(text)
            if delimiter.consistency < 0.9:
                notices.append(
                    ImportNotice(
                        "separador_incerto",
                        "O separador foi identificado com baixa confiança. Confira a prévia e, "
                        "se necessário, escolha o separador nas opções de leitura.",
                    )
                )
        grid, field_counts = read_csv_text(text, delimiter.delimiter, limits)
        result_kwargs = {"encoding": encoding, "delimiter": delimiter}
    else:
        if PurePath(file_name).suffix.lower() not in EXCEL_EXTENSIONS:
            notices.append(
                ImportNotice(
                    "extensao_divergente",
                    "O conteúdo do arquivo é de uma planilha Excel, apesar da extensão. "
                    "Ele foi lido como Excel.",
                )
            )
        sheets = excel_reader.list_sheets(data, limits)
        sheet = options.sheet or next((s.name for s in sheets if not s.hidden), sheets[0].name)
        grid, read_notices = excel_reader.read_sheet(data, sheet, limits)
        notices.extend(read_notices)
        field_counts = None
        result_kwargs = {"sheet": sheet, "sheets": sheets}

    header_row, raw_header, body, structure_notices = split_header(
        grid, options.header_row, field_counts
    )
    notices.extend(structure_notices)
    names, header_notices = normalize_headers(raw_header)
    notices.extend(header_notices)
    body.columns = names

    empty_rows, empty_columns = empty_rows_and_columns(body)
    n_empty_rows = int(empty_rows.sum())
    if n_empty_rows:
        if options.drop_empty_rows:
            body = body[~empty_rows].reset_index(drop=True)
            message = (
                f"{n_empty_rows} linha(s) totalmente vazia(s) entre os registros foram "
                "removidas. Para mantê-las, desmarque a opção em “Estrutura da tabela”."
            )
        else:
            message = (
                f"{n_empty_rows} registro(s) não têm nenhum valor preenchido (linhas em "
                "branco). Eles foram mantidos por sua escolha."
            )
        notices.append(ImportNotice("linhas_vazias", message))
    if empty_columns:
        listed = ", ".join(empty_columns[:8]) + (" …" if len(empty_columns) > 8 else "")
        if options.drop_empty_columns:
            body = body.drop(columns=empty_columns)
            message = f"{len(empty_columns)} coluna(s) sem nenhum valor foram removidas: {listed}."
        else:
            message = (
                f"{len(empty_columns)} coluna(s) não têm nenhum valor preenchido: {listed}. "
                "Elas foram mantidas e contarão como ausentes na avaliação de qualidade; "
                "remova-as em “Estrutura da tabela” se forem só espaçamento."
            )
        notices.append(ImportNotice("colunas_vazias", message))

    frame, missing_by_token = apply_missing_tokens(
        body, options.missing_tokens, options.whitespace_as_missing
    )
    if len(frame) == 0:
        notices.append(
            ImportNotice("sem_registros", "O arquivo contém apenas o cabeçalho, sem registros.")
        )

    return ImportResult(
        data=frame,
        file_name=file_name,
        file_size=len(data),
        file_format=file_format,
        missing_by_token=missing_by_token,
        notices=notices,
        header_row=header_row,
        top_rows=top_rows(grid),
        empty_rows=n_empty_rows,
        empty_columns=list(empty_columns),
        **result_kwargs,
    )
