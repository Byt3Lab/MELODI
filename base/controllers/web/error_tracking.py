from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from core.utils import _url
from base.components import admin_layout


class ErrorTrackingWebController:
    """Contrôleur Web SPA pour la page Suivi des Bugs & Erreurs (/admin/base/errors)."""

    @staticmethod
    @require_permission("base.settings:read")
    async def index(request: Request, response: Response):
        content = Component(module_name="base", name="error_tracking_shell")
        content.add_template("spa/error_tracking_shell.html")
        content.require_css(
            _url("static", {"module": "base", "path": ["spa", "error_tracking", "error_tracking.css"]}),
            priority=20,
        )
        content.require_js(
            _url("static", {"module": "base", "path": ["spa", "error_tracking", "app.js"]}),
            priority=25,
            type="module",
        )
        page = Page("Suivi des bugs", admin_layout(content))
        return await response.render_page(page)
