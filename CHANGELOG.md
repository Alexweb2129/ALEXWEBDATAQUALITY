# Histórico de versões

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
projeto adota o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [0.0.1] — v0.0 Fundação

### Adicionado
- Estrutura do repositório com núcleo analítico (`src/alexweb_core`) separado da
  interface (`app/`).
- Aplicação Streamlit com tema escuro da AlexWeb, logotipo e menu lateral com as
  11 seções previstas, agrupadas em Visão geral, Dados, Análise, Preparação e Sistema.
- Páginas provisórias que descrevem as funcionalidades e a versão prevista de cada uma.
- Dashboard com o roteiro de desenvolvimento.
- Testes de arquitetura que impedem o núcleo de importar o Streamlit.
- Testes de fumaça que abrem a aplicação e renderizam todas as páginas.
- Integração contínua (GitHub Actions) com Ruff e Pytest.
- Documentação: arquitetura, roteiro com critérios de aceite e decisões registradas.
- Instruções compartilhadas para assistentes de IA (`AGENTS.md` e `CLAUDE.md`).
