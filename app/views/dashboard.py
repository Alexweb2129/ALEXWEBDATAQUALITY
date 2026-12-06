"""Dashboard. Até a v0.4, exibe o que está previsto e o roteiro do projeto."""

from ui.layout import planned_page, roadmap
from ui.registry import page_by_key

planned_page(page_by_key("dashboard"))
roadmap()
