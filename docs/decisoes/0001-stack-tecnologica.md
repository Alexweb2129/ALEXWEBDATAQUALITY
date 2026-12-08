# 0001 — Stack tecnológica

**Status:** aceita · v0.0

## Contexto
Projeto de portfólio desenvolvido por uma pessoa com apoio de IA, sem orçamento,
com foco em rigor estatístico e boa apresentação visual.

## Decisão
- **Python 3.12**, ambiente `venv` + `pip`, configuração em `pyproject.toml`.
  *Atualização (v0.2.3):* o servidor de publicação usa Python 3.14. O desenvolvimento
  continua em 3.12, e a integração contínua testa as duas versões.
- **Streamlit** como interface: maior velocidade de desenvolvimento e hospedagem gratuita.
- Bibliotecas científicas (pandas, NumPy, SciPy, Plotly, python-calamine, OpenPyXL) entram **na versão em
  que forem necessárias**, nunca antecipadamente.
- **Scikit-learn e Statsmodels ficam fora** da v1.0: nenhuma funcionalidade aprovada depende deles.
- **Pytest** para testes e **Ruff** para padronização de código.

## Alternativas consideradas
Plotly Dash, NiceGUI, FastAPI com HTML/JS e FastAPI com React. Oferecem mais controle
visual ou escalabilidade, ao custo de mais tempo de desenvolvimento, sem necessidade
neste estágio. A separação do núcleo (decisão 0002) mantém a troca de interface possível.

## Consequências
Limites conhecidos do Streamlit (reexecução do script, controle visual parcial,
escalabilidade) são aceitáveis para um projeto de portfólio.
