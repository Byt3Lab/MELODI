from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class SettingsWebController:
    """
    Contrôleur Web pour la SPA Paramètres Système (/admin/settings).
    Conforme aux standards AGENTS.md §8.2 (API-First) & §8.6 (Module-as-SPA).
    """

    @staticmethod
    @require_permission("base.settings:read")
    async def admin_settings(request: Request, response: Response):
        """
        SPA Shell Route pour les paramètres système (/admin/settings).
        Sert le squelette HTML ultra-léger instantanément sans requêtes SQL directes (§8.6).
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        content = Component(module_name="base", name="settings_shell")
        content.add_template("spa/settings_shell.html")
        page = Page("Paramètres Système", admin_layout(content))
        return await response.render_page(page)
