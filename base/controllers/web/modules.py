from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout
from base.services.hub_client_service import HubClientService
from core.utils import is_docker

class ModulesWebController:
    @staticmethod
    async def admin_modules(request: Request, response: Response):
        modules = request.app.module_manager.list_modules()
        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()
        content = Component(module_name="base", name="admin_modules", context={
            "modules": modules,
            "modules_len": len(modules),
            "hub_url": hub_url
        })
        page = Page("Gestion des modules", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def admin_add_module(request: Request, response: Response):
        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()
        content = Component(module_name="base", name="admin_add_module", context={
            "hub_url": hub_url
        })
        page = Page("Ajouter un module", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def on_module(request: Request, response: Response):
        mod = request.query.get("mod")
        if request.app.module_manager.isOn(mod):
            return response.redirect("/admin/base/modules")
        await request.app.module_manager.on_module(mod)
        request.app.reload()
        return response.redirect("/admin/base/modules")

    @staticmethod
    async def off_module(request: Request, response: Response):
        mod = request.query.get("mod")
        if not request.app.module_manager.isOn(mod):
            return response.redirect("/admin/base/modules")
        await request.app.module_manager.off_module(mod)
        request.app.reload()
        return response.redirect("/admin/base/modules")

    @staticmethod
    async def delete_module(request: Request, response: Response):
        from base.services import ModuleService
        mod = request.query.get("mod")
        module_service = ModuleService(request.module)
        success, message = await module_service.remove_module(mod)
        print(f"Delete module result: success={success}, message='{message}'")
        if success:
            request.app.reload()
        return response.redirect("/admin/base/modules")

    @staticmethod
    async def update(request: Request, response: Response):
        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()
        base_infos = request.app.module_manager.get_module_infos("base") or {}
        current_version = base_infos.get("version") or getattr(request.app.config, "APP_VERSION", "0.1.0")
        platform_info = hub_service.get_system_platform_info()
        is_docker_env = is_docker(request.app)
        content = Component(module_name="base", name="update", context={
            "hub_url": hub_url,
            "current_version": current_version,
            "platform_info": platform_info,
            "system_platform": platform_info["full_name"],
            "target_platform": platform_info["target_platform"],
            "is_docker": is_docker_env,
        })
        page = Page("Mise à jour de l'application", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def update_module(request: Request, response: Response):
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
    async def bulk_action(request: Request, response: Response):
        form = request.form
        action = form.get("action")
        if hasattr(form, "getlist"):
            module_names = form.getlist("modules")
        else:
            module_names = form.get("modules", [])
            if isinstance(module_names, str):
                module_names = [module_names]
        
        if not action or not module_names:
            return response.redirect("/admin/base/modules")
            
        modified = False
        for mod in module_names:
            if action == "activate":
                if not request.app.module_manager.isOn(mod):
                    await request.app.module_manager.on_module(mod)
                    modified = True
            elif action == "deactivate":
                if request.app.module_manager.isOn(mod):
                    await request.app.module_manager.off_module(mod)
                    modified = True
                    
        if modified:
            request.app.reload()
            
        return response.redirect("/admin/base/modules")
            
    @staticmethod
    async def feedback(request: Request, response: Response):
        feedback_type = request.query.get("type", "review")
        target_mod = request.query.get("mod", "core")
        
        hub_service = HubClientService(request.module)
        hub_url = await hub_service.get_hub_url()
        
        modules = request.app.module_manager.list_modules()
        
        mod_info = None
        if target_mod and target_mod != "core":
            mod_info = request.app.module_manager.get_module_infos(target_mod)

        content = Component(module_name="base", name="feedback", context={
            "feedback_type": feedback_type,
            "target_mod": target_mod,
            "mod_info": mod_info,
            "modules": modules,
            "hub_url": hub_url
        })
        
        page_title = "Signaler un bug au Hub" if feedback_type == "bug" else "Donner un avis sur le Hub"
        page = Page(page_title, admin_layout(content))
        return await response.render_page(page)

__all__ = ["ModulesWebController"]
