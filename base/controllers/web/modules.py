from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from base.components import admin_layout
from base.services.hub_client_service import HubClientService, DEFAULT_HUB_URL
from core.utils import is_core_update_blocked


class ModulesWebController:
    """
    Contrôleur Web pour la SPA Modules & Extensions (/admin/modules)
    et les écrans système de mise à jour (Core & Modules).
    Conforme aux standards AGENTS.md §8.2 (API-First), §8.6 (Module-as-SPA) et §8.6.5 (Exceptions).
    """

    @staticmethod
    @require_permission("base.modules:read")
    async def admin_modules(request: Request, response: Response):
        """
        SPA Shell Route pour la gestion des modules et de la marketplace (/admin/modules).
        Sert le squelette HTML ultra-léger instantanément sans requêtes SQL directes (§8.6).
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        content = Component(module_name="base", name="modules_shell")
        content.add_template("spa/modules_shell.html")
        content.require_css("/static/base/spa/modules/modules.css", priority=20)
        page = Page("Gestion des Modules", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def update(request: Request, response: Response):
        """
        Écran système de mise à jour du Core MELODI (/admin/base/update).
        Exception autorisée §8.6.5 pour les opérations système critiques d'infrastructure.
        """
        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()
        base_infos = request.app.module_manager.get_module_infos("base") or {}
        current_version = base_infos.get("version") or getattr(request.app.config, "APP_VERSION", "2.0.0")
        platform_info = hub_service.get_system_platform_info()
        is_docker_env = is_core_update_blocked(request.app)
        content = Component(module_name="base", name="update", context={
            "hub_url": hub_url,
            "default_hub_url": DEFAULT_HUB_URL,
            "current_version": current_version,
            "platform_info": platform_info,
            "system_platform": platform_info["full_name"],
            "target_platform": platform_info["target_platform"],
            "is_docker": is_docker_env,
            "is_docker_active": is_docker_env,
        })
        content.require_css("/static/base/spa/core_update/core_update.css", priority=20)
        page = Page("Mise à jour du Core", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.modules:write")
    async def update_module(request: Request, response: Response):
        """
        Écran de mise à jour dédiée pour un module tiers (/admin/base/update/module?mod=...).
        """
        mod = request.query.get("mod")
        infos = request.app.module_manager.get_module_infos(mod)
        current_version = infos.get("version", "1.0.0") if infos else "1.0.0"
        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()
        
        content = Component(module_name="base", name="update_module", context={
            "mod": mod,
            "current_version": current_version,
            "hub_url": hub_url
        })
        page = Page(f"Mise à jour - {mod}", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.modules:read")
    async def feedback(request: Request, response: Response):
        """
        Formulaire de retour Hub et signalement de bugs (/admin/base/feedback).
        """
        from core.utils import _url
        feedback_type = request.query.get("type", "review")
        target_mod = request.query.get("mod", "core")

        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()

        modules = request.app.module_manager.list_modules()
        modules_options = [
            {
                "name": m.get("name", ""),
                "title": (m.get("infos") or {}).get("title") or m.get("name", ""),
            }
            for m in modules
            if isinstance(m, dict) and m.get("name")
        ]

        content = Component(module_name="base", name="feedback", context={
            "feedback_type": feedback_type,
            "target_mod": target_mod,
            "modules_options": modules_options,
            "hub_url": hub_url,
        })
        content.require_css(_url("static", {"module": "base", "path": ["spa", "feedback", "feedback.css"]}), priority=30)
        content.require_js(_url("static", {"module": "base", "path": ["spa", "feedback", "app.js"]}), priority=30, type="module")

        page_title = "Signaler un bug au Hub" if feedback_type == "bug" else "Donner un avis sur le Hub"
        page = Page(page_title, admin_layout(content))
        return await response.render_page(page)


__all__ = ["ModulesWebController"]
