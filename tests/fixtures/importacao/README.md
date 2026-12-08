# Arquivos de teste da importação

Gerados por `scripts/gerar_fixtures_importacao.py`. Dados fictícios. Os resultados esperados
são verificados em `tests/test_ingestion_fixtures.py`.

| Arquivo | Situação | Resultado esperado |
|---|---|---|
| `utf8_virgula.csv` | UTF-8, separador vírgula | Importado |
| `latin1_ponto_virgula.csv` | Windows-1252, ponto e vírgula, decimal brasileiro | Importado; acentos corretos; `1.234,56` preservado como texto |
| `utf8_bom_ponto_virgula.csv` | UTF-8 com BOM | Importado; BOM não aparece no nome da 1ª coluna |
| `tabulacao.tsv` | Separador tabulação | Importado |
| `barra_vertical.txt` | Separador barra vertical | Importado |
| `aspas_com_separador.csv` | Separador, quebra de linha e aspas dentro de aspas | Importado com os textos íntegros |
| `cabecalho_problematico.csv` | Nomes vazios, repetidos e com espaços | Nomes únicos + avisos |
| `so_cabecalho.csv` | Apenas cabeçalho | Base com 0 registros + aviso |
| `registros_irregulares.csv` | Registros com campos a menos e a mais | Todos preservados + aviso com a numeração |
| `tokens_ausentes.csv` | `NA`, `n/a`, `NULL`, `-`, espaços, vazio, `None`, `nan`, `-5` | 8 ausentes; `-5` preservado |
| `identificadores_com_zeros.csv` | CPF, CEP e códigos com zeros à esquerda | Zeros preservados |
| `coluna_unica.csv` | Uma única coluna | Importado |
| `linhas_em_branco.csv` | Linhas em branco | Linhas em branco ignoradas |
| `relatorio_com_titulo.xlsx` | Título mesclado (“JANEIRO”), linha vazia, cabeçalho na linha 3, linhas em branco entre registros, coluna sem nome nem valores, coluna “observacao” vazia | Cabeçalho detectado na linha 3; 3 registros; 2 colunas vazias sinalizadas |
| `relatorio_com_titulo.csv` | Duas linhas de título, registros intercalados com `;;;`, coluna vazia | Cabeçalho detectado na linha 3; 3 registros; coluna vazia sinalizada |
| `multiplas_abas.xlsx` | 4 abas: dados, linha vazia antes do cabeçalho e entre registros, vazia, oculta | 1ª aba visível por padrão; conversões corretas; linha vazia entre registros removida |
| `excel_renomeado.csv` | Excel com extensão .csv | Lido como Excel + aviso |
| `vazio.csv` | Arquivo de 0 bytes | Recusado: `arquivo_vazio` |
| `binario_disfarcado.csv` | Imagem com extensão .csv | Recusado: `arquivo_binario` |
| `excel_antigo.xls` | Formato Excel 97-2003 | Recusado: `xls_antigo` |
| `excel_corrompido.xlsx` | Arquivo truncado | Recusado: `xlsx_corrompido` |
| `com_macro.xlsx` | Contém projeto VBA | Recusado: `xlsx_com_macro` |
