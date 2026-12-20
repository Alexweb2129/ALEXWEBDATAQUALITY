# Histórico de versões

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
projeto adota o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [1.0.0] — Consolidação

### Adicionado
- Página **Configurações**: resumo dos parâmetros em uso (pesos do DQS, chave, limiares
  de outliers, regras e operações) com atalhos para ajustá-los, valores ausentes, limites
  da aplicação, privacidade e botão para limpar a sessão.
- **Manual de uso** (`docs/manual.md`), com link no Dashboard e em Configurações.
- **Taxa de detecção** dos problemas plantados: 840 de 840 (100%) em 20 sementes da base
  de vendas fictícias (`tests/test_detection.py`), acima do critério de 95%.
- **Testes de propriedade** (`tests/test_properties.py`): 480 casos aleatórios com
  sementes fixas conferem invariantes de quartis, variância, outliers (nada removido),
  correlação (simetria, intervalo e invariância), DQS entre 0 e 100, desfazer exato do
  tratamento, exportação e reimportação e proteção contra fórmulas. Sem dependência nova.
- **Desempenho**: `scripts/benchmark.py`, tempos de referência em `docs/desempenho.md`
  (150 mil registros em cerca de 9 s no fluxo completo) e teste com limite folgado.
- `sales_records(..., issues=False)` devolve a base de vendas antes da inserção dos
  problemas, usada como gabarito.

### Alterado
- Gráficos com números e datas no padrão brasileiro (vírgula decimal, ponto de milhar,
  meses em português).
- Rodapé do menu lateral sem o aviso "em desenvolvimento".
- README reescrito para a versão 1.0, com galeria de telas.

## [0.8.0] — Exportação e relatório

### Adicionado
- Página **Relatórios**: exportação da base tratada ou original em CSV brasileiro
  (`;`, vírgula decimal, datas dd/mm/aaaa, UTF-8 com BOM), CSV internacional ou XLSX.
  Reimportar o arquivo reproduz os dados (testado nos três formatos).
- Proteção contra injeção de fórmulas: no CSV, apóstrofo nos textos iniciados por `=`,
  `+`, `-`, `@`, tabulação ou retorno de carro, sem alterar números; no XLSX, textos
  sempre gravados como texto.
- Relatório de diagnóstico em HTML autocontido, com CSP, escape de todo texto e sem
  recursos externos.
- Histórico do tratamento em JSON (baixar em Relatórios, carregar em Tratamento de
  Dados), com validação do arquivo.
- Decisão 0011 e metodologia em `docs/metodologia/exportacao.md`.

### Alterado
- `openpyxl` passa a ser dependência de execução (gravação de XLSX), com aprovação do
  responsável pelo projeto.

## [0.7.0] — Tratamento

### Adicionado
- Página **Tratamento de Dados**: nove operações (remover duplicados, remover registros
  por condição, imputar ausentes, marcar não conformes como ausentes, remover espaços
  extras, unificar variantes, padronizar caixa, substituir valor e padronizar datas),
  com pré-visualização do efeito e confirmação explícita.
- Histórico com o efeito de cada operação, desfazer a última operação e descartar todo
  o tratamento. A base original nunca é alterada (decisão 0010).
- Comparação antes e depois: registros, ausentes, células imputadas, DQS, dimensões e
  medidas das variáveis quantitativas.
- Todas as páginas passam a analisar a base tratada; o painel do DQS e o menu lateral
  indicam a base tratada e as células imputadas.
- Valores de imputação gravados no formato da coluna, com arredondamento explícito.
- Metodologia em `docs/metodologia/tratamento.md`; o exemplo do DQS 91,5 é reproduzido
  pelas operações.

## [0.6.0] — Outliers e correlação

### Adicionado
- Página **Outliers**: IQR (Tukey), z-score e z-score robusto (MAD) lado a lado, com
  limiares ajustáveis, visão geral de todas as variáveis, gráfico com os limites,
  registros sinalizados com o contexto da linha e comparação dos métodos. Nada é
  removido.
- Avisos de não aplicabilidade: z-score com n ≤ 10 (nenhum |z| pode passar de
  (n − 1)/√n) ou desvio zero, MAD = 0 e IQR = 0.
- Página **Correlações**: covariância amostral, Pearson e Spearman (postos médios nos
  empates) com exclusão par a par, n de cada par, mapa de calor, pares de maior
  associação e gráfico de dispersão; aviso de que correlação não implica causalidade.
- Quarteto de Anscombe reproduzido nos testes (r = 0,816 nos quatro conjuntos).
- Metodologias em `docs/metodologia/outliers.md` e `docs/metodologia/correlacao.md`,
  com cálculos à mão.

## [0.5.0] — Regras de validação

### Adicionado
- Página **Validação de Dados**: regras com severidade, verificados, ocorrências,
  percentual, situação, exemplos de valores não conformes e sugestão de tratamento.
- Catálogo: intervalo (números e datas), não negativo, valores permitidos, formato (com
  formatos prontos), data não futura, CPF, CNPJ e CEP.
