"""Registro das páginas e do roteiro de versões da aplicação.

Centralizar essas informações em um único lugar evita repetir títulos, ícones
e descrições em vários arquivos. Quando uma página for implementada, ela passa
a ter seu próprio módulo, mas continua registrada aqui.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PageSpec:
    """Descrição de uma página do menu lateral."""

    key: str
    title: str
    icon: str
    section: str
    description: str
    planned_version: str
    planned_features: tuple[str, ...]


@dataclass(frozen=True)
class Milestone:
    """Uma versão do roteiro de desenvolvimento."""

    version: str
    title: str
    summary: str
    done: bool = False


PAGES: tuple[PageSpec, ...] = (
    PageSpec(
        key="dashboard",
        title="Dashboard",
        icon=":material/space_dashboard:",
        section="Visão geral",
        description="Painel executivo com os principais indicadores da base e o Data Quality Score.",
        planned_version="v0.4",
        planned_features=(
            "Quantidade de registros e variáveis",
            "Valores ausentes e registros duplicados",
            "Variáveis por tipo estatístico",
            "Data Quality Score com cobertura da avaliação",
            "Resumo dos principais problemas encontrados",
        ),
    ),
    PageSpec(
        key="importacao",
        title="Importação de Dados",
        icon=":material/upload_file:",
        section="Dados",
        description="Leitura de arquivos CSV e Excel com detecção de codificação e separador.",
        planned_version="v0.1",
        planned_features=(
            "Arquivos CSV e XLSX, com seleção de aba",
            "Detecção de codificação e separador, com correção pelo usuário",
            "Tokens de valores ausentes configuráveis",
            "Limites de tamanho e mensagens de erro claras",
            "Prévia da base, com quantidade de linhas e colunas",
        ),
    ),
    PageSpec(
        key="explorer",
        title="Data Explorer",
        icon=":material/table_view:",
        section="Dados",
        description="Visualização tabular, esquema da base e análise individual das colunas.",
        planned_version="v0.2 e v0.3",
        planned_features=(
            "Reconhecimento de tipos, incluindo formatos brasileiros",
            "Classificação estatística das variáveis, com confirmação",
            "Histogramas, boxplots e distribuição de categorias",
            "Perfil individual de cada coluna",
        ),
    ),
    PageSpec(
        key="estatistica",
        title="Estatística Descritiva",
        icon=":material/functions:",
        section="Análise",
        description="Medidas de tendência central, dispersão, posição e forma.",
        planned_version="v0.3",
        planned_features=(
            "Média, mediana e moda",
            "Variância e desvio padrão amostrais e populacionais",
            "Quartis, percentis, amplitude e intervalo interquartil",
            "Coeficiente de variação, assimetria e curtose",
            "Convenções de cálculo documentadas",
        ),
    ),
    PageSpec(
        key="qualidade",
        title="Data Quality",
        icon=":material/verified:",
        section="Análise",
        description="Avaliação das dimensões de completude, unicidade, consistência e validade.",
        planned_version="v0.4",
        planned_features=(
            "Completude por coluna e padrões de ausência",
            "Registros duplicados e violações de chave",
            "Inconsistências de formato, caixa e espaços",
            "Data Quality Score (metodologia própria e documentada)",
        ),
    ),
    PageSpec(
        key="validacao",
        title="Validação de Dados",
        icon=":material/rule:",
        section="Análise",
        description="Regras de validação com severidade, ocorrências e sugestões de tratamento.",
        planned_version="v0.5",
        planned_features=(
            "Intervalos, valores não negativos e valores permitidos",
            "Formatos e datas inválidas ou futuras",
            "Validação estrutural de CPF, CNPJ e CEP",
            "Severidade, percentual afetado e sugestão de tratamento",
        ),
    ),
    PageSpec(
        key="outliers",
        title="Outliers",
        icon=":material/scatter_plot:",
        section="Análise",
        description="Identificação de potenciais valores atípicos, sem remoção automática.",
        planned_version="v0.6",
        planned_features=(
            "Intervalo interquartil (IQR)",
            "Z-score e z-score robusto (MAD)",
            "Limites estatísticos e explicação do método",
        ),
    ),
    PageSpec(
        key="correlacoes",
        title="Correlações",
        icon=":material/grid_on:",
        section="Análise",
        description="Covariância e correlações de Pearson e Spearman.",
        planned_version="v0.6",
        planned_features=(
            "Matriz de correlação e heatmap",
            "Gráficos de dispersão",
            "Número de observações válidas por par",
            "Limitações interpretativas: correlação não implica causalidade",
        ),
    ),
    PageSpec(
        key="tratamento",
        title="Tratamento de Dados",
        icon=":material/cleaning_services:",
        section="Preparação",
        description="Operações de tratamento confirmadas pelo usuário, com histórico e desfazer.",
        planned_version="v0.7",
        planned_features=(
            "Remoção de duplicados e de registros por condição",
            "Imputação por média, mediana, moda ou valor personalizado",
            "Padronização de textos, categorias e tipos",
            "Histórico, desfazer e comparação antes e depois",
        ),
    ),
    PageSpec(
        key="relatorios",
        title="Relatórios",
        icon=":material/description:",
        section="Preparação",
        description="Exportação da base tratada e relatório de diagnóstico.",
        planned_version="v0.8",
        planned_features=(
            "Exportação em CSV e XLSX com proteção contra injeção de fórmulas",
            "Relatório HTML de diagnóstico",
            "Histórico das transformações realizadas",
        ),
    ),
    PageSpec(
        key="configuracoes",
        title="Configurações",
        icon=":material/settings:",
        section="Sistema",
        description="Parâmetros de análise, limites e informações sobre a aplicação.",
        planned_version="v1.0",
        planned_features=(
            "Resumo dos parâmetros em uso, com atalhos para ajustá-los",
            "Valores ausentes, limites da aplicação e privacidade",
            "Limpeza da sessão",
        ),
    ),
)


ROADMAP: tuple[Milestone, ...] = (
    Milestone(
        "v0.0", "Fundação", "Estrutura do projeto, tema, navegação e testes de arquitetura.", True
    ),
    Milestone("v0.1", "Importação", "CSV e Excel, codificação, separador, abas e validação.", True),
    Milestone(
        "v0.2",
        "Esquema",
        "Tipos de dados com formatos brasileiros e classificação estatística.",
        True,
    ),
    Milestone(
        "v0.3",
        "Estatística e EDA",
        "Estatística descritiva, frequências e gráficos exploratórios.",
        True,
    ),
    Milestone(
        "v0.4",
        "Qualidade e DQS",
        "Dimensões de qualidade, Data Quality Score e Dashboard.",
        True,
    ),
    Milestone(
        "v0.5",
        "Regras",
        "Motor de validação com catálogo de regras e severidade.",
        True,
    ),
    Milestone(
        "v0.6",
        "Outliers e correlação",
        "IQR, z-score, MAD, covariância, Pearson e Spearman.",
        True,
    ),
    Milestone(
        "v0.7",
        "Tratamento",
        "Operações rastreáveis, histórico, desfazer e reavaliação.",
        True,
    ),
    Milestone(
        "v0.8",
        "Exportação e relatório",
        "Exportação segura e relatório HTML.",
        True,
    ),
    Milestone(
        "v1.0", "Consolidação", "Refinamento visual, documentação, desempenho e publicação.", True
    ),
)


def page_by_key(key: str) -> PageSpec:
    """Retorna a especificação da página com a chave informada."""
    for page in PAGES:
        if page.key == key:
            return page
    raise KeyError(f"Página desconhecida: {key!r}")
