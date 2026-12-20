# Metodologia — Qualidade dos dados e Data Quality Score (DQS)

Implementação: `src/alexweb_core/quality/`. Testes: `tests/test_quality.py`,
`tests/test_datasets.py` e `tests/test_app_quality.py`. Versão da metodologia: **1.0**.

## Natureza do indicador

O DQS é uma **metodologia própria** do projeto, inspirada nas dimensões de qualidade
descritas na literatura de gestão de dados (DAMA-DMBOK, ISO/IEC 25012). **Não é um padrão
estabelecido.** Ele resume, de 0 a 100, a conformidade da base com os critérios
efetivamente avaliados.

- Avalia **qualidade estrutural**: presença, repetição, coerência de forma e conformidade
  com regras. Não avalia veracidade, atualidade ou acurácia: um valor pode estar no
  formato certo e ser falso.
- Um **DQS de 100** significa conformidade integral com os critérios avaliados, nunca
  "dados corretos".
- A interface diz "não conforme com a regra", nunca "dado errado".

## Dimensões

Notação: n registros, m colunas. Cada nota vai de 0 a 1.

| Dimensão | Nota | Numerador | Denominador |
|---|---|---|---|
| Completude | C = 1 − M / (n · m_e) | M = células ausentes nas colunas esperadas | células das colunas esperadas (m_e: todas, exceto as marcadas como opcionais) |
| Unicidade | U = 1 − D / n_u | D = registros que repetem um anterior | n_u = registros não totalmente vazios; com chave, os de chave completa |
| Consistência | K = 1 − I / E | I = células com ao menos uma inconsistência | E = células preenchidas das colunas de texto e de data |
| Validade | V = 1 − F / E_V | F = células que violam ao menos uma regra | E_V = células preenchidas |

### Completude

- Ausentes são as células vazias ou com os textos de ausência definidos na importação
  ("NA", "-", …). Valores preenchidos, mas incompatíveis com o tipo, **não** são ausentes:
  contam na Validade.
- O usuário pode marcar colunas como **opcionais** (por exemplo, observações): elas saem
  do denominador, mas continuam listadas. A obrigatoriedade é tratada **só aqui**, para
  não penalizar a mesma falta em duas dimensões.

### Unicidade

- **Sem chave:** compara os registros inteiros. Três registros iguais contam **duas**
  repetições: o primeiro é legítimo.
- **Com chave** (colunas escolhidas pelo usuário, como o número do pedido): compara só a
  chave, entre os registros com a chave completa. Uma duplicata exata também é
  duplicata de chave; por isso, com chave, só a chave é usada, para não contar o mesmo
  problema duas vezes. Repetições de chave geram alerta crítico.
- Registros totalmente vazios ficam fora: são problema de completude.

### Consistência

Verificações automáticas, sem regras do usuário:

| Verificação | Colunas | Critério |
|---|---|---|
| Espaços extras | texto | espaço no início ou no fim, ou dois espaços seguidos |
| Variante de caixa ou acento | texto | mesmo valor ao ignorar caixa, acentos e espaços, mas grafia diferente da **predominante** |
| Formato de data | data, data e hora | forma diferente da predominante na coluna |

- A forma **predominante** é a mais frequente; em caso de empate, a que aparece primeiro.
  Exemplo: "São Paulo" (5 vezes) e "SAO PAULO" (2 vezes) → as 2 células da segunda
  grafia são inconsistentes.
- A forma de uma data troca grupos de 4 dígitos por `AAAA` e os demais por `N`:
  `01/03/2024` e `1/3/2024` → `N/N/AAAA`; `2024-03-01` → `AAAA-N-N`.
- Uma célula com mais de uma inconsistência conta **uma vez**.
- Números não passam por esta verificação: o formato numérico é confirmado no esquema,
  e valores fora dele já são não conformes (Validade).

### Validade

- O **tipo de cada coluna**, confirmado no esquema, é uma regra que vale para toda
  célula preenchida. Por isso a Validade é avaliável sempre que há células preenchidas, e
  a tela informa "regras do usuário: 0" quando só o esquema foi verificado.
- As regras do usuário (intervalos, listas de valores, formatos, CPF/CNPJ/CEP;
  ver `validacao.md`) somam-se ao tipo. **Regras sobrepostas** não inflam a nota: a contagem é por célula (uma célula
  que viola "≥ 0" e "entre 0 e 100" conta uma vez); as ocorrências de cada regra são
  informadas à parte.
- A **severidade não entra na fórmula**. Pesos de severidade e tetos são arbitrários e
  dificultam a leitura; problemas críticos aparecem como **alertas** ao lado do DQS.

## Agregação

    DQS = 100 · Σ(w_d · nota_d) / Σ(w_d),   somando só as dimensões avaliáveis
    w_d = 1 (padrão; o usuário pode usar pesos de 1 a 5)
    Cobertura = dimensões avaliadas / 4

- Uma dimensão é **não avaliável** quando o denominador é zero. Ela sai da média e
  **nunca vale 0 nem 100**; o motivo é exibido.
- **Base vazia** (sem registros) ou nenhuma dimensão avaliável: DQS **não calculável**.
- **Base totalmente ausente:** C = 0 e as demais não avaliáveis → DQS = 0, cobertura 1/4.
- **Exibição:** uma casa decimal, com arredondamento comum, mas um valor menor que 100
  **nunca é exibido como 100** (99,97 aparece como 99,9), para não sugerir ausência de
  problemas. Os cálculos usam o valor exato.

