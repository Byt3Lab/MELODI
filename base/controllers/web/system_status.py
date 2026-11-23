from __future__ import annotations

from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class SystemStatusWebController:
    """Contrôleur Web SPA pour la page État du Serveur (/admin/base/system-status)."""

    @staticmethod
    @require_permission("base.settings:read")
    async def index(request: Request, response: Response):
        content = Component(module_name="base", name="system_status_shell")
        content.add_template("spa/system_status_shell.html")
        page = Page("État du Serveur", admin_layout(content))
        return await response.render_page(page)
