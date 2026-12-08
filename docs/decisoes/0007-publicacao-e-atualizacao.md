# 0007 — Publicação no Streamlit Community Cloud e atualização sem reinício

**Status:** aceita · v0.2.3

## Contexto

O aplicativo é publicado gratuitamente no Streamlit Community Cloud a partir da branch
`main`. Os registros (logs) do servidor mostraram três pontos:

1. Na atualização automática da v0.2.2, a interface nova chamou o núcleo antigo:
   `TypeError: ImportOptions.__init__() got an unexpected keyword argument 'header_row'`.
2. O servidor usa Python 3.14 e troca o `pyarrow` 26.0.1 pelo 24.0.0 (falha conhecida).
3. O servidor encontra `requirements.txt` e `pyproject.toml`, usa o primeiro e avisa.

## Causa do erro 1

Quando arquivos mudam, o Streamlit recarrega apenas os módulos da pasta do script
principal (`app/`) e das pastas listadas na variável de ambiente `PYTHONPATH`. O núcleo
fica em `src/` e chegava ao caminho de importação por `sys.path`, fora desses critérios.
Resultado: depois de um `git pull` no servidor, `app/` era recarregada e `src/` não. O
erro foi reproduzido localmente com o mesmo procedimento.

## Decisões

1. **`app/main.py` acrescenta `src/` ao `PYTHONPATH`**, além do `sys.path`. Com isso o
   próprio mecanismo do Streamlit passa a recarregar o núcleo, com a mesma segurança que
   já aplica à interface quando há vários visitantes ao mesmo tempo.
2. **A sessão é reiniciada quando o núcleo é recarregado.** Objetos guardados na sessão
   (base importada, esquema) pertencem às classes da versão anterior; comparações como
   "o tipo é data?" falhariam silenciosamente. O visitante vê um aviso e importa de novo.
3. **Python 3.14 e `pyarrow` 24.0.0 são testados no CI**, com as dependências fixas do
   `requirements.txt` (decisão 0001 atualizada). O `pyarrow`, dependência indireta, é
   fixado apenas no `requirements.txt`, para reproduzir o servidor.
4. **`requirements.txt` e `pyproject.toml` alinhados por teste** (`tests/test_requirements.py`):
   toda dependência de execução do `pyproject.toml` precisa estar fixada no
   `requirements.txt` numa versão compatível. O aviso do servidor é esperado e inofensivo.

## Verificação

Reprodução do erro com a versão antiga e teste da correção com o mesmo roteiro: aplicativo
em uso com base ativa, atualização simultânea do núcleo e da interface, nova interação.
Com a correção, não há erro, a versão nova do núcleo é carregada e a sessão é reiniciada
com aviso.

## Consequências

- Uma atualização publicada descarta a base que um visitante tinha carregado naquele
  momento. Para um aplicativo de demonstração, é preferível a resultados incoerentes.
- Se o servidor trocar outra dependência, o `requirements.txt` deve acompanhar a troca.
