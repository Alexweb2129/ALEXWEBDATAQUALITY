# AlexWeb Data Quality

**Diagnóstico, exploração estatística, avaliação e tratamento da qualidade de bases de dados.**

Aplicação web que recebe uma base tabular (CSV ou Excel), reconhece seu esquema, calcula
indicadores estatísticos, avalia a qualidade dos dados, permite tratamentos autorizados e
rastreáveis e exporta a base tratada com um relatório de diagnóstico. Atua nas etapas que
antecedem dashboards, análises de negócio e modelos de Machine Learning.

> **Status:** em desenvolvimento · versão 0.2.1 (v0.2 Esquema concluída).
> Acompanhe o progresso em [`docs/roteiro.md`](docs/roteiro.md).

![Dashboard do AlexWeb Data Quality](docs/img/dashboard.png)

![Importação de dados com detecção de codificação, separador e valores ausentes](docs/img/importacao.png)

![Esquema da base: tipos, natureza estatística, conformidade e justificativas](docs/img/esquema.png)

## Destaques

- **Rigor estatístico documentado:** convenções explícitas (variância amostral × populacional,
  interpolação de quantis, curtose de excesso) e testes com valores calculados à mão.
- **Data Quality Score transparente:** metodologia própria, reproduzível, que informa a
  cobertura da avaliação e não atribui nota a dimensões que não puderam ser avaliadas.
- **Dados brasileiros:** vírgula decimal, datas no formato dia/mês/ano, CPF, CNPJ e CEP
  com zeros à esquerda e validação estrutural.
- **Tratamento rastreável:** a base original é preservada; toda operação é confirmada pelo
  usuário, registrada em histórico e pode ser desfeita.
- **Arquitetura reutilizável:** núcleo analítico independente da interface, garantido por
  testes automatizados.

## Funcionalidades previstas

| Módulo | Conteúdo |
|---|---|
| Importação | CSV e XLSX, detecção de codificação e separador, seleção de abas |
| Data Explorer | Esquema, classificação estatística das variáveis, perfil por coluna |
| Estatística Descritiva | Tendência central, dispersão, posição, assimetria e curtose |
| Data Quality | Completude, unicidade, consistência, validade e Data Quality Score |
| Validação | Regras com severidade, ocorrências e sugestões de tratamento |
| Outliers | IQR, z-score e z-score robusto, sem remoção automática |
| Correlações | Covariância, Pearson e Spearman, com n por par |
| Tratamento | Duplicados, imputação, padronização, conversão de tipos, desfazer |
| Relatórios | Exportação segura em CSV/XLSX e relatório HTML |

## Tecnologias

Python 3.12 · pandas · python-calamine · Streamlit · Pytest · Ruff. As demais bibliotecas
científicas (NumPy, SciPy, Plotly) são incorporadas à medida que cada versão as utiliza.

## Executar localmente

```bash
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

- [Arquitetura](docs/arquitetura.md)
- [Metodologia da importação](docs/metodologia/importacao.md)
- [Metodologia do esquema](docs/metodologia/esquema.md)
- [Roteiro, critérios de aceite e convenções de cálculo](docs/roteiro.md)
- [Decisões registradas](docs/decisoes/)
- [Histórico de versões](CHANGELOG.md)

## Licença

© 2026 [AlexWeb](https://alexweb.com.br/). Todos os direitos reservados.
O código está disponível apenas para visualização. Consulte [LICENSE](LICENSE).
