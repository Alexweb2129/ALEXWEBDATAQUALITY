# 0005 — Leitor de Excel: python-calamine

**Status:** aceita · v0.1.1 · substitui o item 5 da decisão 0004

## Contexto
Com o openpyxl, importar um .xlsx de 200 mil registros e 10 colunas levava cerca de 51 s,
e cerca de 90% desse tempo era da própria biblioteca. Nenhum ajuste no código do projeto
reduziria esse tempo de forma significativa.

## Decisão
Ler arquivos .xlsx com o **python-calamine** (licença MIT), leitor escrito em Rust.

| Medição (200 mil registros × 10 colunas) | openpyxl | calamine |
|---|---|---|
| Importação completa | ~51 s | ~4 s |

## Segurança
- A inspeção prévia do ZIP continua igual: recusa de macros e limite de tamanho descompactado.
- O calamine não processa definições de entidades (DTD). Arquivos com ataques XXE ou
  "billion laughs" são recusados em milissegundos. Os testes
  `test_billion_laughs_e_recusado_sem_expandir_entidades` e
  `test_xxe_nao_le_arquivos_do_servidor` comprovam isso.
- Com isso, o `defusedxml` deixou de ser necessário e foi removido das dependências.

## Consequências
- (Atualização, v0.8: o openpyxl voltou ao núcleo só para gravar XLSX; ver decisão 0011.)
- O openpyxl sai das dependências do núcleo e fica só no ambiente de desenvolvimento, para
  gerar os arquivos de teste. Volta ao núcleo na v0.8, para gravar os arquivos exportados.
- Benefício adicional: o calamine informa as células mescladas, e a importação passa a
  avisar o usuário quando elas existem.
