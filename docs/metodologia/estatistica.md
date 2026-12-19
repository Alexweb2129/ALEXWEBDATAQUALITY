# Metodologia — Estatística descritiva e EDA

Implementação: `src/alexweb_core/stats/` e `src/alexweb_core/datasets.py`.
Testes: `tests/test_stats_*.py`, `tests/test_datasets.py` e `tests/test_app_statistics.py`.

## Princípios

- Os cálculos usam a **base tipada** (v0.2): cada coluna convertida para o tipo do
  esquema. Valores **ausentes** e **não conformes** ficam fora dos cálculos e são
  contados à parte; o **n válido** é sempre exibido.
- As análises dependem da **natureza estatística** da coluna, não do tipo:

| Natureza | Análises |
|---|---|
| quantitativa discreta ou contínua | medidas descritivas, histograma e boxplot |
| qualitativa nominal ou binária | tabela de frequências e moda |
| qualitativa ordinal | frequências na ordem informada, percentual acumulado e categoria mediana |
| temporal | período coberto e registros por dia, mês ou ano |
| identificador | valores distintos e repetidos (média de um código não tem sentido) |
| texto livre | valores distintos e comprimento dos textos |
| constante ou vazia | apenas a descrição |

- Quando uma medida não se aplica, o resultado é **"não aplicável" com o motivo**,
  nunca um número enganoso.
- Os gráficos são desenhados pela interface (Altair), mas os intervalos, cercas e
  contagens são calculados no núcleo e testados.

## Medidas quantitativas

Para os n valores válidos x₁ … xₙ, com média x̄:

| Medida | Fórmula | Não aplicável quando |
|---|---|---|
| Média | x̄ = Σxᵢ / n | n = 0 |
| Variância amostral | s² = Σ(xᵢ − x̄)² / (n − 1) | n < 2 |
| Variância populacional | σ² = Σ(xᵢ − x̄)² / n | n = 0 |
| Desvio-padrão | raiz quadrada da variância | como a variância |
| Coeficiente de variação | CV = s / x̄ | algum valor ≤ 0 (o CV só tem sentido em escala de razão positiva) |
| Quantil p | tipo 7 de Hyndman–Fan (abaixo) | n = 0 |
| IQR | Q3 − Q1 | n = 0 |
| Assimetria | G1 = √(n(n−1)) / (n−2) · m₃ / m₂^(3/2) | n < 3 ou variância zero |
| Curtose de excesso | G2 = (n−1) / ((n−2)(n−3)) · [(n+1)·(m₄/m₂² − 3) + 6] | n < 4 ou variância zero |
| Moda | todos os valores de maior frequência (até 10) | nenhum valor se repete ("sem moda") |

mₖ = Σ(xᵢ − x̄)ᵏ / n são os momentos centrais. G1 e G2 são as versões ajustadas ao
tamanho da amostra, as mesmas das funções `DISTORÇÃO` e `CURT` do Excel.

**Quantis (tipo 7).** Com os valores ordenados x₍₀₎ ≤ … ≤ x₍ₙ₋₁₎, a posição é
h = (n − 1)·p e o quantil é x₍⌊h⌋₎ + (h − ⌊h⌋)·(x₍⌊h⌋+1₎ − x₍⌊h⌋₎). É o padrão do
pandas, do R e das funções `QUARTIL.INC` e `PERCENTIL.INC` do Excel. Percentis
exibidos: 5, 10, 25, 50, 75, 90 e 95.

### Exemplo calculado à mão

Base A = 2, 4, 4, 4, 5, 5, 7, 9 (n = 8).

| Medida | Cálculo | Resultado |
|---|---|---|
| Média | 40 / 8 | 5 |
| Variância amostral | 32 / 7 | 4,5714… |
| Variância populacional | 32 / 8 | 4 |
| Mediana | (4 + 5) / 2 | 4,5 |
| Q1 | h = 1,75 → 4 + 0,75·0 | 4 |
| Q3 | h = 5,25 → 5 + 0,25·2 | 5,5 |
| P10 | h = 0,7 → 2 + 0,7·2 | 3,4 |
| Assimetria G1 | m₂ = 4, m₃ = 5,25 → 0,65625 · √56 / 6 | 0,8184… |
| Curtose G2 | m₄ = 44,5 → 7/30 · (9 · (−0,21875) + 6) | 0,940625 |
| Moda | 4 aparece 3 vezes | 4 |

