from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class ThemesWebController:
    """
    Contrôleur Web pour la SPA Apparence, Thèmes & Langues (/admin/appearance).
    Conforme aux standards AGENTS.md §8.2 (API-First) & §8.6 (Module-as-SPA).
    """

    @staticmethod
    @require_permission("base.settings:read")
    async def admin_appearance(request: Request, response: Response):
        """
        SPA Shell Route pour l'apparence, thèmes et langues (/admin/appearance).
        Sert le squelette HTML ultra-léger instantanément sans requêtes SQL directes (§8.6).
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        content = Component(module_name="base", name="appearance_shell")
        content.add_template("spa/appearance_shell.html")
        page = Page("Apparence, Thèmes & Langues", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def set_user_theme(request: Request, response: Response):
        """Bascule le thème de session de l'utilisateur."""
        theme_name = request.query.get("theme", "melodi").strip().lower()
        redirect_to = request.query.get("redirect") or request.referrer or "/admin/base"
        response.set_session("theme", theme_name)
        return response.redirect(redirect_to)


__all__ = ["ThemesWebController"]
