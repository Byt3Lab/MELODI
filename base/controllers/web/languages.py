from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout
from base.services.language_service import LanguageService
from base.services.hub_client_service import HubClientService


class LanguagesWebController:
    """
    Contrôleur Web pour l'administration des langues dans MELODI ERP.
    """

    @staticmethod
    async def admin_languages(request: Request, response: Response):
        lang_service = LanguageService(request.module)
        modules_data = lang_service.get_installed_languages_by_module()

        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()

        # Compter le total de modules traduits et langues
        total_modules = len(modules_data)
        total_langs_installed = sum(len(m["langs"]) for m in modules_data.values())

        content = Component(module_name="base", name="admin_languages", context={
            "modules_data": modules_data,
            "total_modules": total_modules,
            "total_langs_installed": total_langs_installed,
            "default_system_lang": getattr(request.app.config, "LANG", "fr"),
            "hub_url": hub_url
        })
        page = Page("Gestion des langues & traductions", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def admin_add_language(request: Request, response: Response):
        target_mod = request.query.get("mod", "base")
        lang_service = LanguageService(request.module)
        modules_data = lang_service.get_installed_languages_by_module()

        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()

        # Récupération des langues disponibles sur le Hub pour ce module (ou global)
        hub_languages = await hub_service.search_languages(module_slug=target_mod if target_mod != "all" else None)

        content = Component(module_name="base", name="admin_add_language", context={
            "target_mod": target_mod,
            "modules_data": modules_data,
            "hub_languages": hub_languages,
            "hub_url": hub_url
        })
        page = Page("Installer une langue", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def delete_language(request: Request, response: Response):
        mod = request.query.get("mod")
        lang = request.query.get("lang")
        if mod and lang:
            lang_service = LanguageService(request.module)
            await lang_service.delete_language(mod, lang)
        return response.redirect("/admin/base/languages")

    @staticmethod
    async def switch_session_language(request: Request, response: Response):
        """Permet à l'utilisateur de changer sa langue de session active."""
        lang = (request.query.get("lang") or "fr").strip().lower()
        redirect_to = request.query.get("redirect") or request.referrer or "/admin/base"
        response.set_session("lang", lang)
        return response.redirect(redirect_to)


__all__ = ["LanguagesWebController"]
