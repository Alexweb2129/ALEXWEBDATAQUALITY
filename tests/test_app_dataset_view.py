"""Renderiza os componentes de exibição da base com arquivos reais.

O Streamlit não permite simular o envio de arquivos em testes, então os componentes
usados depois do envio são testados diretamente com bases importadas.
"""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1] / "app"
FIXTURES = Path(__file__).parent / "fixtures" / "importacao"


def _render(app_dir: str, file_path: str) -> None:
    # Executada isoladamente pelo AppTest: tudo precisa ser importado aqui dentro.
    import sys
    from pathlib import Path

    from alexweb_core.ingestion import load_file

    sys.path.insert(0, app_dir)
    from ui.dataset_view import dataset_details, import_summary

    path = Path(file_path)
    result = load_file(path.name, path.read_bytes())
    import_summary(result)
    dataset_details(result)


@pytest.mark.parametrize(
    "fixture",
    [
        "latin1_ponto_virgula.csv",  # sem ausentes
        "tokens_ausentes.csv",  # com ausentes
        "multiplas_abas.xlsx",  # Excel
        "so_cabecalho.csv",  # sem registros
    ],
)
def test_componentes_renderizam_sem_erro(fixture):
    app = AppTest.from_function(
        _render, args=(str(APP_DIR), str(FIXTURES / fixture)), default_timeout=30
    ).run()
    assert not app.exception, app.exception
    assert len(app.metric) == 4
