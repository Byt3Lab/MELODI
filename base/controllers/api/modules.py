from core.routing import APIController
from core.routing.request import Request
from core.routing.response import Response
from base.services.module_service import ModuleService


class AdminModulesAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        modules = self.app.module_manager.list_modules()
        return self.router.render_json({"modules": modules, "modules_len": len(modules)})


class UploadModuleToInstallController(APIController):
    async def handler(self, request: Request, response: Response):
        return await self._install(request, response, options={})

    async def _install(self, request: Request, response: Response, options: dict):
        files = request.files
        file_storage = files.get("file")
        form = request.form
        module_hash = form.get("module_hash") if form else None

        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        resolved = {
            "allow_update": options.get("allow_update", False),
            "allow_upgrade": options.get("allow_upgrade", False),
            "allow_backup": options.get("allow_backup", False),
            "module_hash": module_hash,
        }

        module_service = ModuleService(module=self.module)
        success, message = await module_service.extract_and_install_zip(file_storage, resolved)

        if success:
            return self.router.render_json({"message": message}, status_code=200)
        return self.router.render_json({"error": message}, status_code=400)


class UploadModuleToUpdateController(APIController):
    async def handler(self, request: Request, response: Response):
        form = request.form
        allow_backup = form.get("allow_backup", "false").lower() == "true"
        allow_upgrade = form.get("allow_upgrade", "false").lower() == "true"
        module_name = form.get("module_name")
        module_hash = form.get("module_hash") if form else None

        if not self.app.module_manager.isInstall(module_name):
            return self.router.render_json({"error": f"Module {module_name} is not installed"}, status_code=400)

        # Reuse install logic with update options
        files = request.files
        file_storage = files.get("file")
        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        module_service = ModuleService(module=self.module)
        success, message = await module_service.extract_and_install_zip(
            file_storage,
            {"allow_update": True, "allow_upgrade": allow_upgrade, "allow_backup": allow_backup, "module_hash": module_hash},
        )
        if success:
            return self.router.render_json({"message": message}, status_code=200)
        return self.router.render_json({"error": message}, status_code=400)


class UploadCoreToUpdateController(APIController):
    async def handler(self, request: Request, response: Response):
        files = request.files
        file_storage = files.get("file")
        form = request.form
        allow_backup = form.get("allow_backup", "false").lower() == "true"
        allow_upgrade = form.get("allow_upgrade", "false").lower() == "true"
        module_hash = form.get("module_hash") if form else None

        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        module_service = ModuleService(module=self.module)
        success, message = await module_service.extract_and_update_core_zip(
            file_storage,
            options={"allow_backup": allow_backup, "allow_upgrade": allow_upgrade, "module_hash": module_hash},
        )
        if success:
            return self.router.render_json({"message": message}, status_code=200)
        return self.router.render_json({"error": message}, status_code=400)


class OnModuleAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        await self.app.module_manager.on_module(mod)
        return self.router.render_json({"module": mod})


class OffModuleAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        await self.app.module_manager.off_module(mod)
        return self.router.render_json({"module": mod})


class RemoveModuleAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        mod = request.params.get("mod")
        module_service = ModuleService(module=self.module)
        success, message = await module_service.remove_module(mod)
        if success:
            return self.router.render_json({"message": message}, status_code=200)
        return self.router.render_json({"error": message}, status_code=400)
