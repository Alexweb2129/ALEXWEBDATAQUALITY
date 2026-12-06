"""Testes básicos do pacote do núcleo."""

import re

import alexweb_core


def test_version_follows_semantic_versioning():
    assert re.fullmatch(r"\d+\.\d+\.\d+", alexweb_core.__version__)
