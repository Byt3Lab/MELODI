from core.routing.request import Request
from core.routing.response import Response
from base.services.module_service import ModuleService
from core.routing import Request, Response
from core.utils import is_docker

class ModulesAPIController:
    @staticmethod
    async def admin_modules_api(request: Request, response: Response):
        modules = request.app.module_manager.list_modules()
        return response.render_json({"modules": modules, "modules_len": len(modules)})

    @staticmethod
    async def upload_module_to_install(request: Request, response: Response):
        return await ModulesAPIController._install(request, response, options={})

    @staticmethod
    async def _install(request: Request, response: Response, options: dict):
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

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_install_zip(file_storage, resolved)

        if success:
            request.app.reload()
            return response.render_json({"message": message}, status_code=200)
        return response.render_json({"error": message}, status_code=400)

    @staticmethod
    async def upload_module_to_update(request: Request, response: Response):
        form = request.form
        allow_backup = form.get("allow_backup", "false").lower() == "true"
        allow_upgrade = form.get("allow_upgrade", "false").lower() == "true"
        module_name = form.get("module_name")
        module_hash = form.get("module_hash") if form else None

        if not request.app.module_manager.isInstall(module_name):
            return response.render_json({"error": f"Module {module_name} is not installed"}), 400

        # Reuse install logic with update options
        files = request.files
        file_storage = files.get("file")
        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_install_zip(
            file_storage,
            {
                "module_name": module_name,
                "allow_update": True,
                "allow_upgrade": allow_upgrade,
                "allow_backup": allow_backup,
                "module_hash": module_hash
            },
        )
        if success:
            request.app.reload()
            return response.render_json({"message": message})
        return response.render_json({"error": message}), 400

    @staticmethod
    async def upload_core_to_update(request: Request, response: Response):
        if is_docker(request.app):
            error_msg = request.module.t(
                "base.docker_core_update_blocked",
                "La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker."
            )
            return response.render_json({"error": error_msg}, status_code=403)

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

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_update_core_zip(
            file_storage,
            options={"allow_backup": allow_backup, "allow_upgrade": allow_upgrade, "module_hash": module_hash},
        )
        if success:
            request.app.reload()
            return response.render_json({"message": message})
        return response.render_json({"error": message}), 400

    @staticmethod
    async def on_module_api(request: Request, response: Response):
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        await request.app.module_manager.on_module(mod)
        request.app.reload()
        return response.render_json({"success": True, "module": mod})

    @staticmethod
    async def off_module_api(request: Request, response: Response):
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        await request.app.module_manager.off_module(mod)
        request.app.reload()
        return response.render_json({"success": True, "module": mod})

    @staticmethod
    async def remove_module_api(request: Request, response: Response):
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        module_service = ModuleService(module=request.module)
        success, message = await module_service.remove_module(mod)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message})
        return response.render_json({"success": False, "error": message}), 400

__all__ = ["ModulesAPIController"]
