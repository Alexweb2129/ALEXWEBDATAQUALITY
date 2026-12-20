# 0010 — Tratamento rastreável: base original + lista de operações

**Status:** aceita · v0.7

## Contexto

O tratamento precisa de desfazer exato, comparação antes/depois e histórico que possa ser
exportado (v0.8). Guardar cópias da base a cada passo consome memória e não explica o que
mudou; alterar a base no lugar perde a original.

## Decisões

1. **Estado = base original + lista de operações.** A base tratada é sempre recalculada a
   partir da original. Desfazer remove a última operação e reaplica as demais.
2. **As operações trabalham sobre a base de texto** (a mesma que sai da importação,
   decisão 0004). Esquema, estatísticas, qualidade, regras, outliers e correlações são
   recalculados sobre o resultado, sem código especial para dados tratados.
3. **O esquema escolhido é mantido.** Tipo, natureza, formatos e ordem das categorias não
   mudam com o tratamento; só as contagens (válidos, conformes, distintos) são
   recalculadas.
4. **Operações imutáveis e determinísticas.** Valores calculados (média, mediana, moda)
   são fixados ao criar a operação e gravados no texto, no formato da coluna (vírgula
   decimal no padrão brasileiro; inteiros arredondados metade para cima; casas decimais
   iguais às da coluna).
5. **Confirmação explícita.** Toda operação é pré-visualizada (registros removidos,
   células alteradas e imputadas, exemplos antes → depois) e só é aplicada com o botão
   de confirmação.
6. **Células imputadas são contadas** até o fim do tratamento e exibidas ao lado do DQS.
7. **Índice original preservado:** "registro" continua a ser a posição na base importada,
   também depois de remoções.

## Consequências

- Desfazer é exato por construção (testado com `assert_frame_equal`).
- Cada mudança reaplica todas as operações: custo linear no número de operações (limite
  de 100), aceitável para as bases do aplicativo (até 200 mil linhas por padrão).
- O histórico é uma lista de objetos simples, pronta para virar JSON na v0.8.
- Operações que precisariam mudar o esquema (converter unidades, criar colunas) ficam
  fora desta versão.
