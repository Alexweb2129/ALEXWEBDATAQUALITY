"""requirements.txt (publicação) e pyproject.toml (desenvolvimento) não podem divergir.

O servidor de publicação usa só o requirements.txt. Se uma dependência fosse adicionada
apenas ao pyproject.toml, o aplicativo publicado quebraria sem que os testes locais
percebessem.
"""

import re
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]

INDIRECT_PINS = {"pyarrow"}
"""Dependências indiretas fixadas só na publicação, com o motivo no requirements.txt."""


def _pyproject_requirements() -> dict[str, Requirement]:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    runtime = project["dependencies"] + project["optional-dependencies"]["app"]
    return {canonicalize_name(r.name): r for r in map(Requirement, runtime)}


def _published_requirements() -> dict[str, Requirement]:
    lines = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    entries = [re.sub(r"#.*", "", line).strip() for line in lines]
    return {canonicalize_name(r.name): r for r in map(Requirement, filter(None, entries))}


def test_every_runtime_dependency_is_published_with_a_compatible_pinned_version():
    published = _published_requirements()
    for name, requirement in _pyproject_requirements().items():
        assert name in published, f"{name} está no pyproject.toml e falta no requirements.txt"
        pin = published[name]
        specs = list(pin.specifier)
        assert len(specs) == 1 and specs[0].operator == "==", f"{name}: use versão fixa (==)"
        assert requirement.specifier.contains(specs[0].version), (
            f"{name}=={specs[0].version} não atende {requirement.specifier} do pyproject.toml"
        )


def test_published_file_has_no_unexpected_dependency():
    extra = set(_published_requirements()) - set(_pyproject_requirements()) - INDIRECT_PINS
    assert not extra, f"Dependências só no requirements.txt: {sorted(extra)}"


def test_main_script_makes_the_core_reloadable():
    """Sem isso, uma atualização no servidor mistura interface nova com núcleo antigo."""
    main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert 'os.environ["PYTHONPATH"]' in main
    assert "st.session_state.clear()" in main
