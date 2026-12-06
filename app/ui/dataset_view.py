"""Exibição de uma base importada: indicadores, prévia, colunas e valores ausentes."""

import pandas as pd
import streamlit as st

from alexweb_core.ingestion import DELIMITER_LABELS, ENCODING_LABELS, FileFormat, ImportResult

PREVIEW_ROWS = 100
MISSING_STYLE = "color: #6B7079; font-style: italic"


def fmt_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def fmt_size(size: int) -> str:
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB".replace(".", ",")
    return f"{size / 1024 / 1024:.1f} MB".replace(".", ",")


def import_summary(result: ImportResult) -> None:
    total_cells = result.n_rows * result.n_columns
    share = result.missing_cells / total_cells if total_cells else 0
    cols = st.columns(4)
    cols[0].metric("Registros", fmt_int(result.n_rows))
    cols[1].metric("Colunas", fmt_int(result.n_columns))
    cols[2].metric(
        "Valores ausentes",
        f"{fmt_int(result.missing_cells)} ({share:.1%})".replace(".", ","),
        help="Quantidade de células ausentes e percentual sobre o total de células.",
    )
    cols[3].metric("Tamanho do arquivo", fmt_size(result.file_size))

    if result.file_format is FileFormat.CSV:
        details = (
            f"CSV · codificação {ENCODING_LABELS.get(result.encoding.encoding, result.encoding.encoding)}"
            f" · separador {DELIMITER_LABELS.get(result.delimiter.delimiter)}"
        )
    else:
        details = f"Excel · aba **{result.sheet}** de {len(result.sheets)}"
    st.caption(details)


def dataset_details(result: ImportResult) -> None:
    preview_tab, columns_tab, missing_tab = st.tabs(["Prévia", "Colunas", "Valores ausentes"])
    with preview_tab:
        if result.n_rows:
            preview_rows = result.data.head(PREVIEW_ROWS)
            missing_mask = preview_rows.isna()
            shown = preview_rows.astype(object).where(~missing_mask, "(ausente)")
            styled = shown.style.apply(
                lambda _: missing_mask.replace({True: MISSING_STYLE, False: ""}),
                axis=None,
            )
            st.dataframe(styled, width="stretch")
            if result.n_rows > PREVIEW_ROWS:
                st.caption(
                    f"Exibindo os primeiros {PREVIEW_ROWS} de {fmt_int(result.n_rows)} registros."
                )
        else:
            st.info("A base não possui registros.")
    with columns_tab:
        summary = pd.DataFrame(
            {
                "Coluna": result.data.columns,
                "Preenchidos": result.data.notna().sum().to_numpy(),
                "Ausentes": result.data.isna().sum().to_numpy(),
            }
        )
        st.dataframe(summary, width="stretch", hide_index=True)
        st.caption(
            "Todas as colunas são lidas como texto. O reconhecimento de números, datas e "
            "identificadores será feito na etapa de esquema (Data Explorer)."
        )
    with missing_tab:
        found = {k: v for k, v in result.missing_by_token.items() if v}
        if found:
            st.dataframe(
                pd.DataFrame({"Motivo": list(found), "Células": list(found.values())}),
                width="stretch",
                hide_index=True,
            )
        else:
            st.success("Nenhum valor ausente identificado.")