## Exemplo calculado à mão

Base com 5 registros; a chave é `id`.

| id | cidade | valor |
|---|---|---|
| 1 | São Paulo | 100 |
| 2 | são paulo | 250 |
| 3 | *(vazio)* | −30 |
| 3 | Rio | 80 |
| 5 | "Rio␣" *(espaço no fim)* | *(vazio)* |

| Dimensão | Numerador | Denominador | Nota |
|---|---|---|---|
| Completude | 2 ausentes | 5 × 3 = 15 células | 13/15 = 0,8667 |
| Unicidade (chave `id`) | 1 repetição (id 3) | 5 chaves | 4/5 = 0,8000 |
| Consistência | 2 ("são paulo" é variante de "São Paulo", que aparece antes no empate 1 a 1; "Rio␣" tem espaço extra) | 4 células de texto preenchidas | 2/4 = 0,5000 |
| Validade (só o esquema) | 0 | 13 células preenchidas | 1,0000 |

**DQS = 100 × (0,8667 + 0,8 + 0,5 + 1) / 4 = 79,2**, cobertura 4/4.

**Com a regra do usuário "valor ≥ 0":** −30 viola → V = 12/13 = 0,9231 e
**DQS = 100 × (0,8667 + 0,8 + 0,5 + 0,9231) / 4 = 77,2**.

**Depois de um tratamento** (v0.7): aparar espaços, padronizar a caixa e imputar o
`valor` ausente pela mediana de {100, 250, −30, 80} = 90:
C = 14/15, U = 0,8, K = 1, V = 13/14 → **DQS = 91,5**, com 1 célula imputada (6,7%).

Duas lições do exemplo:

1. A mediana usada na imputação incluiu o valor não conforme −30: **a ordem das
   operações importa** (corrigir os não conformes antes de imputar).
2. O DQS subiu com a imputação, mas o dado **não ficou mais verdadeiro**. Por isso, o
   DQS da base tratada é sempre exibido com a quantidade de células imputadas.

Os três cálculos são testes automatizados (`tests/test_quality.py`), com tolerância 1e-9.
O terceiro também é reproduzido com as operações de tratamento da v0.7
(`tests/test_treatment.py`; ver `tratamento.md`).

## Base de vendas fictícias

A avaliação encontra exatamente os problemas plantados na base de exemplo
(`tests/test_datasets.py`): 3 registros duplicados, 9 UFs e 15 satisfações ausentes,
4 variantes de caixa no canal, 3 UFs com espaço extra, 2 datas em outro formato e
1 data inexistente.

## Taxa de detecção dos problemas plantados

Critério de aceite da v1.0: pelo menos 95% dos problemas plantados nas bases sintéticas
são detectados. `tests/test_detection.py` mede isso sem olhar o gabarito:

1. Para cada semente, gera a base de vendas **limpa** e a **com problemas** (mesma semente)
   e obtém, pela diferença entre as duas, a posição de cada problema plantado: 42 por base,
   em dez tipos (ausentes, duplicados, variantes de caixa, espaços extras, datas em outro
   formato ou inexistentes, CPFs inválidos, quantidade negativa e valores extremos).
2. Roda apenas as análises automáticas da aplicação, com a configuração padrão: avaliação
   de qualidade, valores não conformes com o tipo, as **regras sugeridas** pela própria
   aplicação (CPF e não negativo) e o escore z robusto em `valor_total`.
3. Um problema conta como detectado quando o registro e a coluna dele são apontados por
   alguma dessas análises.

| Sementes | Problemas plantados | Detectados | Taxa |
|---|---:|---:|---:|
| 1 a 20 | 840 | 840 | **100%** |

O teste falha se a taxa ficar abaixo de 95% e confere, para a base padrão (semente 2024),
que cada problema individual foi encontrado.

## Padrões de ausência

Além da completude, a avaliação mostra as ausências por coluna e as **combinações de
colunas ausentes no mesmo registro**. Os padrões ajudam a levantar hipóteses sobre o
mecanismo de ausência (MCAR, MAR, MNAR), mas o mecanismo **não pode ser identificado só
pelos dados**: depende de como eles foram coletados.

## Testes

- Os três exemplos acima (valores-ouro).
- Base perfeita → 100; base vazia → não calculável; base toda ausente → 0 com cobertura 1/4.
- Testes de propriedade (`tests/test_properties.py`): em bases aleatórias, cada dimensão
  e o DQS ficam entre 0 e 100 e as contagens nunca passam do total avaliado.
- Propriedades: o DQS não muda ao reordenar os registros; regras idênticas não mudam a
  Validade; remover duplicatas exatas leva a Unicidade a 1; colunas opcionais saem da
  completude; pesos não positivos são recusados.

## Limitações

- O DQS depende das regras e da configuração (chave, colunas opcionais, pesos): só é
  comparável entre avaliações com a **mesma configuração e versão da metodologia**.
- Todas as células pesam igual: um problema grave concentrado em poucas células pesa
  pouco na nota. Os alertas críticos compensam em parte.
- Pesos iguais são uma convenção, não um resultado empírico.
- As verificações de consistência são simples e conservadoras: não detectam sinônimos
  ("SP" e "São Paulo"), erros de digitação ("Sao Paolo") nem relações entre colunas.
