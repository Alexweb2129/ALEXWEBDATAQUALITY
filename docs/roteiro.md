# Roteiro de desenvolvimento

Cada versão termina funcionando, testada e documentada. Nenhuma versão pode quebrar
funcionalidades já validadas.

**Critérios comuns a todas as versões:** a suíte de testes passa por completo, o núcleo
não importa o Streamlit, `ruff` não aponta problemas, o `CHANGELOG.md` e a documentação
afetada estão atualizados.

## Versões e critérios de aceite

### v0.0 — Fundação ✅
Estrutura do repositório, ambiente, tema escuro, navegação com as 11 seções, testes de
arquitetura e de fumaça, integração contínua, documentação inicial.
- A aplicação abre localmente com tema escuro e menu de 11 itens.
- O teste de arquitetura existe e falha quando o núcleo importa o Streamlit.

### v0.1 — Importação ✅
CSV e XLSX, detecção de codificação e separador, seleção de aba, tokens de ausência,
limites de tamanho, prévia e mensagens de erro.
- Todos os arquivos do conjunto de casos difíceis (latin-1 com `;`, UTF-8 com BOM,
  vírgula decimal, cabeçalho duplicado, XLSX com várias abas, arquivo vazio, só cabeçalho,
  arquivo corrompido) têm o desfecho esperado, sem exceção não tratada.
- O usuário consegue corrigir separador, codificação e aba.
- Arquivos acima do limite são recusados com mensagem clara.

### v0.2 — Esquema ✅
Tipos computacionais com formatos brasileiros, classificação estatística (nominal, ordinal,
discreta, contínua, temporal, identificador, binária, texto livre, constante) e confirmação.
- CPF e CEP preservam zeros à esquerda e são classificados como identificador.
- `1.234,56` é interpretado como 1234,56.
- Datas ambíguas geram pergunta ao usuário.
- Qualquer tipo pode ser corrigido pelo usuário e a mudança se propaga.

### v0.3 — Estatística descritiva e EDA ✅
Medidas de tendência, dispersão, posição e forma; frequências; histogramas, boxplots e
gráficos de categorias; bases de referência e gerador de bases sintéticas.
- Todas as estatísticas batem com valores calculados à mão (tolerância 1e-9) e com as
  funções `.INC` do Excel.
- Casos não aplicáveis aparecem com o motivo; o n válido é sempre exibido.
- Entregue: bases de referência (Anscombe) e um gerador determinístico de vendas
  fictícias com problemas conhecidos. Gerar bases sob medida pela interface fica para
  quando a avaliação de qualidade precisar (v0.4 em diante).

### v0.4 — Qualidade e Data Quality Score ✅
Completude, unicidade, consistência, validade de esquema, padrões de ausência, DQS e Dashboard.
- Os exemplos de cálculo manual do DQS batem exatamente.
- Base vazia resulta em "não calculável"; a cobertura e os motivos são exibidos.

### v0.5 — Regras de validação ✅
Intervalo, não negativo, valores permitidos, formato, datas válidas e não futuras,
CPF/CNPJ/CEP estruturais, severidade.
- Cada regra tem testes positivos e negativos.
- Regras sobrepostas não alteram a nota de validade.
- O aviso "estruturalmente válido não significa existente" é exibido.

### v0.6 — Outliers e correlação ✅
IQR, z-score, z-score robusto (MAD), covariância, Pearson, Spearman, heatmap e dispersão.
- Resultados batem com valores de referência; avisos de n ≤ 10, IQR = 0 e MAD = 0 funcionam.
- O n de cada par é exibido; o quarteto de Anscombe é reproduzido.

### v0.7 — Tratamento ✅
Operações confirmadas pelo usuário, histórico, desfazer, reavaliação e comparação antes/depois.
- Desfazer volta exatamente ao estado anterior; a base original permanece intacta.
- O antes/depois mostra estatísticas e DQS; células imputadas são contabilizadas.

### v0.8 — Exportação e relatório ✅
CSV e XLSX (formato brasileiro ou internacional), proteção contra injeção de fórmulas,
relatório HTML e histórico em JSON.
- Reimportar uma exportação reproduz os dados.
- Textos iniciados por `=`, `+`, `-` ou `@` são neutralizados sem alterar números negativos.

### v1.0 — Consolidação ✅
Refinamento visual, bases de demonstração embutidas, manual, testes de propriedade e de
desempenho, documentação final e publicação gratuita.
- Pelo menos 95% dos problemas plantados nas bases sintéticas são detectados: 840 de 840
  (100%) em 20 sementes (`tests/test_detection.py`; ver `metodologia/dqs.md`).
- Aplicação publicada e acessível a partir do site da AlexWeb: publicada em
  [alexweb-dataquality.streamlit.app](https://alexweb-dataquality.streamlit.app); o link
  no site da AlexWeb é feito pelo responsável pelo projeto.

## Convenções de cálculo

| Tema | Convenção |
|---|---|
| Ausentes | Excluídos dos cálculos; n válido sempre informado |
| Variância e desvio padrão | Amostral (n − 1) como padrão; populacional (n) exibida no detalhe |
| Quartis e percentis | Interpolação linear (Hyndman–Fan tipo 7), equivalente a `QUARTIL.INC` do Excel |
| Moda | Todas as modas; "sem moda" quando todos os valores são únicos |
| Coeficiente de variação | Apenas quando todos os valores são positivos |
| Assimetria | Fisher–Pearson ajustada (G1), n ≥ 3 |
| Curtose | De excesso (normal = 0), ajustada (G2), n ≥ 4 |
| Histogramas | Regra de Freedman–Diaconis; Sturges quando IQR = 0; uma barra por valor em inteiros com até 30 valores distintos |
| Outliers (IQR) | Fora de [Q1 − 1,5·IQR ; Q3 + 1,5·IQR]; aviso quando IQR = 0 |
| Outliers (z-score) | \|z\| > 3 com desvio amostral; inaplicável para n ≤ 10 ou desvio zero |
| Outliers (robusto) | \|0,6745·(x − mediana)/MAD\| > 3,5; inaplicável quando MAD = 0 |
| Correlação | Exclusão par a par, n por par; "indefinida" para n < 3 ou coluna constante |
| Datas | Dia primeiro (padrão brasileiro); datas ambíguas geram pergunta |

Metodologias detalhadas ficam em `docs/metodologia/` (`importacao.md`, `esquema.md`,
`estatistica.md`, `dqs.md`, `validacao.md`, `outliers.md`, `correlacao.md`, `tratamento.md` e `exportacao.md`).
A metodologia do Data Quality Score está em `docs/metodologia/dqs.md`.
