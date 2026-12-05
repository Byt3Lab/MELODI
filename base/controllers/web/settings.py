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

    @staticmethod
    @require_permission("base.settings:read")
    async def hub_settings(request: Request, response: Response):
        """Configuration du serveur Hub MELODI et de l'authentification API/JWT."""
        from base.services.hub_client_service import HubClientService
        service = HubClientService(request.module)
        hub_url = await service.get_hub_url()
        api_key = await service.get_api_key()
        jwt_token = await service.get_jwt_token()
        content = Component(module_name="base", name="hub_settings", context={
            "hub_url": hub_url,
            "api_key": api_key,
            "has_jwt": bool(jwt_token),
        })
        page = Page("Configuration MELODI Hub", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def settings_web_site_on(request: Request, response: Response):
        """
        Active un site web via URL directe (rétrocompatibilité MPA)
        et redirige vers la SPA Paramètres (#/websites).
        """
        web_site = request.query.get("web_site") or request.query.get("site")
        ws_mgr = getattr(request.app, "website_manager", None)
        if ws_mgr and web_site:
            try:
                if web_site == "base" and "base" not in ws_mgr.list_sites:
                    base_mod = request.app.module_manager.modules.get("base") if hasattr(request.app, "module_manager") else None
                    router = base_mod.router if base_mod else getattr(request.app, "router", None)
                    ws_mgr.register_site("base", router, {"name": "base site web", "title": "site par defaut", "description": "site par defaut"})
                ws_mgr.set_site_active(web_site)
            except Exception as e:
                pass
        return response.redirect("/admin/base/settings#/websites")

    @staticmethod
    @require_permission("base.settings:write")
    async def settings_web_sites_clear(request: Request, response: Response):
        """
        Réinitialise le site actif sur 'base' via URL directe (rétrocompatibilité MPA)
        et redirige vers la SPA Paramètres (#/websites).
        """
        ws_mgr = getattr(request.app, "website_manager", None)
        if ws_mgr:
            try:
                ws_mgr.clear()
            except Exception:
                pass
        return response.redirect("/admin/base/settings#/websites")