- Validação estrutural de CPF e CNPJ por dígitos verificadores, incluindo o **CNPJ
  alfanumérico** da Receita Federal (julho de 2026), com o aviso de que estruturalmente
  válido não significa existente.
- Regras sugeridas a partir do tipo, do nome e da forma dos valores, adotadas só com a
  escolha do usuário.
- Conjuntos de regras em JSON (baixar e carregar), com validação do arquivo e recusa de
  expressões regulares com repetição aninhada.
- As regras alimentam a dimensão Validade do DQS; severidade alta gera alerta crítico.
- Base de vendas fictícias com 2 CPFs de dígito verificador trocado.
- Metodologia em `docs/metodologia/validacao.md`, com cálculos à mão.

## [0.4.0] — Qualidade e Data Quality Score

### Adicionado
- Página **Data Quality**: completude, unicidade, consistência e validade, cada uma com
  numerador, denominador e motivo quando não avaliável.
- **Data Quality Score** (metodologia própria v1.0): média ponderada das dimensões
  avaliáveis, cobertura, alertas críticos e lista de problemas. Documentado em
  `docs/metodologia/dqs.md`, com exemplo calculado à mão (decisão 0009).
- Configuração da avaliação: chave do registro, colunas opcionais e pesos.
- Consistência: espaços extras, variantes de caixa ou acento e datas em formato
  diferente do predominante, com exemplos.
- Padrões de ausência (combinações de colunas ausentes no mesmo registro) e explicação
  de MCAR, MAR e MNAR.
- **Dashboard** com os indicadores da base, o DQS, as variáveis por natureza e os
  principais problemas.
- Base de vendas fictícias com problemas de consistência plantados (variantes de caixa,
  espaços extras, datas em outro formato).
- Decisão 0008, que registra o uso do Altair nos gráficos (v0.3).

## [0.3.0] — Estatística descritiva e EDA

### Adicionado
- Página **Estatística Descritiva**: visão geral das variáveis quantitativas (n válido,
  ausentes, não conformes, média, mediana, desvio-padrão, quartis, CV, assimetria e
  curtose) e detalhe de cada variável, com variância populacional e percentis.
- Variáveis qualitativas: tabela de frequências, gráfico de barras e moda; nas ordinais,
  percentual acumulado e categoria mediana.
- Variáveis temporais: período coberto e registros por dia, mês ou ano.
- Aba **Perfil das colunas** no Data Explorer, com a análise adequada à natureza de cada
  coluna.
- Histograma (Freedman–Diaconis, Sturges ou uma barra por inteiro) e boxplot com cercas
  de Tukey e **potenciais valores atípicos**, nunca removidos.
- Medidas não aplicáveis exibidas como "—", com o motivo.
- Bases de exemplo na Importação: quarteto de Anscombe e vendas fictícias com problemas
  de qualidade conhecidos.
- Metodologia em `docs/metodologia/estatistica.md`, com exemplo calculado à mão.
- Testes com valores-ouro calculados à mão (tolerância 1e-9).
- `altair` declarado como dependência da interface (já era instalado pelo Streamlit).

### Alterado
- Inteiros consecutivos só são sugeridos como identificador quando aparecem em ordem
  (uma permutação embaralhada é uma medida, como os x do quarteto de Anscombe).
- Inteiros com dois valores só são sugeridos como binários quando os valores são
  vizinhos (0/1, 1/2); valores distantes continuam quantitativos.

## [0.2.3] — Python 3.14 e atualização da publicação

### Corrigido
- Atualização automática no servidor: a interface nova chamava o núcleo antigo, ainda na
  memória (`TypeError ... unexpected keyword argument 'header_row'`). O núcleo passa a
  ser recarregado junto com a interface, e a sessão do visitante é reiniciada com aviso
  (decisão 0007).

### Adicionado
- Teste que mantém `requirements.txt` e `pyproject.toml` alinhados.
- `pyarrow==24.0.0` fixado no `requirements.txt`, a versão que o servidor instala.

### Alterado
- O servidor de publicação usa Python 3.14. A suíte completa passa nessa versão, com
  as mesmas dependências fixas, sem nenhuma alteração de código.
- CI: testes completos em Python 3.12 (desenvolvimento) e 3.14 (publicação). A simulação
  da publicação roda a suíte inteira e trata avisos de obsolescência como erro.

## [0.2.2] — Estrutura da planilha

Ajustes a partir do primeiro teste com uma planilha real, na versão publicada.

### Adicionado
- Detecção automática da linha do cabeçalho: títulos acima da tabela ("JANEIRO",
  "Relatório de vendas") são desconsiderados, com aviso. Regra determinística,
  documentada em `docs/metodologia/importacao.md`.
- Escolha manual da linha do cabeçalho entre as 20 primeiras, na nova seção
  "Estrutura da tabela" da Importação.
- Colunas totalmente vazias são sinalizadas e podem ser removidas (desligado por padrão:
  uma coluna vazia é um achado de completude).
- Versão do Python exibida no menu lateral.
- CI: a simulação da publicação também roda em Python 3.13.

