from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout


class ModulesWebController:
    """
    Contrôleur Web pour la SPA Modules & Extensions (/admin/modules).
    Conforme aux standards AGENTS.md §8.2 (API-First) & §8.6 (Module-as-SPA).
    """

    @staticmethod
    async def admin_modules(request: Request, response: Response):
        """
        SPA Shell Route pour la gestion des modules et de la marketplace (/admin/modules).
        Sert le squelette HTML ultra-léger instantanément sans requêtes SQL directes (§8.6).
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        content = Component(module_name="base", name="modules_shell")
        content.add_template("spa/modules_shell.html")
        page = Page("Gestion des Modules", admin_layout(content))
        return await response.render_page(page)
