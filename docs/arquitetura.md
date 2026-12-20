# Arquitetura

## Visão geral

Monólito modular em Python, com duas camadas:

```
┌───────────────────────────────────────────────┐
│ app/  — Interface Streamlit                    │
│   coleta entradas · chama o núcleo · exibe     │
└───────────────────────┬───────────────────────┘
                        │ chamadas de função
┌───────────────────────▼───────────────────────┐
│ src/alexweb_core/  — Núcleo analítico          │
│   cálculos determinísticos · sem interface     │
└───────────────────────────────────────────────┘
```

A separação permite reutilizar o núcleo em notebooks, relatórios automatizados, numa API
futura e em outros produtos da AlexWeb, e trocar a interface sem reescrever os cálculos.
A regra é verificada automaticamente por `tests/test_architecture.py`.

## Estrutura do repositório

```
├── AGENTS.md · CLAUDE.md        regras para assistentes de IA
├── README.md · CHANGELOG.md · LICENSE · pyproject.toml
├── .streamlit/config.toml       tema e limites da aplicação
├── .github/workflows/ci.yml     integração contínua
├── src/alexweb_core/            núcleo analítico
├── app/
│   ├── main.py                  ponto de entrada e navegação
│   ├── views/                   uma página por arquivo (o nome "pages" é reservado pelo Streamlit)
│   ├── ui/                      registro de páginas e componentes visuais
│   └── assets/                  logotipo e ícone
├── tests/                       testes automatizados
└── docs/                        documentação e decisões
```

## Módulos previstos do núcleo

Criados à medida que cada versão precisar deles (ver `roteiro.md`). Os gráficos são
desenhados na interface com Altair, a partir de dados calculados no núcleo (decisão 0008).

| Módulo | Responsabilidade | Versão |
|---|---|---|
| `ingestion` ✅ | Leitura de CSV/XLSX, codificação, separador, limites | v0.1 |
| `schema` ✅ | Tipos computacionais, formatos brasileiros, classificação estatística | v0.2 |
| `stats` ✅ | Estatística descritiva, frequências, quantis, forma, dados dos gráficos; potenciais valores atípicos (IQR, z-score, MAD) e correlações (covariância, Pearson, Spearman) | v0.3 e v0.6 |
| `datasets` ✅ | Bases de exemplo (Anscombe, vendas fictícias com problemas conhecidos) | v0.3 |
| `quality` ✅ | Dimensões de qualidade, padrões de ausência e Data Quality Score | v0.4 |
| `validation` ✅ | Catálogo declarativo de regras, motor, documentos brasileiros e sugestões | v0.5 |
| `treatment` ✅ | Operações de tratamento, aplicação em ordem, efeito de cada passo e comparação antes/depois | v0.7 |
| `export` ✅ · `reporting` ✅ | Exportação CSV/XLSX com proteção contra injeção de fórmulas; relatório HTML autocontido | v0.8 |

## Princípios de projeto

- **Tratamento rastreável:** o estado da base tratada é *base original + lista de operações*.
  Desfazer remove a última operação e reaplica as demais. A base original nunca é alterada.
- **Resultados explícitos:** todo resultado informa o n válido, o método usado e,
  quando aplicável, por que um cálculo não se aplica.
- **Privacidade:** processamento em memória, sem armazenamento permanente e sem valores
  de células em logs.
