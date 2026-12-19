# Metodologia — Covariância e correlação

Implementação: `src/alexweb_core/stats/correlation.py`.
Testes: `tests/test_stats_correlation.py` e `tests/test_app_analysis.py`.

## Princípios

- Só variáveis **quantitativas** entram na matriz (até 30 por vez).
- **Exclusão par a par**: cada par usa as linhas em que as duas variáveis têm valor
  válido. O **n de cada par** é exibido, porque pares diferentes podem usar linhas
  diferentes.
- **Correlação não implica causalidade.** O aviso aparece no topo da página.

## Medidas

Para as n linhas do par, com médias x̄ e ȳ:

| Medida | Fórmula | Indefinida quando |
|---|---|---|
| Covariância amostral | Σ(x − x̄)(y − ȳ) / (n − 1) | n < 2 |
| Pearson | r = Σ(x − x̄)(y − ȳ) / √(Σ(x − x̄)² · Σ(y − ȳ)²) | n < 3 ou coluna constante no par |
| Spearman | Pearson aplicado aos postos (postos médios nos empates) | como Pearson |

- Pearson mede associação **linear**; Spearman, associação **monotônica** (crescente ou
  decrescente, não necessariamente reta) e é menos sensível a valores extremos.
- A covariância depende das unidades das variáveis: serve para cálculo, não para
  comparar a força de associações.
- Coeficientes são limitados a [−1, 1] para evitar resíduos de arredondamento.
- Não há rótulos como "fraca" ou "forte": as faixas variam entre áreas e induzem a
  leituras automáticas. O gráfico de dispersão acompanha cada par.

## Exemplo calculado à mão

x = 1, 2, 3, 4, 5 e y = 2, 4, 5, 4, 5 (n = 5); x̄ = 3, ȳ = 4.

- Desvios: dx = −2, −1, 0, 1, 2; dy = −2, 0, 1, 0, 1.
- Σdx·dy = 6; Σdx² = 10; Σdy² = 6.
- Covariância = 6/4 = **1,5**; Pearson = 6/√60 = **0,774597**.
- Postos de y (médios nos empates): 1; 2,5; 4,5; 2,5; 4,5. Desvios dos postos:
  −2; −0,5; 1,5; −0,5; 1,5. Σ = 7 com dx e 9 ao quadrado → Spearman = 7/√90 =
  **0,737865**.

## Quarteto de Anscombe

Os quatro pares (x1, y1) a (x4, y4) têm Pearson **0,816** (0,81624 a 0,81652), com
formas completamente diferentes: reta com ruído, curva, reta com um ponto fora e um
ponto isolado que cria a correlação. No conjunto IV, Spearman = **0,5** (conta no teste):
o coeficiente baseado em postos já mostra que a associação depende de um único ponto.

## Base de exemplo

Na base de vendas fictícias, `valor_total` = `quantidade` × `preco_unitario`, mas
Pearson entre `preco_unitario` e `valor_total` fica perto de 0, porque os dois valores
totais com zeros a mais dominam as somas. Spearman, baseado em postos, mostra a
associação esperada. É um exemplo de por que olhar os dois coeficientes e o gráfico.

## Limitações

- Correlação não implica causalidade: pode haver uma terceira variável, coincidência ou
  viés de seleção.
- Exclusão par a par pode gerar uma matriz em que os pares usam subconjuntos diferentes
  de linhas; por isso o n é exibido.
- Não há teste de significância nem intervalo de confiança nesta versão.
