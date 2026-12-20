# Metodologia — Exportação, relatório e histórico

Implementação: `src/alexweb_core/export/`, `src/alexweb_core/reporting/` e
`src/alexweb_core/treatment/serialization.py`. Decisão: `docs/decisoes/0011-exportacao-segura.md`.
Testes: `tests/test_export.py` e `tests/test_app_reports.py`.

## Exportação da base

A base exportada pode ser a **tratada** (a que as análises usam) ou a **original**.

| | CSV brasileiro | CSV internacional | XLSX |
|---|---|---|---|
| Separador | `;` | `,` | — |
| Decimal | vírgula | ponto | número do Excel |
| Datas | dd/mm/aaaa | aaaa-mm-dd | data do Excel (exibida dd/mm/aaaa) |
| Codificação | UTF-8 com BOM | UTF-8 | — |
| Ausentes | campo vazio | campo vazio | célula vazia |

- Números e datas **conformes com o tipo** do esquema são reescritos no formato
  escolhido, sem separador de milhar e com a representação mais curta que reproduz o
  número (2065,95, nunca 2065,9500000001). Símbolos como `R$` e `%` não são gravados.
- Valores **não conformes** e colunas de texto e lógicas saem **como estão**; a
  quantidade de não conformes é informada.
- No XLSX, inteiros acima de 2⁵³ (9.007.199.254.740.992) são gravados como texto: o Excel
  guardaria um número aproximado.

### Reimportação

Critério de aceite: **reimportar uma exportação reproduz os dados**. O teste
`test_reimport_reproduces_the_data` exporta as bases de exemplo nos três formatos,
reimporta cada arquivo pelo mesmo caminho do aplicativo e confere, coluna a coluna, o
tipo inferido e os valores tipados, além do texto dos valores não conformes.

Única exceção prevista: textos neutralizados contra injeção de fórmulas no CSV voltam
com o apóstrofo. Para uma cópia exata, desligue a proteção (o aplicativo avisa do risco)
ou use o XLSX, que protege sem alterar o conteúdo.

## Injeção de fórmulas (CSV injection)

Uma planilha pode executar como fórmula um texto que começa com `=`, `+`, `-` ou `@`
(e também tabulação ou retorno de carro), por exemplo `=HYPERLINK("http://…")`. É uma
falha conhecida (OWASP, *CSV Injection*).

- **CSV:** esses textos recebem um apóstrofo no início (`'=HYPERLINK(…)`). **Números não
  são alterados**: `-30`, `-1.234,56`, `+5` e `-1e3` são reconhecidos como números (formato
  brasileiro ou internacional) e ficam como estão. O cabeçalho também é protegido.
- **XLSX:** todo texto é gravado com o tipo *texto*; nada vira fórmula e o conteúdo não
  muda.
- A proteção vem ligada; desligá-la exibe um aviso.

## Relatório de diagnóstico (HTML)

- Um único arquivo HTML, **sem scripts e sem recursos externos** (fontes, imagens, CSS
  externo), com política de segurança de conteúdo (CSP) `default-src 'none'`. Abre sem
  internet e pode ser salvo em PDF pela impressão do navegador.
- Todo texto vindo da base (nomes de colunas, valores, descrições) é escapado: um valor
  como `<script>` aparece como texto, nunca é executado.
- Conteúdo: resumo (registros, colunas, ausentes, DQS, cobertura, tratamento e células
  imputadas), dimensões da qualidade com numerador e denominador, problemas encontrados,
  esquema, estatística descritiva das variáveis quantitativas, regras de validação,
  potenciais valores atípicos (com os limiares usados) e tratamento aplicado.
- O relatório descreve a **base ativa** (tratada, se houver tratamento), com o DQS da
  base original para comparação.

## Histórico do tratamento (JSON)

Formato `alexweb-data-quality/tratamento`, versão 1: lista de operações com tipo,
parâmetros (inclusive o valor de imputação fixado), descrição e efeito. Ao carregar:

- só tipo e parâmetros são usados; o efeito é recalculado na base atual;
- o arquivo é validado (formato, versão, tipos conhecidos, parâmetros esperados e do tipo
  certo, no máximo 100 operações e 200 KB); qualquer problema é explicado em português;
- as operações são reaplicadas sobre a base original e substituem o tratamento atual.

O teste `test_history_round_trip_reproduces_treatment` confirma que salvar e carregar o
histórico reproduz exatamente a base tratada.

## Desempenho

Base de 150 mil registros × 11 colunas: CSV em cerca de 1,6 s; XLSX em cerca de 15 s (a
gravação de Excel é mais lenta). Por isso o XLSX é gerado só quando o usuário pede, e cada
arquivo é guardado na sessão até a base mudar.
