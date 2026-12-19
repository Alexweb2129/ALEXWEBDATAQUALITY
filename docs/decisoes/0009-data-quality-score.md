# 0009 — Data Quality Score: metodologia própria, por célula, com cobertura

**Status:** aceita · v0.4

## Contexto

Um índice único de qualidade é útil para comunicação, mas fácil de manipular ou de ler
errado: dimensões sem dados viram 0 ou 100, problemas são contados duas vezes e a nota
parece afirmar que os dados são verdadeiros.

## Decisões

1. **Quatro dimensões** (completude, unicidade, consistência, validade), cada uma como
   `1 − afetados / avaliados`, com numerador e denominador exibidos.
2. **Contagem por célula** (ou por registro, na unicidade), com união das verificações:
   um problema conta uma vez em cada dimensão.
3. **Fronteiras explícitas** para evitar dupla contagem: obrigatoriedade só na
   completude; formato numérico só na validade (via esquema); com chave definida, a
   unicidade usa só a chave.
4. **Dimensões não avaliáveis saem da média**, com o motivo; base vazia → "não
   calculável"; a cobertura é sempre exibida.
5. **Severidade fora da fórmula**: problemas críticos viram alertas ao lado da nota.
6. **Pesos iguais por padrão**, configuráveis de 1 a 5.
7. **Exibição** com uma casa decimal, sem nunca arredondar para 100 uma nota menor.
8. A metodologia tem **versão** (1.0) e está em `docs/metodologia/dqs.md`.

## Consequências

- A nota é fácil de explicar (cada dimensão é uma proporção com numerador e denominador) e
  reproduzível, mas comparável apenas com a mesma configuração e versão.
- Problemas raros e graves pesam pouco na nota; os alertas e a lista de problemas são
  parte obrigatória da apresentação.
