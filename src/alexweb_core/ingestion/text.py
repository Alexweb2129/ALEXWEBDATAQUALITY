"""Detecção de codificação e de separador em arquivos de texto (CSV).

Metodologia de codificação (determinística, na ordem):

1. Assinatura BOM no início do arquivo (UTF-8 ou UTF-16).
2. Decodificação estrita em UTF-8: textos não ASCII só são UTF-8 válido por acaso
   com probabilidade muito baixa, então o sucesso é um indício forte.
3. Windows-1252 (cp1252): padrão das exportações do Excel em português no Windows.
4. ISO-8859-1 (latin-1): decodifica qualquer sequência de bytes; último recurso.

Metodologia de separador: para cada candidato, a amostra é lida como CSV (respeitando
aspas) e mede-se a proporção de registros com o número de campos mais frequente.
Vence o separador que produz a estrutura mais estável com pelo menos dois campos.
Empates são resolvidos pela ordem de prioridade: ponto e vírgula, vírgula, tabulação
e barra vertical. O ponto e vírgula vem primeiro porque é o padrão brasileiro, já que
a vírgula é usada como separador decimal.
"""

import csv
import io
from collections import Counter

from alexweb_core.ingestion.models import DelimiterGuess, EncodingGuess, IngestionError

CANDIDATE_DELIMITERS: tuple[str, ...] = (";", ",", "\t", "|")

DELIMITER_LABELS: dict[str, str] = {
    ";": "Ponto e vírgula ( ; )",
    ",": "Vírgula ( , )",
    "\t": "Tabulação",
    "|": "Barra vertical ( | )",
}

ENCODING_LABELS: dict[str, str] = {
    "utf-8": "UTF-8",
    "utf-8-sig": "UTF-8 com BOM",
    "cp1252": "Windows-1252 (ANSI)",
    "latin-1": "ISO-8859-1 (Latin-1)",
    "utf-16": "UTF-16",
    "cp850": "DOS (CP850)",
}

_SAMPLE_BYTES = 64 * 1024
_SAMPLE_RECORDS = 50


def detect_encoding(data: bytes) -> EncodingGuess:
    """Detecta a codificação de um arquivo de texto."""
    if data.startswith(b"\xef\xbb\xbf"):
        return EncodingGuess("utf-8-sig", "assinatura BOM de UTF-8 encontrada")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return EncodingGuess("utf-16", "assinatura BOM de UTF-16 encontrada")
    try:
        data.decode("utf-8")
        return EncodingGuess("utf-8", "o conteúdo é UTF-8 válido")
    except UnicodeDecodeError:
        pass
    try:
        data.decode("cp1252")
        return EncodingGuess(
            "cp1252",
            "o conteúdo não é UTF-8; adotado o padrão do Windows, comum em arquivos do Excel",
        )
    except UnicodeDecodeError:
        return EncodingGuess("latin-1", "nenhuma codificação específica reconhecida")


def decode_text(data: bytes, encoding: str) -> str:
    """Converte bytes em texto, falhando com mensagem clara se a codificação não servir."""
    if not encoding.lower().startswith("utf-16") and b"\x00" in data[:8192]:
        raise IngestionError(
            "arquivo_binario",
            "O arquivo não parece ser um texto (CSV). Verifique se o formato está correto.",
        )
    try:
        text = data.decode(encoding)
    except (UnicodeDecodeError, LookupError) as exc:
        raise IngestionError(
            "codificacao_invalida",
            f"Não foi possível ler o arquivo com a codificação {ENCODING_LABELS.get(encoding, encoding)}. "
            "Escolha outra codificação nas opções de leitura.",
        ) from exc
    return text.removeprefix("﻿")


def _field_counts(sample: str, delimiter: str) -> list[int]:
    reader = csv.reader(io.StringIO(sample), delimiter=delimiter)
    counts: list[int] = []
    try:
        for row in reader:
            if row:
                counts.append(len(row))
            if len(counts) >= _SAMPLE_RECORDS:
                break
    except csv.Error:
        return []
    return counts


def detect_delimiter(text: str) -> DelimiterGuess:
    """Detecta o separador de campos de um texto CSV."""
    sample = text[:_SAMPLE_BYTES]
    if len(text) > _SAMPLE_BYTES and "\n" in sample:
        sample = sample[: sample.rindex("\n")]

    best: DelimiterGuess | None = None
    for delimiter in CANDIDATE_DELIMITERS:
        counts = _field_counts(sample, delimiter)
        if not counts:
            continue
        fields, frequency = Counter(counts).most_common(1)[0]
        if fields < 2:
            continue
        guess = DelimiterGuess(delimiter, frequency / len(counts), fields)
        if best is None or guess.consistency > best.consistency:
            best = guess

    # Nenhum candidato separou campos: o arquivo tem uma única coluna.
    return best or DelimiterGuess(",", 1.0, 1)
