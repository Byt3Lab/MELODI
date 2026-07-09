import asyncio
import threading
from core.routing.request import Request
from core.routing.response import Response
from base.services.install_service import InstallService
from core.routing import Request, Response

class SystemAPIController:
    @staticmethod
    async def status(request: Request, response: Response):
        return response.render_json({"status": "Admin API is working!"})

    @staticmethod
    async def install_api(request: Request, response: Response):
        data = request.json or {}
        install_service = InstallService(request.module)
        res = await install_service.install(data)
        return response.render_json(data=res.data), res.status_code

    @staticmethod
    async def install_init_data_api(request: Request, response: Response):
        from core.utils import load_countries, load_languages, load_timezones, load_currencies
        data = {
            "countries": load_countries(),
            "languages": load_languages(),
            "timezones": load_timezones(),
            "currencies": load_currencies()
        }
        return response.render_json(data)

    @staticmethod
    async def install_sys_check_api(request: Request, response: Response):
        import sys
        import os
        from core import PATH_DIR_RACINE, PATH_DIR_CONFIG, PATH_DIR_MODULES
        from core.utils import join_paths
        
        PATH_DIR_STORAGE = join_paths(PATH_DIR_RACINE, "storage")
        
        # Python version check (req >= 3.10)
        py_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        py_ok = sys.version_info >= (3, 10)
        
        # Permissions check
        dirs_to_check = {
            "Configuration (config/)": PATH_DIR_CONFIG,
            "Stockage (storage/)": PATH_DIR_STORAGE,
            "Modules (modules/)": PATH_DIR_MODULES
        }
        
        dir_checks = []
        for name, path in dirs_to_check.items():
            exists = os.path.exists(path)
            writable = os.access(path, os.W_OK) if exists else False
            dir_checks.append({
                "name": name,
                "path": path,
                "exists": exists,
                "writable": writable
            })
            
        system_ok = py_ok and all(d["writable"] for d in dir_checks)
        
        return response.render_json({
            "python_version": py_version,
            "python_ok": py_ok,
            "dir_checks": dir_checks,
            "system_ok": system_ok
        })

    @staticmethod
    async def not_found_api(request: Request, response: Response):
        path = request.params.get("path", request.path)
        return response.render_json({"end_point_not_found": path}), 404

    @staticmethod
    async def restart_server(request: Request, response: Response):
        await request.app.restart()
        return response.render_json({"status": "Server restarted"})

    @staticmethod
    async def test_async(request: Request, response: Response):
        threading_name = threading.current_thread().name
        threading_id = threading.get_ident()
        start = __import__("time").perf_counter()
        await asyncio.sleep(3)
        end = __import__("time").perf_counter()
        duration = end - start
        return response.render_json({
            "start": start,
            "end": end,
            "duration": f"{duration:.2f}s",
            "thread_name": threading_name,
            "thread_id": threading_id,
        })
