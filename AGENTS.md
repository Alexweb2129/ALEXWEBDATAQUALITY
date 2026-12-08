# Instruções para assistentes de IA (Claude Code, Codex e outros)

Este arquivo é a fonte única das regras do projeto. O `CLAUDE.md` apenas o importa.

## Projeto

**AlexWeb Data Quality**: aplicação web de diagnóstico, exploração estatística, avaliação
da qualidade, tratamento e exportação de bases de dados tabulares (CSV e XLSX).
É um projeto de portfólio da AlexWeb: rigor científico, clareza e qualidade de código
importam mais do que a quantidade de funcionalidades.

- Planejamento e critérios de aceite: `docs/roteiro.md`
- Arquitetura: `docs/arquitetura.md`
- Decisões registradas: `docs/decisoes/`

## Regras de arquitetura (obrigatórias)

1. `src/alexweb_core/` é o **núcleo analítico** e **nunca importa o Streamlit** nem
   qualquer biblioteca de interface. O teste `tests/test_architecture.py` garante isso.
2. `app/` é a **interface Streamlit**: coleta entradas, chama o núcleo e exibe resultados.
   **Nenhum cálculo estatístico ou regra de qualidade fica na interface.**
3. O núcleo devolve objetos Python simples (dataclasses, DataFrames, dicionários),
   serializáveis, para uso em notebooks, testes e uma API futura.
4. Cada página fica em `app/views/<chave>.py` e é registrada em `app/ui/registry.py`.
   Não use o nome `pages/` para a pasta: o Streamlit o reserva para outro modo de navegação.
5. Monólito modular. Não introduzir microsserviços, bancos de dados, filas ou
   autenticação sem decisão registrada em `docs/decisoes/`.

## Regras científicas

1. Cálculos são **determinísticos** e implementados em Python. Nunca substituir um
   cálculo por uma resposta de modelo de linguagem.
2. Todo cálculo novo exige **teste com valor de referência calculado à mão** (valor-ouro),
   documentado no próprio teste.
3. Seguir as convenções de cálculo de `docs/roteiro.md` (variância amostral como padrão,
   quartis por interpolação linear, curtose de excesso etc.) e documentar qualquer exceção.
4. Ausentes são excluídos dos cálculos e o **n válido é sempre informado**.
5. Quando um método não se aplica (n insuficiente, variância zero, IQR zero), devolver
   "não aplicável" com o motivo, nunca um número enganoso.
6. A linguagem da interface diz "não conforme com a regra", nunca "dado errado".
   Outliers são "potenciais valores atípicos" e nunca são removidos automaticamente.

## Convenções de código

- Python 3.12 no desenvolvimento; a publicação roda em 3.14 e o CI testa as duas.
  Identificadores em **inglês**; docstrings, comentários, interface e
  documentação em **português do Brasil**.
- Funções puras para cálculos. Classes só quando houver justificativa (regras de
  validação, operações de tratamento, objetos de resultado).
- **Não adicionar dependências sem aprovação explícita do responsável pelo projeto.**
  Toda dependência de execução fica no `pyproject.toml` **e** no `requirements.txt`
  (versão fixa, usada na publicação no Streamlit Community Cloud).
  Ao propor uma, justificar a finalidade concreta.
- Código simples e didático. Evitar abstrações criadas apenas para demonstrar técnica.

## Comandos

```bash
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[app,dev]"
streamlit run app/main.py          # executar a partir da raiz do repositório
pytest                             # testes
ruff check . && ruff format .      # qualidade de código
```

## Fluxo de trabalho

1. Trabalhar por versões pequenas (ver `docs/roteiro.md`). Uma versão só é concluída
   quando **todos** os testes passam e os critérios de aceite são atendidos.
2. Antes de concluir: `ruff check .`, `ruff format --check .` e `pytest` sem falhas.
3. Atualizar `CHANGELOG.md` e a documentação afetada.
4. Ao terminar uma tarefa, explicar as decisões técnicas relevantes e as limitações.
5. Privacidade: nunca registrar valores de células em logs; nunca versionar dados reais.
