"""Testes de arquitetura.

O núcleo analítico (alexweb_core) precisa funcionar sem a interface gráfica,
para poder ser reutilizado em notebooks, APIs e outros produtos da AlexWeb.
"""

import ast
import subprocess
import sys
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[1] / "src" / "alexweb_core"
FORBIDDEN_IMPORTS = {"streamlit"}


def _imported_roots(source: str) -> set[str]:
    """Retorna os pacotes de primeiro nível importados por um código-fonte."""
    roots: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def test_core_source_does_not_import_ui_frameworks():
    violations = {
        str(path.relative_to(CORE_DIR)): sorted(
            _imported_roots(path.read_text("utf-8")) & FORBIDDEN_IMPORTS
        )
        for path in CORE_DIR.rglob("*.py")
    }
    violations = {file: names for file, names in violations.items() if names}
    assert not violations, f"O núcleo importa bibliotecas de interface: {violations}"


def test_core_imports_with_streamlit_blocked():
    """Importa todos os módulos do núcleo num processo em que o Streamlit é proibido."""
    script = (
        "import sys, importlib, pkgutil\n"
        "sys.modules['streamlit'] = None\n"
        "import alexweb_core\n"
        "for mod in pkgutil.walk_packages(alexweb_core.__path__, 'alexweb_core.'):\n"
        "    importlib.import_module(mod.name)\n"
    )
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
