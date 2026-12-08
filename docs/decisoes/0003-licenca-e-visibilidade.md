# 0003 — Licença e visibilidade do código

**Status:** aceita · v0.0

## Decisão
- Licença **"todos os direitos reservados"**: o código pode ser visualizado, mas não
  copiado, modificado ou utilizado sem autorização.
- Repositório **privado durante o desenvolvimento** e **público a partir da v1.0**, como
  prova de autoria no portfólio da AlexWeb. *Revisto na v0.2.1: o repositório passa a
  ser público antes da v1.0 (ver abaixo).*

## Motivos
O objetivo é demonstrar competência, permitindo que visitantes observem o código e o
aplicativo, sem conceder direitos de uso. Começar restritivo é reversível: a licença
pode ser flexibilizada depois, enquanto uma licença aberta não pode ser revogada para
versões já publicadas.

## Revisão (v0.2.1) — repositório público antecipado

O repositório passa a ser público já na v0.2.1. A licença continua a mesma.

- **Motivo:** publicar o aplicativo no Streamlit Community Cloud a partir de um
  repositório público dispensa conceder ao Streamlit acesso aos repositórios privados
  do responsável. Além disso, o desenvolvimento incremental passa a fazer parte do
  portfólio.
- **Verificação prévia:** varredura do código e de todo o histórico de commits, em
  todas as branches, sem segredos nem dados reais (apenas dados sintéticos em
  `tests/fixtures`). O `.gitignore` passou a bloquear `.env`, `secrets.toml`, chaves e
  arquivos de dados fora de `tests/fixtures`.
