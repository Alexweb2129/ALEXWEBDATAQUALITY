# Metodologia — Importação de dados

Implementação: `src/alexweb_core/ingestion/`. Testes: `tests/test_ingestion_*.py`.

## Objetivo

Ler arquivos CSV e Excel **sem perder nem alterar informação**, informando ao usuário
como a leitura foi feita e permitindo que ele corrija qualquer detecção automática.

## Princípio central: a camada bruta é texto

Toda célula é importada como **texto**. Nenhum número, data ou valor lógico é interpretado
nesta etapa. Motivos:

- **Identificadores:** ler `01234567890` (CPF) ou `01310-100` (CEP) como número destrói os
  zeros à esquerda de forma irreversível.
- **Formatos brasileiros:** `1.234,56` seria lido como texto ou, pior, como `1.234`. A
  interpretação correta exige conhecer a convenção de cada coluna.
- **Datas ambíguas:** `03/04/2024` pode ser 3 de abril ou 4 de março. A decisão deve ser
  explícita e, quando necessário, do usuário.

O reconhecimento de tipos é feito na etapa de esquema (v0.2), sobre a camada de texto.

## Identificação do formato

O **conteúdo** prevalece sobre a extensão:

| Assinatura | Interpretação |
|---|---|
| `PK\x03\x04` (ZIP) | Pasta de trabalho do Excel (.xlsx) |
| `D0 CF 11 E0 …` (OLE) | Excel 97-2003 (.xls): recusado, com orientação para salvar como .xlsx |
| Outros | Texto (CSV), se a extensão for .csv, .txt ou .tsv |

## Codificação de caracteres (CSV)

Procedimento determinístico, nesta ordem:

1. **BOM** (assinatura no início do arquivo) de UTF-8 ou UTF-16.
2. **UTF-8 estrito:** se o arquivo inteiro decodifica como UTF-8, ele é tratado como UTF-8.
   Textos com acentos em outra codificação quase nunca formam UTF-8 válido por acaso.
3. **Windows-1252:** padrão das exportações do Excel em português no Windows.
4. **ISO-8859-1:** decodifica qualquer sequência de bytes; usado como último recurso.

Optou-se por esse procedimento em vez de detectores estatísticos (como `chardet` ou
`charset-normalizer`) porque ele é previsível, explicável e adequado ao contexto
brasileiro (ver decisão 0004). O usuário pode escolher outra codificação a qualquer momento.

## Separador de campos (CSV)

Candidatos: ponto e vírgula, vírgula, tabulação e barra vertical. Para cada um, uma amostra
de até 50 registros é lida como CSV **respeitando aspas** e calcula-se:

- *n̂*: o número de campos mais frequente (moda);
- **consistência** = proporção de registros com exatamente *n̂* campos.

Escolhe-se o candidato de maior consistência com *n̂* ≥ 2. Empates seguem a ordem de
prioridade acima: o ponto e vírgula vem primeiro porque, no Brasil, a vírgula é o separador
decimal. Exemplo:

```
nome;valor;taxa
A;1,5;2,5
B;3,5;4,5
```

| Candidato | Campos por registro | n̂ | Consistência |
|---|---|---|---|
| `;` | 3, 3, 3 | 3 | 1,00 |
| `,` | 1, 3, 3 | 3 | 0,67 |

Consistência abaixo de 0,9 gera um aviso de baixa confiança.

## Registros irregulares

Registros com quantidade de campos diferente da linha do cabeçalho **não são descartados**: os
campos faltantes ficam vazios e os excedentes formam colunas adicionais (`coluna_<n>`).
A quantidade e a numeração desses registros são informadas ao usuário. Descartar linhas
silenciosamente esconderia um problema de qualidade e perderia dados.

## Estrutura da tabela (v0.2.2)

Implementação: `src/alexweb_core/ingestion/structure.py`.

Planilhas feitas para leitura humana costumam ter título acima da tabela, linhas em
branco entre os registros e colunas vazias de espaçamento. Depois da leitura, a grade
completa (todas as linhas) passa por esta etapa.

Uma célula está **em branco** quando é vazia ou contém só espaços. Marcadores como `NA`
ou `-` não são brancos: uma linha formada por eles continua sendo um registro.

### Linha do cabeçalho

Detecção automática: a **primeira linha, entre as 20 primeiras**, que

1. tem pelo menos **metade** das células preenchidas da linha mais larga entre as 50
   primeiras (e no mínimo duas). Isso descarta títulos de uma ou duas células;
