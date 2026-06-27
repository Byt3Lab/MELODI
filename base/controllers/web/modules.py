from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class AdminModulesController(Controller):
    async def handler(self, request: Request, response: Response):
        modules = self.app.module_manager.list_modules()
        return await response.render_template(
            "admin_modules",
            modules=modules,
            modules_len=len(modules),
        )


class AdminAddModuleController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("admin_add_module")


class OnModuleController(Controller):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        await self.app.module_manager.on_module(mod)
        return response.redirect("/admin/base/modules")


class OffModuleController(Controller):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        await self.app.module_manager.off_module(mod)
        return response.redirect("/admin/base/modules")


class DeleteModuleController(Controller):
    async def handler(self, request: Request, response: Response):
        from base.services import ModuleService
        mod = request.params.get("mod")
        module_service = ModuleService(self.module)
        success, message = await module_service.remove_module(mod)
        print(f"Delete module result: success={success}, message='{message}'")
        return response.redirect("/admin/base/modules")


class UpdateController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("update")


class UpdateModuleController(Controller):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        infos = self.app.module_manager.get_module_infos(mod)
        current_version = infos.get("version", "v1.0") if infos else "v1.0"
        return await response.render_template(
            "update_module", mod=mod, current_version=current_version
        )
