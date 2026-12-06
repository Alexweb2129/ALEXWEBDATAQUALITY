# 0002 — Núcleo analítico independente da interface

**Status:** aceita · v0.0

## Decisão
Todo cálculo fica em `src/alexweb_core/`, que não pode importar o Streamlit nem outra
biblioteca de interface. A aplicação em `app/` apenas chama o núcleo e exibe resultados.

## Motivos
- Testar os cálculos sem abrir a interface.
- Reutilizar o núcleo em notebooks, relatórios, uma API futura e outros produtos AlexWeb.
- Permitir trocar a interface sem reescrever a parte científica.

## Garantia
`tests/test_architecture.py` analisa o código do núcleo e o importa num processo em que
o Streamlit está bloqueado. Qualquer violação faz a integração contínua falhar.
