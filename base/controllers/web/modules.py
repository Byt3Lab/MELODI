from core.routing import WebController
from core.routing.request import Request
from core.routing.response import Response


class AdminModulesController(WebController):
    async def handler(self, request: Request, response: Response):
        modules = self.app.module_manager.list_modules()
        return await response.render_template(
            "base/admin_modules.html",
            modules=modules,
            modules_len=len(modules),
        )


class AdminAddModuleController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_add_module.html")


class OnModuleController(WebController):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        await self.app.module_manager.on_module(mod)
        return await self.router.redirect("/admin/base/modules")


class OffModuleController(WebController):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        await self.app.module_manager.off_module(mod)
        return await self.router.redirect("/admin/base/modules")


class DeleteModuleController(WebController):
    async def handler(self, request: Request, response: Response):
        from base.services import ModuleService
        mod = request.params.get("mod")
        module_service = ModuleService(self.module)
        success, message = await module_service.remove_module(mod)
        print(f"Delete module result: success={success}, message='{message}'")
        return await self.router.redirect("/admin/base/modules")


class UpdateController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/update.html")


class UpdateModuleController(WebController):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        infos = self.app.module_manager.get_module_infos(mod)
        current_version = infos.get("version", "v1.0") if infos else "v1.0"
        return await response.render_template(
            "base/update_module.html", mod=mod, current_version=current_version
        )
