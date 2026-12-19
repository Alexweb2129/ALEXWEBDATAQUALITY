# Metodologia — Regras de validação

Implementação: `src/alexweb_core/validation/`. Testes: `tests/test_validation.py`,
`tests/test_datasets.py` e `tests/test_app_validation.py`.

## Princípios

- Uma regra é um **dado declarativo** (tipo, coluna, parâmetros e severidade), não um
  código. Por isso pode ser salva em JSON, reaplicada a outra base e lida por pessoas.
- Uma regra atendida indica **conformidade com a regra**, não que o dado seja verdadeiro.
- Regras **expressam conhecimento do negócio**. O sistema sugere regras, mas nenhuma é
  aplicada sem a escolha do usuário.
- Valores **ausentes** não são verificados: a ausência é tratada só na completude.
- Valores **não conformes com o tipo** (como `31/02/2024` numa coluna de datas) não são
  verificados pelas regras de número e de data: já contam na validade.

## Catálogo

| Regra | Colunas | Critério de conformidade |
|---|---|---|
| Intervalo | número, data | mínimo ≤ valor ≤ máximo (limites inclusivos; um deles pode ficar aberto). Em datas, o limite máximo inclui o dia inteiro |
| Não negativo | número | valor ≥ 0 |
| Data não futura | data | data ≤ hoje (o dia da avaliação) |
| Valores permitidos | qualquer | texto, sem espaços nas pontas, presente na lista (sem diferenciar maiúsculas, salvo escolha contrária) |
| Formato | qualquer | o valor inteiro atende à expressão regular |
| CPF | texto | 11 dígitos, pontuados ou não; dígitos verificadores corretos; não todos iguais |
| CNPJ | texto | 14 posições, numéricas ou alfanuméricas; dígitos verificadores corretos |
| CEP | texto | 8 dígitos (`12345-678` ou `12345678`); diferente de `00000-000` |

Formatos prontos: e-mail, telefone brasileiro, sigla de UF, somente dígitos e somente
letras. Expressões personalizadas têm até 200 caracteres. Expressões com **repetição
dentro de repetição**, como `(a+)+`, são recusadas: podem tornar a verificação
extremamente lenta (*ReDoS*) num servidor compartilhado.

## Validação estrutural de documentos

**Estruturalmente válido não significa existente.** O dígito verificador detecta erros
de digitação, mas um número inventado com verificadores corretos passa. Existência,
situação cadastral e titularidade só podem ser confirmadas em fontes oficiais.

**CPF.** Os 9 primeiros dígitos são multiplicados pelos pesos 10, 9, …, 2. O primeiro
verificador é 11 − (soma mod 11), ou 0 se o resto for 0 ou 1. O segundo repete o
cálculo com os 10 primeiros dígitos e pesos 11, 10, …, 2.

Exemplo: 529.982.247-25. Soma = 5·10 + 2·9 + 9·8 + 9·7 + 8·6 + 2·5 + 2·4 + 4·3 + 7·2 =
295; 295 mod 11 = 9 → 11 − 9 = **2**. Depois, soma = 347; 347 mod 11 = 6 → **5**.

**CNPJ.** Pesos 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2 nas 12 primeiras posições (depois 6,
5, 4, …, 2, incluindo o primeiro verificador), com a mesma regra do resto.

Desde julho de 2026, a Receita Federal também emite **CNPJ alfanumérico**: as 12
primeiras posições podem ter letras maiúsculas, e os dois verificadores continuam
numéricos. O valor de cada caractere no cálculo é o seu código ASCII menos 48 (`0` a `9`
valem 0 a 9; `A` vale 17, `B` vale 18, …). Para os CNPJs numéricos, o resultado é o
mesmo do cálculo tradicional.

Exemplo: 12.ABC.345/01DE-35. Valores 1, 2, 17, 18, 19, 3, 4, 5, 0, 1, 20, 21; soma
ponderada = 459; 459 mod 11 = 8 → **3**. Com o 3, soma = 424; 424 mod 11 = 6 → **5**.

**CEP.** Não tem dígito verificador: a regra confere apenas o formato.

## Severidade

| Severidade | Uso |
|---|---|
| baixa | padronização desejável |
| média | padrão |
| alta | problema que exige atenção; gera **alerta crítico** ao lado do DQS |

A severidade **não altera o DQS** (decisão 0009): ordena os problemas e destaca alertas.

## Integração com o DQS

Cada regra soma suas violações à dimensão **Validade**:

    V = 1 − células que violam o tipo ou alguma regra / células preenchidas

Uma célula que viola várias regras conta **uma vez** (regras sobrepostas não alteram a
nota); as ocorrências de cada regra aparecem à parte. Regras que não se aplicam à coluna
(por exemplo, depois de uma mudança de tipo no esquema) ficam fora da avaliação, com o
motivo exibido.

## Sugestões automáticas

| Sugestão | Quando |
|---|---|
| CPF, CNPJ ou CEP (severidade alta) | ≥ 95% dos valores da coluna de texto têm a forma do documento (ou mais da metade, se o nome da coluna indicar o documento) |
| Não negativo | coluna numérica cujo nome indica quantidade, preço, valor, idade, peso… |
| Data não futura | coluna de data, exceto nomes como vencimento, previsão, prazo e entrega |
| Valores permitidos | coluna qualitativa de texto com 2 a 20 categorias, cada uma com ao menos 2 ocorrências em média; a lista usa a grafia predominante de cada grupo (variantes como "SITE" são problema de consistência, não categorias) |

A lista de valores permitidos parte dos valores atuais: revise-a antes de adotar, ou ela
apenas confirmará o que já existe.

## Arquivo de regras

As regras podem ser baixadas e carregadas em JSON:

```json
{
  "formato": "alexweb-data-quality/regras",
  "versao": 1,
  "regras": [
    {"kind": "NON_NEGATIVE", "column": "quantidade", "severity": "MEDIUM"},
    {"kind": "CPF", "column": "cliente_cpf", "severity": "HIGH"}
  ]
}
```

O arquivo é validado ao carregar (até 200 KB e 200 regras; expressões perigosas recusadas).

## Base de vendas fictícias

As regras sugeridas encontram exatamente os problemas plantados: 2 CPFs com dígito
verificador trocado e 1 quantidade negativa.

## Limitações

- Regras de uma coluna só. Regras entre colunas (data de entrega ≥ data do pedido) e
  integridade referencial ficam para versões futuras.
- "Data não futura" usa a data do servidor no dia da avaliação.
- A verificação de formato não detecta valores plausíveis, mas falsos.
