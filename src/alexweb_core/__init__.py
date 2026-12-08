"""Núcleo analítico da AlexWeb.

Reúne os componentes científicos (importação, esquema, estatística, qualidade,
validação, outliers, relacionamentos, tratamento, visualização, relatórios e
exportação) de forma independente de qualquer interface gráfica.

Regra de arquitetura: nenhum módulo deste pacote pode importar o Streamlit.
Os resultados são devolvidos como objetos Python simples, para que possam ser
usados pela aplicação web, por notebooks, por testes ou por uma API futura.
"""

__version__ = "0.2.2"

__all__ = ["__version__"]
