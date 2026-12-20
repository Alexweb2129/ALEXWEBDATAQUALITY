# Metodologia — Tratamento de dados

Implementação: `src/alexweb_core/treatment/`. Decisão: `docs/decisoes/0010-tratamento-rastreavel.md`.
Testes: `tests/test_treatment.py` e `tests/test_app_treatment.py`.

## Princípios

- **Nada muda sem confirmação.** Cada operação é pré-visualizada com o efeito exato
  (registros removidos, células alteradas, células imputadas e exemplos antes → depois).
- **A base original nunca é alterada.** A base tratada é refeita a partir dela e da lista
  de operações; desfazer volta exatamente ao estado anterior.
- **A ordem importa.** As operações são aplicadas na ordem em que foram confirmadas.
- **Imputar não cria informação.** As células imputadas são contadas e exibidas ao lado
  do DQS: a completude sobe, mas o valor imputado é uma estimativa.
- **Outliers nunca são removidos automaticamente.** Remover registros exige uma condição
  escrita pelo usuário.

## Operações

| Operação | Efeito | Observações |
|---|---|---|
| Remover duplicados | Mantém a primeira ocorrência | Mesmo critério da Unicidade: registros inteiros ou chave; registros vazios não são tocados |
| Remover registros por condição | Ausente, não conforme, igual a, menor que, maior que | "Menor/maior que" só em colunas numéricas ou de data, com o valor no formato da coluna; "igual a" compara sem espaços nas pontas |
| Imputar ausentes | Preenche só células ausentes | Média e mediana (numéricas), moda (a mais frequente; empate: a primeira na base) ou valor informado (conferido com o tipo da coluna) |
| Marcar não conformes como ausentes | Valores incompatíveis com o tipo viram ausentes | Use antes de imputar para incluí-los |
| Remover espaços extras | Apara as pontas e reduz espaços repetidos | Um texto só de espaços vira ausente |
| Unificar variantes | Grafia predominante do grupo | Mesmo critério da Consistência (sem acentos, caixa e espaços; empate: a primeira) |
| Padronizar caixa | MAIÚSCULAS, minúsculas ou Primeiras Maiúsculas | |
| Substituir valor | Valor exato → novo valor | Novo valor vazio torna as células ausentes |
| Padronizar datas | Reescreve as datas válidas em dd/mm/aaaa | Ordem conforme o esquema; datas inexistentes ficam como estão |

### Valor de imputação

- **Média** e **mediana** (tipo 7) dos valores válidos; não conformes ficam fora do
  cálculo (com aviso).
- O valor é gravado **no formato da coluna**: vírgula decimal no padrão brasileiro, sem
  separador de milhar. Em colunas de inteiros, arredondamento para o inteiro mais próximo
  (metade para cima); nas decimais, o número de casas da coluna (até 6). O valor exato e o
  arredondamento aparecem na pré-visualização.
- O valor é **fixado ao confirmar** e aparece no histórico.

## Efeito medido

Cada operação é comparada com a base anterior:

- **registros removidos**: registros que deixaram de existir;
- **células alteradas**: células cujo texto mudou (ausente ↔ preenchido inclusive);
- **células imputadas**: células ausentes preenchidas por imputação. A contagem total
  considera só as que continuam preenchidas no fim do tratamento.

## Exemplo calculado à mão

Base de `dqs.md` (id, cidade, valor) com a regra "valor ≥ 0" e chave `id`:

1. Remover espaços extras de `cidade`: "Rio␣" → "Rio" (1 célula).
2. Unificar variantes de `cidade`: "são paulo" → "São Paulo" (1 célula).
3. Imputar `valor` pela mediana de {100, 250, −30, 80}: (80 + 100)/2 = **90** (1 célula
   imputada, 1/15 = 6,7% das células).

Resultado: C = 14/15, U = 0,8, K = 1, V = 13/14 → **DQS = 91,5** (antes, 77,2). A mediana
incluiu o −30, que viola a regra: corrigir os não conformes antes de imputar mudaria o
valor. A imputação pela média seria 400/4 = 100.

## Base de exemplo

Na base de vendas fictícias, quatro operações corrigem exatamente os problemas plantados:
remover duplicados (3 registros), remover espaços extras de `uf` (3 células), unificar
variantes de `canal` (4 células) e padronizar as datas de `data_pedido` (2 células). Depois
delas, unicidade e consistência ficam em 100%.

## Limitações

- O tratamento não altera o esquema: converter unidades, dividir ou criar colunas fica
  fora desta versão.
- Cada mudança reaplica todas as operações (limite de 100 operações).
- A imputação é simples (um valor por coluna); métodos condicionais ou por modelo não
  estão disponíveis, de propósito: são difíceis de explicar e de auditar.