Para conferir no Excel: `MÉDIA`, `VAR.A`, `VAR.P`, `MED`, `QUARTIL.INC`,
`PERCENTIL.INC`, `DISTORÇÃO` e `CURT` dão os mesmos valores.

## Frequências

- Percentuais calculados sobre os **valores válidos**; os ausentes são informados à
  parte.
- Sem ordem: categorias da mais para a menos frequente (empates em ordem alfabética).
  Acima de 30 categorias, as menos frequentes são reunidas em "Outras".
- Ordinais: categorias na ordem informada pelo usuário no esquema, com percentual
  acumulado e **categoria mediana** (a primeira cujo acumulado alcança 50%). Nunca são
  agrupadas. Valores que não constam da ordem aparecem no fim, com aviso.

## Histograma

- **Inteiros com até 30 valores distintos:** uma barra por valor inteiro (intervalos
  centrados em cada inteiro). É uma exceção deliberada à regra geral: em contagens
  pequenas, como "quantidade de itens", intervalos fracionários escondem o que
  interessa.
- **Demais casos:** largura de **Freedman–Diaconis**, h = 2·IQR·n^(−1/3), robusta a
  valores extremos. Quando IQR = 0, regra de **Sturges**, k = ⌈log₂ n⌉ + 1 intervalos.
- No máximo 60 intervalos (indicado na tela quando o limite é atingido).
- Intervalos fechados à esquerda e abertos à direita; o último inclui o máximo.

## Boxplot e potenciais valores atípicos

- Caixa de Q1 a Q3 com a mediana; **cercas de Tukey** em Q1 − 1,5·IQR e Q3 + 1,5·IQR.
- Os bigodes vão até o valor observado mais extremo **dentro** das cercas.
- Valores fora das cercas são **potenciais valores atípicos**: são contados e
  desenhados, **nunca removidos**. A investigação (IQR, z-score, MAD) está na página Outliers (`outliers.md`).
- Com IQR = 0, qualquer valor diferente da mediana fica fora das cercas; a tela avisa
  para interpretar com cautela.

## Variáveis temporais

Registros por **dia** (período de até 62 dias), **mês** (até 5 anos) ou **ano**. Os
períodos sem nenhum registro aparecem com contagem zero: lacunas também são informação.

## Bases de exemplo

Disponíveis na Importação, sem dados reais:

- **Quarteto de Anscombe** (Anscombe, 1973): quatro pares (x, y) com médias e
  variâncias praticamente iguais e gráficos completamente diferentes. Em todos os
  grupos, média de x = 9 e variância de x = 11 (exatos); média de y ≈ 7,50. Mostra por que
  medidas resumo não dispensam os gráficos. A correlação e a dispersão estão na página Correlações (`correlacao.md`).
- **Vendas fictícias**: 300 pedidos gerados de forma determinística (semente fixa) e
  3 registros duplicados, com problemas de qualidade conhecidos e em quantidade
  exata: 9 UFs ausentes, 15 satisfações ausentes, 1 data inexistente (31/02/2024),
  1 quantidade negativa, 2 valores extremos (erros de digitação com zeros a mais),
  4 variantes de caixa no canal, 3 UFs com espaço extra, 2 datas em outro formato e
  2 CPFs com dígito verificador trocado (lista completa em `SALES_ISSUES`). Os CPFs são
  fictícios, mas um número com verificadores válidos pode coincidir com um documento
  real; por isso nunca aparecem junto de nomes ou endereços. É a base de teste da
  avaliação de qualidade (v0.4) e das regras (v0.5).

## Limitações conhecidas

- A moda de variáveis contínuas raramente é informativa (valores quase todos
  distintos); ela é exibida, mas a forma da distribuição é melhor lida no histograma.
- O boxplot desenha até 500 potenciais valores atípicos (os menores); a contagem
  exibida é sempre a total.
- Datas com hora são agrupadas apenas por dia, mês ou ano.
