# Desempenho

Tempos de cada etapa do fluxo da aplicação, medidos com `scripts/benchmark.py` na base de
vendas fictícias (11 colunas, com os mesmos problemas de qualidade da amostra embutida).

```bash
python scripts/benchmark.py                 # 10 mil, 50 mil e 150 mil registros
python scripts/benchmark.py --xlsx 50000    # inclui a exportação em Excel
```

## Referência (v1.0)

Máquina de desenvolvimento: 4 núcleos x86-64, Python 3.12, pandas 3.1. Tempos em segundos.

| Etapa                     | 10 mil | 50 mil | 150 mil |
|---------------------------|-------:|-------:|--------:|
| Importação (CSV)          |   0,07 |   0,23 |    0,68 |
| Inferência do esquema     |   0,18 |   0,47 |    1,05 |
| Conversão de tipos        |   0,05 |   0,16 |    0,44 |
| Perfil estatístico        |   0,07 |   0,18 |    0,46 |
| Qualidade (DQS)           |   0,31 |   1,31 |    3,77 |
| Outliers (3 métodos)      |   0,00 |   0,01 |    0,02 |
| Correlações               |   0,02 |   0,05 |    0,13 |
| Tratamento (3 operações)  |   0,05 |   0,19 |    0,50 |
| Exportação CSV            |   0,13 |   0,54 |    1,91 |
| **Total**                 | **0,89** | **3,14** | **8,96** |

A exportação em XLSX de 50 mil registros leva cerca de 5 s (≈15 s com 150 mil), por isso
a página Relatórios só gera o arquivo Excel quando o usuário pede.

## Leitura dos resultados

- O tempo cresce de forma aproximadamente **linear** com o número de registros.
- A etapa mais cara é a **avaliação de qualidade**, que percorre todas as células para
  completude, consistência (espaços, variantes de caixa e acento, formatos de data) e
  unicidade.
- Na aplicação, cada resultado é calculado **uma vez por versão do esquema** e guardado
  na sessão; mudar de página não recalcula nada.
- No Streamlit Community Cloud (recursos compartilhados) os tempos podem ser de duas a três
  vezes maiores. O limite de 200 mil registros por arquivo mantém a aplicação responsiva.

## Teste automático

`tests/test_performance.py` executa o fluxo completo com 20 mil registros e falha se
passar de 30 s, cerca de dez vezes o tempo medido. O limite é folgado de propósito: o
objetivo é detectar regressões grosseiras, não medir a máquina do CI.
