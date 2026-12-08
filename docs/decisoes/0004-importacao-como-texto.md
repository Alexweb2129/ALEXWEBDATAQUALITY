# 0004 — Importação como texto e detecção determinística

**Status:** aceita · v0.1

## Decisões

1. **Toda célula é importada como texto.** Tipos são reconhecidos numa etapa própria (v0.2).
   Evita perda irreversível de zeros à esquerda e interpretações erradas de formatos
   brasileiros e datas ambíguas.
2. **Codificação detectada por procedimento determinístico** (BOM → UTF-8 estrito →
   Windows-1252 → ISO-8859-1), sem detectores estatísticos. É previsível, explicável e
   cobre os casos comuns no Brasil. O usuário pode corrigir a escolha. Com isso, a
   dependência `charset-normalizer`, prevista no planejamento, deixou de ser necessária.
3. **Separador escolhido pela estabilidade da estrutura** (proporção de registros com o
   número de campos mais frequente), com desempate favorável ao ponto e vírgula.
4. **Registros irregulares são preservados**, nunca descartados, e sempre sinalizados.
5. **Excel lido com openpyxl em modo somente leitura**, com inspeção prévia do ZIP
   (macros e zip bomb) e XML protegido por `defusedxml`. *Substituído pela decisão 0005
   (python-calamine) na v0.1.1.*

## Consequências

- A leitura de Excel grande era lenta (~51 s para 200 mil registros), o que motivou a
  decisão 0005.
- Toda análise posterior parte de uma base de texto com `pd.NA` nos ausentes.

## Revisão (v0.2.2) — estrutura da planilha

Após o primeiro teste com uma planilha real:

- O cabeçalho deixa de ser sempre a primeira linha: é detectado por regra determinística
  e pode ser escolhido pelo usuário (`docs/metodologia/importacao.md`).
- Linhas totalmente vazias entre registros passam a ser removidas por padrão, com aviso.
  O item 4 continua valendo para registros com conteúdo: nenhum é descartado.
- Colunas totalmente vazias são sinalizadas e só removidas por escolha do usuário.
