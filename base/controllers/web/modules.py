from core.routing.request import Request
from core.routing.response import Response
from core.routing import Request, Response


class ModulesWebController:
    @staticmethod
    async def admin_modules(request: Request, response: Response):
        modules = request.app.module_manager.list_modules()
        return await response.render_template(
            "admin_modules",
            modules=modules,
            modules_len=len(modules),
        )

    @staticmethod
    async def admin_add_module(request: Request, response: Response):
        return await response.render_template("admin_add_module")

    @staticmethod
    async def on_module(request: Request, response: Response):
        mod = request.query.get("mod")
        await request.app.module_manager.on_module(mod)
        return response.redirect("/admin/base/modules")

    @staticmethod
    async def off_module(request: Request, response: Response):
        mod = request.query.get("mod")
        await request.app.module_manager.off_module(mod)
        return response.redirect("/admin/base/modules")

    @staticmethod
    async def delete_module(request: Request, response: Response):
        from base.services import ModuleService
        mod = request.query.get("mod")
        module_service = ModuleService(request.module)
        success, message = await module_service.remove_module(mod)
        print(f"Delete module result: success={success}, message='{message}'")
        return response.redirect("/admin/base/modules")

    @staticmethod
    async def update(request: Request, response: Response):
        return await response.render_template("update")

    @staticmethod
    async def update_module(request: Request, response: Response):
        mod = request.query.get("mod")
        infos = request.app.module_manager.get_module_infos(mod)
        current_version = infos.get("version", "v1.0") if infos else "v1.0"
        return await response.render_template(
            "update_module", mod=mod, current_version=current_version
        )

__all__ = ["ModulesWebController"]