### Alterado
- Linhas totalmente vazias entre os registros passam a ser removidas por padrão, com
  aviso e opção para mantê-las. Antes eram mantidas como registros sem valores.
- Registros irregulares (CSV) são comparados com a linha do cabeçalho escolhida, e não
  mais com a primeira linha do arquivo.

## [0.2.1] — Publicação

### Adicionado
- `requirements.txt` com versões fixas para o Streamlit Community Cloud.
- A aplicação encontra o núcleo em `src/` mesmo sem instalação do pacote.
- Integração contínua: tarefa que simula o servidor de publicação (instala só o
  `requirements.txt` e abre todas as páginas).

### Segurança e apresentação (repositório público)
- Varredura de segredos e dados pessoais em todo o histórico: nada encontrado.
- `.gitignore` passa a bloquear `.env`, `secrets.toml` em qualquer pasta, chaves,
  credenciais e arquivos de dados fora de `tests/fixtures`.
- README reescrito para apresentação pública; licença esclarece o direito de fork
  previsto nos Termos do GitHub; decisão 0003 revista.

## [0.2.0] — v0.2 Esquema

### Adicionado
- Reconhecimento do tipo de cada coluna (texto, inteiro, decimal, data, data e hora,
  lógico) com limiar de conformidade de 95% e justificativa em português.
- Formatos brasileiros: `1.234,56`, `R$`, `%`, datas dia/mês/ano, `sim/não`.
- Proteção de identificadores: zeros à esquerda, códigos de tamanho fixo e padrões de
  CPF, CNPJ, CEP e e-mail permanecem como texto.
- Classificação estatística (nominal, ordinal, discreta, contínua, temporal,
  identificador, binária, texto livre, constante, vazia).
- Perguntas ao usuário sobre datas (dia/mês × mês/dia) e números (`1.234`) ambíguos.
- Data Explorer: tabela editável do esquema, ordem de categorias ordinais, alertas,
  confirmação, restauração da sugestão e prévia da base tipada com filtro de não conformes.
- Base tipada separada da original, com máscara de valores não conformes.
- Indicador "Esquema confirmado" no menu lateral.
- Metodologia (`docs/metodologia/esquema.md`) e decisão 0006.

## [0.1.1] — Leitura rápida de Excel

### Alterado
- Arquivos .xlsx passam a ser lidos com o `python-calamine`: a importação de 200 mil
  registros caiu de ~51 s para ~4 s (decisão 0005).
- `defusedxml` removido: o novo leitor não processa definições de entidades XML.
- `openpyxl` passa a ser dependência apenas de desenvolvimento (geração de arquivos de teste).

### Adicionado
- Aviso quando a aba do Excel contém células mescladas.
- Testes de segurança com ataques XXE e "billion laughs" em arquivos .xlsx.

## [0.1.0] — v0.1 Importação

### Adicionado
- Importação de CSV (.csv, .txt, .tsv) e Excel (.xlsx), com todas as células lidas como
  texto para preservar zeros à esquerda e formatos brasileiros.
- Detecção determinística de codificação (BOM, UTF-8, Windows-1252, ISO-8859-1) e de
  separador (estabilidade da estrutura), com correção pelo usuário.
- Seleção de aba do Excel, com indicação de abas ocultas.
- Textos de valor ausente configuráveis e contagem por motivo.
- Nomes de colunas únicos, com aviso sobre cada alteração.
- Registros com quantidade irregular de campos preservados e sinalizados.
- Segurança: limites de tamanho, linhas e colunas; recusa de macros, de .xls antigo e de
  arquivos binários; proteção contra zip bomb e XML malicioso.
- Página de Importação com prévia, colunas, valores ausentes e confirmação da base ativa.
- Indicação da base ativa no menu lateral.
- 20 arquivos de teste com resultados esperados documentados.
- Documentação: metodologia da importação e decisão 0004.

### Corrigido
- A pasta de páginas foi renomeada de `app/pages` para `app/views`. O nome `pages` é
  reservado pelo Streamlit e fazia o menu lateral perder a formatação quando o primeiro
  acesso ao servidor era um link direto para uma página interna.

## [0.0.1] — v0.0 Fundação

### Adicionado
- Estrutura do repositório com núcleo analítico (`src/alexweb_core`) separado da
  interface (`app/`).
- Aplicação Streamlit com tema escuro da AlexWeb, logotipo e menu lateral com as
  11 seções previstas, agrupadas em Visão geral, Dados, Análise, Preparação e Sistema.
- Páginas provisórias que descrevem as funcionalidades e a versão prevista de cada uma.
- Dashboard com o roteiro de desenvolvimento.
- Testes de arquitetura que impedem o núcleo de importar o Streamlit.
- Testes de fumaça que abrem a aplicação e renderizam todas as páginas.
- Integração contínua (GitHub Actions) com Ruff e Pytest.
- Documentação: arquitetura, roteiro com critérios de aceite e decisões registradas.
- Instruções compartilhadas para assistentes de IA (`AGENTS.md` e `CLAUDE.md`).
