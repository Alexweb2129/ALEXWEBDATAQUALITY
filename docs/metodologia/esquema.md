# Metodologia — Reconhecimento do esquema

Implementação: `src/alexweb_core/schema/`. Testes: `tests/test_schema_*.py` e
`tests/test_app_explorer.py`.

## Objetivo

Descobrir, para cada coluna da base importada como texto:

- o **tipo computacional**: como o valor é armazenado (texto, inteiro, decimal, data,
  data e hora, lógico);
- a **natureza estatística**: que análises fazem sentido (qualitativa nominal ou ordinal,
  quantitativa discreta ou contínua, temporal, identificador, binária, texto livre,
  constante, vazia).

As duas coisas são diferentes. Um CPF é formado por dígitos, mas não é uma quantidade: a
sua média não tem significado. Um código de cidade numérico é uma categoria. A
classificação automática é uma **sugestão justificada**; o usuário revisa, corrige e
confirma.

## Conformidade e limiar

A **conformidade** de uma coluna com um tipo é a proporção dos valores preenchidos
compatíveis com esse tipo:

    conformidade = valores compatíveis / valores preenchidos

Ausentes não entram no cálculo. A conta é feita por **registro**, não por valor distinto:
um único valor inválido repetido em metade das linhas pesa metade.

Um tipo só é sugerido quando a conformidade atinge **95%** (`CONFORMITY_THRESHOLD`, em
`config.py`). Abaixo disso a coluna permanece como texto, classificada provisoriamente
como categorias, com um alerta que informa a proporção encontrada. Exemplo: 11 datas
válidas e um `31/02/2024` dão 91,7% — a coluna continua como texto e o alerta sugere a
revisão. Se o usuário escolher "data", o valor inválido passa a ser contado como **não
conforme** e aparece entre os exemplos.

### Ordem de avaliação

Os tipos são testados nesta ordem, e a avaliação para no primeiro que atinge o limiar:

1. **lógico** — pares `true/false`, `verdadeiro/falso`, `sim/não`, `s/n`, `yes/no`, `y/n`,
   sem diferenciar maiúsculas e acentos de `não`/`nao`. Só um par é aceito por coluna;
2. **número** — inteiro ou decimal (ver abaixo);
3. **data** — data, ou data e hora se algum valor tiver horário diferente de 00:00:00.

`0` e `1` são números, não lógicos: sem outro indício, a coluna é inteira e binária.

## Números

| Formato | Exemplos aceitos | Rejeitados |
|---|---|---|
| Brasileiro | `1234`, `1.234`, `1.234,56`, `-0,5`, `R$ 9,90`, `12,5%` | `12.34`, `1.2345` |
| Internacional | `1234.56`, `1,234.56`, `1.5e3` | `1.234,56`, `1,23,456` |

- O separador de milhar só é aceito em grupos de exatamente três dígitos.
- `R$` (prefixo) e `%` (sufixo) são removidos. Percentuais ficam na escala de 0 a 100
  (`12,5%` → 12,5); a conversão para proporção, se desejada, é um tratamento explícito.
- A coluna é **inteira** quando nenhum valor tem parte decimal; caso contrário, decimal.
- Inteiros são mantidos com precisão exata (`Int64`), sem passar por ponto flutuante.

### Ambiguidade

Escolhe-se o formato que interpreta mais registros. Quando os dois interpretam os mesmos
registros **com valores diferentes** (`1.234` = mil duzentos e trinta e quatro ou um
vírgula dois três quatro), a coluna é marcada como **ambígua** e o usuário responde a
uma pergunta antes de confirmar o esquema. A sugestão inicial é o formato brasileiro em
arquivos CSV e o internacional em Excel, porque células numéricas do Excel são gravadas
no padrão internacional.

## Datas

- Formatos ISO: `2024-03-15`, `2024-03-15 10:30`, `2024-03-15T10:30:00`.
- Formatos locais com `/`, `-` ou `.`: `15/03/2024`, `15-03-2024 10:30`, `15.03.2024`.
- Datas inexistentes (`31/02/2024`) são rejeitadas.
- Anos com dois dígitos não são aceitos automaticamente.

### Dia/mês ou mês/dia

| Evidência nos valores | Decisão |
|---|---|
| algum primeiro componente > 12 (`25/12/2024`) | dia/mês/ano |
| algum segundo componente > 12 (`12/25/2024`) | mês/dia/ano |
| nenhum valor decide (`03/04/2024`) | dia/mês/ano, **ambígua**: pergunta ao usuário |
| há evidência para as duas ordens | dia/mês/ano, com alerta |

## Identificadores

Valores numéricos permanecem como **texto identificador** quando:

- algum valor começa com zero (`007`, `01310100`) — a conversão perderia o zero;
- todos têm o mesmo número de dígitos, 8 ou mais (CPF, CEP e códigos sem máscara);
- 95% ou mais seguem o padrão de CPF (`000.000.000-00`), CNPJ (`00.000.000/0000-00`),
  CEP (`00000-000`) ou e-mail.

Inteiros sem zeros à esquerda são marcados como identificador quando o **nome** da coluna
sugere isso (`id`, `cod`, `codigo`, `cpf`, `cnpj`, `cep`, `matricula`, `telefone`,
`chave`, `uuid`, `protocolo`; sem diferenciar acentos e maiúsculas) e há 90% ou mais de
valores distintos, ou quando formam uma sequência de inteiros consecutivos sem repetição
(10 registros ou mais). Com nome sugestivo e muitas repetições (`cod_cidade`), a coluna é
qualitativa nominal.

## Natureza estatística sugerida

| Situação | Natureza |
|---|---|
| todos ausentes | vazia |
| um único valor distinto | constante |
| lógico | binária |
| data ou data e hora | temporal |
| decimal | quantitativa contínua |
| inteiro com dois valores distintos | binária |
| inteiro (demais casos) | quantitativa discreta |
| texto com dois valores distintos | binária |
| texto quase todo distinto (≥ 90%, 10+ registros) | texto livre se longo (3+ palavras ou 30+ caracteres em média), senão identificador |
| texto (demais casos) | qualitativa nominal |

A natureza **ordinal** nunca é sugerida: a ordem das categorias (`ruim < regular < bom`)
é conhecimento do domínio. O usuário a escolhe e informa a ordem.

Combinações incompatíveis (por exemplo, data com natureza nominal) são recusadas: a
natureza sugerida é mantida e um alerta explica o motivo.

## Conversão

A base importada nunca é alterada. A conversão gera uma **base tipada** (`Int64`,
`Float64`, `datetime64`, `boolean`, `string`) e uma **máscara de não conformes**
(preenchidos na origem, incompatíveis com o tipo). Na base tipada esses valores ficam
ausentes, para que os cálculos estatísticos os ignorem; a avaliação de qualidade (v0.4)
os conta.

## Desempenho

As interpretações são feitas sobre os **valores distintos** de cada coluna, com operações
vetorizadas, e os resultados são mapeados de volta. Medição com 200 mil registros e seis
colunas de alta cardinalidade (pior caso): inferência ≈ 3 s, conversão < 1 s.

## Limitações conhecidas

- Datas por extenso (`15 de março de 2024`) e anos com dois dígitos ficam como texto.
- A validação dos dígitos verificadores de CPF e CNPJ é feita nas regras de validação
  (v0.5); aqui só se reconhece o formato.
- Moedas além do real e unidades de medida (`kg`, `m²`) não são removidas.