2. é formada **majoritariamente por textos** que não são números nem datas (`10`,
   `1.234,56`, `R$ 9,90`, `12%`, `15/03/2024` contam como valores, não como nomes).

Se nenhuma linha atender, ou se a tabela tiver uma única coluna, usa-se a primeira, como
na leitura tradicional. As linhas acima do cabeçalho são desconsideradas e citadas num
aviso. O usuário pode escolher outra linha entre as 20 primeiras.

| Situação | Cabeçalho escolhido |
|---|---|
| `JANEIRO` / `data, cliente, valor` / registros | linha 2 |
| título, subtítulo, linha vazia, cabeçalho | linha 4 |
| cabeçalho com algumas células vazias | linha 1 (metade basta) |
| `2022, 2023` / números | linha 1 (nenhuma linha textual) |

Limitação: um cabeçalho formado só por números (anos, por exemplo) seguido de linhas
textuais pode não ser reconhecido; nesse caso, a escolha manual resolve.

### Linhas e colunas totalmente vazias

- **Linhas** sem nenhum valor entre os registros são **removidas por padrão**, com aviso da
  quantidade. São espaçamento visual, não registros. A remoção pode ser desligada.
- **Colunas** sem nenhum valor são **sinalizadas e mantidas por padrão**. Uma coluna vazia
  pode ser só espaçamento, mas também pode ser um campo que nunca foi preenchido, o que é
  um achado de completude para a avaliação de qualidade (v0.4). A remoção é uma escolha
  do usuário.

## Excel

- A leitura usa o `python-calamine` (decisão 0005) e obtém o **último valor calculado** das
  fórmulas: nenhuma fórmula é executada.
- A primeira aba **visível** é selecionada por padrão; abas ocultas são listadas e indicadas.
- Linhas vazias antes da primeira linha preenchida e depois do último registro são
  ignoradas. Linhas vazias entre registros seguem a regra da seção "Estrutura da tabela".
- Conversão para texto:

| Valor no Excel | Texto |
|---|---|
| Inteiro | `10` |
| Real | até 15 algarismos significativos, a precisão do Excel (`0.1+0.2` → `0.3`) |
| Data | `2024-03-15` |
| Data e hora | `2024-03-15 10:30:00` |
| Lógico | `TRUE` / `FALSE` |

## Nomes de colunas

Espaços nas pontas são removidos; colunas sem nome recebem `coluna_<posição>`; nomes
repetidos recebem `_2`, `_3`… Toda alteração gera um aviso.

## Valores ausentes

Uma célula é ausente quando, após remover espaços nas pontas, é vazia ou igual a um dos
textos configurados, sem diferenciar maiúsculas e minúsculas. Padrão:
`NA`, `N/A`, `null`, `None`, `nan`, `-`.

- `-5` não é ausente: apenas o texto exato `-` é.
- Valores sentinela (0, 999, -1) **nunca** são tratados como ausentes automaticamente, pois
  podem ser legítimos.
- A contagem por motivo é exibida, para que o usuário saiba o que foi interpretado.

## Segurança

| Risco | Proteção |
|---|---|
| Arquivo grande demais | Limite de 25 MB, 200 mil registros e 500 colunas |
| Zip bomb (XLSX que se expande muito) | Soma dos tamanhos descompactados verificada **antes** de abrir |
| Macros | Arquivos com projeto VBA são recusados |
| XML malicioso (XXE, "billion laughs") | O leitor não processa definições de entidades; arquivos assim são recusados (testado) |
| Arquivo binário disfarçado de CSV | Bytes nulos no início geram recusa |
| Privacidade | Processamento em memória, sem gravação em disco e sem valores em logs |

## Desempenho medido

Base de 200 mil registros e 10 colunas (o limite atual):

| Formato | Tamanho | Tempo de leitura |
|---|---|---|
| CSV (Windows-1252) | 18 MB | ~6 s |
| XLSX | 11 MB | ~4 s |

Na v0.1.0, com o openpyxl, o mesmo arquivo .xlsx levava cerca de 51 s.

## Limitações conhecidas

- Células mescladas do Excel: apenas a primeira célula da mesclagem recebe o valor. A
  importação avisa quando a aba contém células mescladas.
- Fórmulas de arquivos gerados por programas que não salvam o valor calculado chegam vazias.
- Cabeçalhos em várias linhas (por exemplo, "Vendas" mesclado sobre "Jan" e "Fev") não são
  combinados: escolhe-se uma única linha de cabeçalho.
