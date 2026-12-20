# 0011 — Exportação segura e relatório autocontido

**Status:** aceita · v0.8

## Contexto

A exportação precisa ser reimportável, compatível com o Excel brasileiro e segura contra
injeção de fórmulas. O relatório será compartilhado por e-mail e aberto por pessoas que
não conhecem o aplicativo.

## Decisões

1. **openpyxl volta a ser dependência de execução**, só para gravar XLSX (a leitura
   continua com o calamine, decisão 0005). Aprovada pelo responsável pelo projeto; versão
   fixa 3.1.5 no `requirements.txt`. Modo de escrita rápida (*write-only*).
2. **Exportação a partir dos tipos do esquema**: números e datas conformes são reescritos
   no formato escolhido; não conformes saem como estão. Reimportar reproduz os dados.
3. **Neutralização com apóstrofo no CSV** para textos iniciados por `=`, `+`, `-`, `@`,
   tabulação ou retorno de carro, exceto números. No XLSX, tipo texto explícito, sem
   alterar o conteúdo. Proteção ligada por padrão.
4. **Relatório em HTML puro**, sem scripts nem recursos externos, com CSP e escape de todo
   texto. Sem biblioteca de modelos: o HTML é montado em Python com `html.escape`.
5. **Histórico em JSON versionado**, validado ao carregar, usado para reaplicar o
   tratamento.

## Consequências

- O relatório é portátil e seguro de abrir, mas não tem gráficos interativos (ficam no
  aplicativo).
- Textos neutralizados voltam com o apóstrofo na reimportação do CSV; isso é informado e
  pode ser evitado com o XLSX.
- A gravação de XLSX é lenta em bases grandes: gerada sob demanda.
