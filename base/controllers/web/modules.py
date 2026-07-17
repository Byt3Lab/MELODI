from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout

class ModulesWebController:
    @staticmethod
    async def admin_modules(request: Request, response: Response):
        modules = request.app.module_manager.list_modules()
        content = Component(module_name="base", name="admin_modules", context={
            "modules": modules,
            "modules_len": len(modules),
        })
        page = Page("Gestion des modules", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def admin_add_module(request: Request, response: Response):
        content = Component(module_name="base", name="admin_add_module")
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
        content = Component(module_name="base", name="update")
        page = Page("Mise à jour de l'application", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def update_module(request: Request, response: Response):
        mod = request.query.get("mod")
        infos = request.app.module_manager.get_module_infos(mod)
        current_version = infos.get("version", "v1.0") if infos else "v1.0"
        
        content = Component(module_name="base", name="update_module", context={
            "mod": mod, "current_version": current_version
        })
        page = Page(f"Mise à jour - {mod}", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def bulk_action(request: Request, response: Response):
        form = request.form
        action = form.get("action")
        module_names = form.getlist("modules")
        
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

__all__ = ["ModulesWebController"]
