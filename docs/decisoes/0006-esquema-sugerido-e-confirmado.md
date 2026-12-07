# 0006 — Esquema sugerido com limiar de conformidade e confirmado pelo usuário

**Status:** aceita · v0.2

## Contexto

Tipos inferidos automaticamente erram em casos importantes no Brasil: identificadores com
zeros à esquerda, vírgula decimal, datas `dd/mm` × `mm/dd`. Um erro de tipo contamina
todas as análises seguintes (média de CPF, datas trocadas).

## Decisões

1. **Inferência determinística, com justificativa.** Regras explícitas e documentadas
   (`docs/metodologia/esquema.md`); cada coluna recebe uma explicação em português.
   Sem modelos estatísticos ou de linguagem.
2. **Limiar de conformidade de 95%.** Tolera poucos erros de digitação sem aceitar
   colunas mistas. Abaixo do limiar a coluna fica como texto, com alerta.
3. **Ambiguidade é perguntada, não adivinhada.** Datas e números com duas leituras
   possíveis bloqueiam a confirmação até o usuário responder.
4. **Identificadores protegidos.** Zeros à esquerda, tamanho fixo longo e padrões de CPF,
   CNPJ e CEP mantêm a coluna como texto.
5. **Tipo computacional e natureza estatística são independentes**, com uma tabela de
   combinações válidas.
6. **Base original preservada.** A conversão gera uma base tipada separada e uma máscara
   de valores não conformes.

## Consequências

- Bases pequenas com um erro podem ficar abaixo de 95% (1 erro em 12 = 91,7%); o alerta
  orienta a correção manual do tipo.
- As análises das próximas versões usam a base tipada e o esquema confirmado.
