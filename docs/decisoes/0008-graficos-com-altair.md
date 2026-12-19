# 0008 — Gráficos com Altair, a partir de dados calculados no núcleo

**Status:** aceita · v0.3 (registrada na v0.4)

## Contexto

O plano inicial previa construtores de figuras Plotly no núcleo (módulo `viz`). Na v0.3,
os gráficos necessários eram histogramas, boxplots, barras e séries por período.

## Decisão

1. **Altair**, que já é instalado pelo Streamlit: nenhuma dependência nova de execução.
   Ele é declarado no `pyproject.toml` e no `requirements.txt` porque a interface o importa.
2. **O núcleo calcula; a interface desenha.** Intervalos do histograma, cercas do boxplot,
   contagens e frequências vêm do núcleo (`alexweb_core.stats`) e são testados. A
   interface só transforma esses dados em gráficos. O núcleo continua sem dependência
   de bibliotecas gráficas.
3. O módulo `viz` previsto deixa de existir. Se o relatório HTML (v0.8) precisar de
   gráficos fora do Streamlit, a mesma especificação Altair exporta HTML autônomo.

## Consequências

- Os gráficos não reproduzem cálculos do Altair (como `bin=True`): usam os intervalos do
  núcleo, para que sigam as convenções documentadas.
- Um defeito do Vega-Lite (barras com cantos arredondados não aparecem com intervalos
  pré-calculados) levou ao uso de barras retas.
