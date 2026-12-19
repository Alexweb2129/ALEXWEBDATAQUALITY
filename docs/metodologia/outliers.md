# Metodologia — Potenciais valores atípicos (outliers)

Implementação: `src/alexweb_core/stats/outliers.py`.
Testes: `tests/test_stats_outliers.py`, `tests/test_datasets.py` e `tests/test_app_analysis.py`.

## Princípios

- Os métodos **sinalizam** potenciais valores atípicos. **Nada é removido nem alterado**:
  um valor sinalizado pode ser um erro de digitação ou um caso legítimo e raro, e a
  decisão é de quem conhece os dados.
- Os cálculos usam a base tipada; ausentes e não conformes ficam fora, e o **n válido**
  é informado.
- Quando um método não se aplica, o resultado é "não aplicável" com o motivo, nunca uma
  contagem enganosa.
- Os três métodos são exibidos lado a lado: quando eles discordam, isso diz algo sobre a
  forma da distribuição.
- Os limiares podem ser alterados na página. Padrões: 1,5 (IQR), 3 (z) e 3,5 (MAD).

## Métodos

| Método | Limites | Não aplicável / aviso |
|---|---|---|
| IQR (Tukey) | [Q1 − k·IQR ; Q3 + k·IQR], k = 1,5 | Aviso quando IQR = 0 |
| Z-score | z = (x − x̄)/s, sinaliza \|z\| > 3 (s amostral) | n ≤ 10 ou s = 0 |
| Z-score robusto | M = 0,6745·(x − mediana)/MAD, sinaliza \|M\| > 3,5 | MAD = 0 |

Quartis e mediana seguem o tipo 7 de Hyndman–Fan, como na estatística descritiva. O IQR
usa o mesmo critério do boxplot (v0.3), e os dois são testados para concordar.

**Por que o z-score não se aplica com n ≤ 10.** Com o desvio-padrão amostral, nenhum
|z| pode passar de (n − 1)/√n (Shiffler, 1988). Para n = 10 o máximo é 2,85, abaixo de
3: o método nunca sinalizaria nada, e "0 atípicos" seria enganoso. Com n ≥ 11 o método
se aplica; se o limiar escolhido for maior que o máximo possível, um aviso é exibido.

**Por que o z-score robusto.** Média e desvio-padrão são inflados pelos próprios
atípicos (efeito de mascaramento). Mediana e MAD = mediana(|x − mediana|) quase não
mudam. A constante 0,6745 (quantil 0,75 da normal padrão) torna o MAD comparável ao
desvio-padrão em dados normais. Referência: Iglewicz, B. e Hoaglin, D. C. (1993),
*How to Detect and Handle Outliers*, ASQC. Quando mais da metade dos valores é igual à
mediana, MAD = 0 e o método não se aplica.

## Exemplos calculados à mão

Base A = 2, 4, 4, 4, 5, 5, 7, 9 (n = 8).

**IQR.** Q1 = 4 (h = 1,75), Q3 = 5,5 (h = 5,25), IQR = 1,5. Limites 4 − 2,25 = **1,75** e
5,5 + 2,25 = **7,75**: só o **9** é sinalizado. Com k = 3, limites −0,5 e 10: nenhum.

**Z-score robusto.** Mediana 4,5. Desvios absolutos: 2,5; 0,5; 0,5; 0,5; 0,5; 0,5; 2,5;
4,5 → MAD = **0,5**. M(9) = 0,6745·4,5/0,5 = **6,0705** > 3,5 (sinalizado);
M(2) = −3,3725 e M(7) = 3,3725 (dentro). Limites 4,5 ± 3,5·0,5/0,6745 = **1,9055** e
**7,0945**.

**Z-score.** Na base A, n = 8: não se aplica (máximo possível 7/√8 = 2,47). Na base
onze vezes 1 e um 13 (n = 12): x̄ = 2, Σ(x − x̄)² = 11 + 121 = 132, s² = 132/11 = 12,
z(13) = 11/√12 = **3,1754** > 3 (sinalizado) e z(1) = −0,2887.

## Base de exemplo

Na base de vendas fictícias, os dois valores totais plantados com zeros a mais
(250.000 e 480.000) são sinalizados pelos três métodos. Outros valores altos também
aparecem, porque preços seguem uma distribuição assimétrica (log-normal). É o caso
típico em que um valor sinalizado **não** é erro.

## Limitações

- Os métodos são univariados: um registro pode ser atípico na combinação de colunas
  (por exemplo, quantidade 1 com valor total alto) sem ser atípico em nenhuma delas.
- Z-score pressupõe distribuição aproximadamente simétrica; em distribuições
  assimétricas, prefira o IQR ou o z-score robusto.
- Os limiares são convenções, não leis: 1,5·IQR sinaliza cerca de 0,7% de uma normal.
