# AlexWeb Data Quality

[![CI](https://github.com/Alexweb2129/ALEXWEBDATAQUALITY/actions/workflows/ci.yml/badge.svg)](https://github.com/Alexweb2129/ALEXWEBDATAQUALITY/actions/workflows/ci.yml)
![Python 3.12 | 3.14](https://img.shields.io/badge/python-3.12%20%7C%203.14-blue)
![Versão 1.0.0](https://img.shields.io/badge/vers%C3%A3o-1.0.0-FFC727)

**Diagnóstico, exploração estatística e avaliação da qualidade de bases de dados
tabulares, com atenção especial aos formatos brasileiros.**

> 🚀 **Experimente online:** [alexweb-dataquality.streamlit.app](https://alexweb-dataquality.streamlit.app)

Você envia uma planilha (CSV ou Excel) e a aplicação descobre como ela está organizada,
reconhece o que cada coluna representa, mede a qualidade dos dados e ajuda a tratá-los
de forma rastreável. É a etapa que vem **antes** de dashboards, análises de negócio e
modelos de Machine Learning, onde a maior parte dos erros nasce.

Projeto de portfólio da [AlexWeb](https://alexweb.com.br/), desenvolvido em versões
pequenas, cada uma testada e documentada. Primeira vez aqui? Veja o
[manual de uso](docs/manual.md).

![Esquema da base: tipos, natureza estatística, conformidade e justificativas](docs/img/esquema.png)

## Funcionalidades

**Importação (v0.1)**
- CSV e Excel (.xlsx), com detecção automática de codificação (UTF-8, Windows-1252,
  ISO-8859-1), separador e aba, todas corrigíveis pelo usuário.
- Planilhas feitas para leitura humana: detecta títulos acima da tabela e a linha do
  cabeçalho, remove linhas em branco entre registros e sinaliza colunas vazias.
- Segurança: limites de tamanho, recusa de macros e arquivos disfarçados, proteção
  contra *zip bomb* e XML malicioso.
- 200 mil registros importados em poucos segundos.

**Esquema (v0.2)**
- Reconhece texto, inteiro, decimal, data, data e hora e valores lógicos, incluindo
  `1.234,56`, `R$ 9,90`, `12,5%`, `15/03/2024` e `sim/não`.
- Protege identificadores: CPF, CNPJ e CEP mantêm os zeros à esquerda.
- Classifica cada variável (nominal, ordinal, discreta, contínua, temporal,
  identificador…) e **explica o porquê** de cada decisão.
- Pergunta ao usuário quando a leitura é ambígua (`03/04/2024` é 3 de abril ou 4 de
  março?) e permite corrigir qualquer classificação.

**Estatística descritiva (v0.3)**
- Média, mediana, modas, variâncias amostral e populacional, quartis, percentis, CV,
  assimetria e curtose, com as convenções do Excel (`QUARTIL.INC`, `VAR.A`).
- Histogramas, boxplots com **potenciais valores atípicos**, frequências e séries por
  período, escolhidos conforme a natureza de cada variável.
- Medidas que não se aplicam aparecem como "—", com o motivo; o n válido é sempre exibido.
- Bases de exemplo prontas: quarteto de Anscombe e vendas fictícias com problemas de
  qualidade conhecidos.

**Qualidade e Data Quality Score (v0.4)**
- Quatro dimensões (completude, unicidade, consistência e validade), cada uma com
  numerador e denominador à vista.
- **Data Quality Score** de 0 a 100, com metodologia própria documentada, cobertura da
  avaliação e exemplo calculado à mão. Dimensões sem dados ficam fora da média, nunca
  valem 0 nem 100.
- Registros duplicados (inteiros ou por chave), variantes como "SP"/"SP " e
  "site"/"SITE", datas em formatos misturados e padrões de ausência.
- Dashboard com os indicadores da base e os principais problemas.

**Regras de validação (v0.5)**
- Intervalos, não negativo, valores permitidos, formatos (e-mail, telefone, UF),
  datas não futuras e CPF, CNPJ (inclusive o novo **CNPJ alfanumérico**) e CEP.
- Severidade, ocorrências, exemplos e sugestão de tratamento para cada regra.
- Regras sugeridas a partir dos dados, adotadas só com a escolha do usuário, e
  conjuntos de regras salvos em JSON para reaplicar em outra base.
- As regras alimentam a dimensão Validade do DQS, sem contar duas vezes a mesma célula.

**Outliers e correlações (v0.6)**
- Potenciais valores atípicos por IQR, z-score e z-score robusto (MAD), lado a lado,
  com limiares ajustáveis, registros sinalizados e motivo quando um método não se
  aplica. Nada é removido.
- Covariância, Pearson e Spearman com exclusão par a par, n de cada par, mapa de calor
  e gráfico de dispersão. O quarteto de Anscombe é reproduzido (r = 0,816 nos quatro).

**Tratamento rastreável (v0.7)**
- Remover duplicados ou registros por condição, imputar ausentes (média, mediana, moda
  ou valor informado), remover espaços extras, unificar variantes, padronizar caixa e
  datas, substituir valores.
- Cada operação é pré-visualizada (registros removidos, células alteradas, exemplos
  antes → depois) e só é aplicada com confirmação.
- A base original nunca é alterada: histórico, desfazer exato e comparação antes/depois
  de estatísticas e DQS, com as células imputadas sempre contadas.

**Exportação e relatório (v0.8)**
- Base tratada ou original em CSV brasileiro, CSV internacional ou Excel; reimportar o
  arquivo reproduz os dados.
- Proteção contra **injeção de fórmulas** (`=`, `+`, `-`, `@`) sem alterar números
  negativos.
- Relatório de diagnóstico em HTML autocontido (sem scripts nem recursos externos),
  pronto para enviar ou salvar em PDF.
- Histórico do tratamento em JSON, para registro e para reaplicar em outra base.

**Consolidação (v1.0)**
- Página de Configurações com os parâmetros em uso, limites, privacidade e limpeza da
  sessão; gráficos com números e datas no padrão brasileiro.
- Manual de uso passo a passo e documentação de desempenho.

## Telas

| Data Quality | Tratamento |
|---|---|
| ![Data Quality Score com as quatro dimensões e a lista de problemas](docs/img/qualidade.png) | ![Tratamento com pré-visualização da operação e DQS](docs/img/tratamento.png) |
| **Correlações** | **Importação** |
| ![Mapa de calor de Pearson e pares com maior associação](docs/img/correlacoes.png) | ![Importação com detecção de codificação, separador e valores ausentes](docs/img/importacao.png) |

## Como a qualidade do projeto é verificada

- **Detecção comprovada:** em 20 bases sintéticas com problemas plantados (duplicados,
  ausentes, variantes, espaços, datas, CPFs inválidos, negativos e extremos), as análises
  automáticas encontram **840 de 840 (100%)**, acima do critério de 95%.
- **Valores-ouro:** cada cálculo é conferido com um exemplo feito à mão (quarteto de
  Anscombe, DQS, quartis no padrão do Excel…).
- **Testes de propriedade:** centenas de bases aleatórias conferem invariantes, como
  quartis ordenados, correlação simétrica, DQS entre 0 e 100, desfazer exato e
  exportação que se reimporta igual.
- **Desempenho:** 150 mil registros passam por todo o fluxo em cerca de 9 s
  ([detalhes](docs/desempenho.md)).
- Mais de 850 testes automatizados, executados no CI em Python 3.12 e 3.14.

## Princípios

- **Rigor científico documentado:** convenções explícitas (variância amostral, quartis
  por interpolação linear, curtose de excesso) e testes com valores calculados à mão.
- **Transparência:** toda decisão automática vem com justificativa; nenhum cálculo é
  delegado a modelos de linguagem.
- **A base original nunca é alterada:** conversões e tratamentos geram novas versões.
- **Privacidade:** os dados ficam só na memória da sessão e são descartados ao final.
- **Arquitetura limpa:** o núcleo analítico (`alexweb_core`) não depende da interface,
  o que é garantido por testes automatizados.

## Tecnologias

Python 3.12 e 3.14 · pandas · Altair · python-calamine · openpyxl · Streamlit · Pytest · Ruff ·
GitHub Actions

```
src/alexweb_core/   núcleo analítico (importação, esquema, estatística, qualidade,
                    tratamento, exportação; sem interface)
app/                interface Streamlit (páginas em app/views/)
tests/              testes automatizados e arquivos de teste sintéticos
docs/               manual, arquitetura, metodologia, roteiro e decisões registradas
scripts/            geração de arquivos de teste e medição de desempenho
```

## Executar localmente

Requer Python 3.12 ou mais recente (testado em 3.12 e 3.14).

```bash
git clone https://github.com/Alexweb2129/ALEXWEBDATAQUALITY.git
cd ALEXWEBDATAQUALITY
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[app,dev]"
streamlit run app/main.py
```

A versão publicada usa o `requirements.txt`, com as versões fixas validadas pelos testes.

Testes e verificação de código:

```bash
pytest
ruff check . && ruff format --check .
```

## Documentação

- [Manual de uso](docs/manual.md)
- [Arquitetura](docs/arquitetura.md)
- [Metodologia da importação](docs/metodologia/importacao.md)
- [Metodologia do esquema](docs/metodologia/esquema.md)
- [Metodologia da estatística descritiva](docs/metodologia/estatistica.md)
- [Metodologia da qualidade e do DQS](docs/metodologia/dqs.md)
- [Metodologia das regras de validação](docs/metodologia/validacao.md)
- [Metodologia dos potenciais valores atípicos](docs/metodologia/outliers.md)
- [Metodologia de covariância e correlação](docs/metodologia/correlacao.md)
- [Metodologia do tratamento de dados](docs/metodologia/tratamento.md)
- [Metodologia da exportação e do relatório](docs/metodologia/exportacao.md)
- [Desempenho](docs/desempenho.md)
- [Roteiro, critérios de aceite e convenções de cálculo](docs/roteiro.md)
- [Decisões registradas](docs/decisoes/)
- [Histórico de versões](CHANGELOG.md)

## Desenvolvimento com IA

O projeto é desenvolvido em parceria com assistentes de IA (Claude Code e Codex),
seguindo as regras de [`AGENTS.md`](AGENTS.md): cada versão passa por testes, revisão
e aprovação do responsável antes de ser incorporada.

## Licença

© 2026 [AlexWeb](https://alexweb.com.br/). Todos os direitos reservados.
O código está disponível apenas para visualização. Consulte [LICENSE](LICENSE).
