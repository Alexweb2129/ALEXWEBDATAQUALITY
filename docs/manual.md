# Manual de uso

Guia passo a passo do **AlexWeb Data Quality**, da planilha bruta à base tratada e ao
relatório de diagnóstico. Não é preciso saber programar.

> Aplicação online: [alexweb-dataquality.streamlit.app](https://alexweb-dataquality.streamlit.app)

## Antes de começar

- **Formatos aceitos:** CSV e Excel (.xlsx), até 25 MB, 200 mil registros e 500 colunas.
- **Privacidade:** a base fica só na memória da sua sessão no navegador. Nada é gravado,
  enviado a outros serviços ou registrado em logs. Fechar a aba descarta tudo. Mesmo
  assim, evite enviar dados pessoais reais a uma aplicação pública de demonstração.
- **Sem arquivo à mão?** Use uma das bases de exemplo (passo 1).

O menu lateral segue a ordem natural do trabalho. Você pode voltar a qualquer página a
qualquer momento: os resultados são recalculados quando algo muda.

## 1. Importação de Dados

1. Envie o arquivo ou, em **Sem um arquivo à mão? Use uma base de exemplo**, escolha uma
   e clique em **Abrir exemplo**:
   - **Vendas fictícias**: 300 pedidos com problemas de qualidade conhecidos
     (duplicados, CPFs inválidos, quantidades negativas, datas em formatos misturados,
     variantes como `SP` e `SP `).
   - **Quarteto de Anscombe**: quatro conjuntos com as mesmas estatísticas e formas
     completamente diferentes.
2. Confira o que foi detectado: codificação, separador, aba (no Excel), linha do
   cabeçalho e textos lidos como ausentes (`NA`, `N/A`, `null`, `-`…). Tudo pode ser
   corrigido.
3. Clique em **Usar esta base nas análises**.

## 2. Data Explorer

Mostra a base como foi lida (a tabela permite ordenar e buscar) e o **esquema**: o tipo de cada coluna
(texto, inteiro, decimal, data, lógico), a natureza estatística (nominal, ordinal,
discreta, contínua, temporal, identificador) e a justificativa de cada sugestão.

- Quando a leitura é ambígua (`03/04/2024` é 3 de abril ou 4 de março?), a aplicação
  pergunta: escolha a leitura e clique em **Confirmar interpretação**.
- Corrija o que for preciso e clique em **Confirmar esquema**. As análises funcionam sem a
  confirmação, mas avisam que o esquema ainda é uma sugestão.

## 3. Estatística Descritiva

Escolha uma coluna para ver média, mediana, modas, quartis, percentis, desvio padrão, CV,
assimetria e curtose, com gráficos adequados à natureza da variável (histograma e boxplot
para números, frequências para categorias, série por período para datas).

- O **n válido** aparece sempre. Medidas que não se aplicam mostram "—" com o motivo.
- As convenções seguem o Excel: `QUARTIL.INC`, `VAR.A`, `DESVPAD.A`.

## 4. Data Quality

Avalia quatro dimensões e resume tudo no **Data Quality Score** (DQS, de 0 a 100):

| Dimensão | Pergunta |
|---|---|
| Completude | Os campos obrigatórios estão preenchidos? |
| Unicidade | Há registros repetidos (inteiros ou por chave)? |
| Consistência | O mesmo valor aparece escrito de jeitos diferentes? |
| Validade | Os valores obedecem ao tipo e às regras definidas? |

- Indique as colunas em que a ausência é aceitável e a chave dos registros, e ajuste os
  pesos se alguma dimensão for mais importante para você.
- Cada dimensão mostra numerador, denominador e exemplos. A lista de problemas é ordenada
  pelo impacto.

## 5. Validação de Dados

Define regras de negócio: intervalo, não negativo, valores permitidos, e-mail, telefone,
UF, data não futura, CPF, CNPJ (inclusive o alfanumérico) e CEP.

- A aplicação **sugere regras** a partir dos dados; você decide quais adotar.
- Cada regra mostra ocorrências, exemplos e uma sugestão de tratamento.
- Salve o conjunto em JSON para reaplicar em outra base.
- Valores fora da regra são chamados de **não conformes com a regra**, e as regras
  alimentam a dimensão Validade do DQS.

## 6. Outliers

Compara três métodos de detecção de **potenciais valores atípicos**: IQR (cercas de
Tukey), escore z e escore z robusto (MAD), com limiares ajustáveis.

- Veja os registros sinalizados e investigue antes de decidir. **Nada é removido
  automaticamente:** um valor extremo pode ser legítimo (uma venda grande) ou um erro de
  digitação.

## 7. Correlações

Escolha duas ou mais colunas numéricas para ver covariância, Pearson e Spearman, mapa de
calor e dispersão de cada par.

- **Pearson** mede relação linear; **Spearman**, relação monotônica e é menos sensível a
  valores extremos. Quando os dois divergem muito, olhe o gráfico de dispersão.
- Correlação não é causalidade.

## 8. Tratamento de Dados

Aplique operações uma a uma: remover duplicados, remover registros por condição, imputar
ausentes (média, mediana, moda ou valor informado), marcar não conformes como ausentes,
remover espaços extras, unificar variantes, padronizar caixa, substituir valores e
padronizar datas.

1. Escolha a operação e veja a **pré-visualização** (registros removidos, células
   alteradas, exemplos antes → depois).
2. Clique em **Confirmar e aplicar**.
3. Use o **histórico** para **desfazer a última operação** ou **descartar todo o
   tratamento**. A base original
   nunca é alterada.
4. Compare estatísticas e DQS antes e depois. O DQS sobe quando um problema é resolvido,
   e as células imputadas são sempre informadas.

## 9. Relatórios

- **Exportar a base** tratada ou original em CSV brasileiro (`;` e vírgula decimal), CSV
  internacional ou Excel. Textos que começam com `=`, `+`, `-` ou `@` são protegidos
  contra injeção de fórmulas, sem alterar números negativos.
- **Relatório de diagnóstico** em HTML, para enviar ou salvar em PDF pelo navegador.
- **Histórico do tratamento** em JSON, para documentar o que foi feito ou reaplicar as
  mesmas operações em outra base (carregue-o na página Tratamento de Dados).

## 10. Configurações

Resumo dos parâmetros em uso (pesos do DQS, chave, limiares dos métodos de outliers,
regras e operações), limites da aplicação, política de privacidade e o botão **Limpar a
sessão**, que descarta a base e todas as escolhas.

## Perguntas frequentes

**O número da minha planilha virou texto.** Confira o separador decimal na Importação e o
tipo no Data Explorer. Se menos de 95% dos valores forem compatíveis com o tipo, a coluna
fica como texto e os incompatíveis são apontados como não conformes.

**Por que o CPF não virou número?** Identificadores (CPF, CNPJ, CEP, códigos) são mantidos
como texto para preservar os zeros à esquerda.

**Por que o DQS não é 100 numa base sem problemas aparentes?** Veja a lista de problemas
na página Data Quality: espaços extras, variantes de caixa e formatos de data misturados
também contam. Dimensões sem dados para avaliar ficam fora da média.

**Posso usar o resultado em produção?** O projeto é uma demonstração de portfólio. A
metodologia de cada cálculo está documentada em [`docs/metodologia`](metodologia/) e
testada com valores calculados à mão.
