from __future__ import annotations
from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from base.components import (
    admin_layout,
    ds_button,
    ds_badge,
    ds_card,
    ds_stat_card,
    ds_empty_state,
    ds_data_table,
    ds_alert,
)


class DesignSystemWebController:
    """
    Web Controller for the central MELODI Design System showcase and theme management.
    Accessible at /admin/design-system.
    """

    @staticmethod
    @require_permission("base.settings:read")
    async def index(request: Request, response: Response):
        """Displays interactive design system showcase."""

        # 1. Create Showcase Root Component
        content = Component(
            module_name="base",
            name="design_system.showcase",
            context={
                "page_title": "Design System MELODI",
            }
        )

        # 2. Assemble KPIs via ds_stat_card
        kpi_1 = ds_stat_card(
            label="Modules Actifs",
            value="12",
            change="+2",
            is_positive=True,
            change_period="ce mois",
            icon="extension"
        )
        kpi_2 = ds_stat_card(
            label="Design Tokens",
            value="48",
            change="v1.0",
            is_positive=True,
            icon="palette"
        )
        kpi_3 = ds_stat_card(
            label="Composants UI",
            value="14",
            icon="widgets"
        )
        kpi_4 = ds_stat_card(
            label="Couverture Modules",
            value="100%",
            is_positive=True,
            icon="verified"
        )

        content.add(kpi_1, "kpi_1")
        content.add(kpi_2, "kpi_2")
        content.add(kpi_3, "kpi_3")
        content.add(kpi_4, "kpi_4")

        # 3. Assemble Data Table Sample
        columns = [
            {"key": "code", "label": "Code", "width": "15%"},
            {"key": "name", "label": "Composant", "width": "35%"},
            {"key": "category", "label": "Catégorie", "width": "25%"},
            {"key": "status", "label": "Statut", "width": "25%"},
        ]
        rows = [
            {"code": "<code>BTN-01</code>", "name": "Button", "category": "Base", "status": '<span class="ds-badge ds-badge-success ds-badge-dot">Actif</span>'},
            {"code": "<code>BDG-01</code>", "name": "Badge", "category": "Base", "status": '<span class="ds-badge ds-badge-success ds-badge-dot">Actif</span>'},
            {"code": "<code>CRD-01</code>", "name": "Card", "category": "Structure", "status": '<span class="ds-badge ds-badge-success ds-badge-dot">Actif</span>'},
            {"code": "<code>TBL-01</code>", "name": "DataTable", "category": "Données", "status": '<span class="ds-badge ds-badge-success ds-badge-dot">Actif</span>'},
            {"code": "<code>KPI-01</code>", "name": "StatCard", "category": "Données", "status": '<span class="ds-badge ds-badge-success ds-badge-dot">Actif</span>'},
        ]
        table_comp = ds_data_table(columns=columns, rows=rows, mobile_cards=True)
        content.add(table_comp, "data_table")

        table_action = ds_button("Exporter", variant="outline", size="sm", icon="download")
        content.add(table_action, "table_action")

        # 4. Assemble Empty State demo
        empty_comp = ds_empty_state(
            title="Vue d'ensemble prête",
            description="Tous les modules de MELODI peuvent importer et réutiliser ces composants dès aujourd'hui.",
            icon="check_circle",
            action_label="Consulter le Guide",
            action_url="/admin/documentation"
        )
        content.add(empty_comp, "empty_state")

        # 5. Wrap in standard admin_layout and render page
        layout = admin_layout(content)
        page = Page("Design System | MELODI ERP", layout)
        return await response.render_page(page)

    @classmethod
    async def set_theme(cls, request: Request, response: Response):
        """Allows switching theme dynamically and saving in session."""
        theme = request.query.get("theme", "melodi")
        response.set_session("theme", theme)
        return response.render_json({"status": "success", "theme": theme})
