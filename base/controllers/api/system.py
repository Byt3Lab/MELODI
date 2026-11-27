import asyncio
import threading
from core.routing.request import Request
from core.routing.response import Response
from base.services.install_service import InstallService

class SystemAPIController:
    @staticmethod
    async def ping(request: Request, response: Response):
        app = request.app
        config = getattr(app, "config", None)
        return response.render_json({
            "status": "API is working!",
            "booted_mode": getattr(app, "booted_mode", "installer"),
            "boot_id": getattr(app, "boot_id", None),
            "boot_ts": getattr(app, "boot_ts", None),
            "config_version": getattr(app, "_local_config_version", None),
            "supervision_mode": getattr(app, "supervision_mode", "standalone"),
            "is_installed": config.is_installed() if config else False,
            "is_finish_install": config.is_finish_install() if config else False,
        }), 200

    @staticmethod
    async def install_api(request: Request, response: Response):
        data = request.json or {}
        install_service = InstallService(request.module)
        res = await install_service.install(data)
        return response.render_json(data=res.data), res.status_code

    @staticmethod
    async def install_local_pair_api(request: Request, response: Response):
        """Valide l'association avec le serveur central et récupère la clé API."""
        data = request.json or {}
        install_service = InstallService(request.module)
        res = await install_service.pair_central(data)
        return response.render_json(data=res.data), res.status_code

    @staticmethod
    async def install_local_api(request: Request, response: Response):
        """Finalise l'installation d'un Serveur Local (avec SQLite)."""
        data = request.json or {}
        install_service = InstallService(request.module)
        res = await install_service.install_local(data)
        return response.render_json(data=res.data), res.status_code

    @staticmethod
    async def check_db_connection(request: Request, response: Response):
        import asyncpg
        data = request.json or {}
        host = data.get("host", "localhost")
        port = data.get("port", "5432")
        user = data.get("user", "")
        password = data.get("password", "")
        name = data.get("name", "")

        try:
            conn = await asyncpg.connect(user=user, password=password, database=name, host=host, port=port)
            version_str = await conn.fetchval("SELECT current_setting('server_version_num')")
            await conn.close()
            
            try:
                version_num = int(version_str)
                if version_num < 120000:
                    return response.render_json({"status": "version_error", "message": "La version de PostgreSQL doit être >= 12.0"})
            except (ValueError, TypeError):
                pass
                
            response.set_session("db_verified", True)
            return response.render_json({"status": "ok"})
            
        except asyncpg.exceptions.InvalidCatalogNameError:
            return response.render_json({"status": "db_not_found"})
        except asyncpg.exceptions.InvalidPasswordError:
            return response.render_json({"status": "auth_failed"})
        except Exception as e:
            return response.render_json({"status": "unreachable", "error": str(e)})

    @staticmethod
    async def create_db(request: Request, response: Response):
        import asyncpg
        data = request.json or {}
        host = data.get("host", "localhost")
        port = data.get("port", "5432")
        user = data.get("user", "")
        password = data.get("password", "")
        name = data.get("name", "")

        try:
            conn = await asyncpg.connect(user=user, password=password, database="postgres", host=host, port=port)
            await conn.execute(f'CREATE DATABASE "{name}"')
            await conn.close()
            response.set_session("db_verified", True)
            return response.render_json({"status": "ok"})
        except Exception as e:
            return response.render_json({"status": "error", "error": str(e)})

    @staticmethod
    async def install_init_data_api(request: Request, response: Response):
        from core.utils import load_countries, load_languages, load_timezones, load_currencies
        running_config = getattr(request.module.app, "running_config", None) or {}
        plateform = str(running_config.get("plateform", "")).lower()
        default_db_host = "host.docker.internal" if "docker" in plateform else "localhost"

        data = {
            "countries": load_countries(),
            "languages": load_languages(),
            "timezones": load_timezones(),
            "currencies": load_currencies(),
            "running_config": running_config,
            "default_db_host": default_db_host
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
    async def finish_install_api(request: Request, response: Response):
        install_service = InstallService(request.module)
        res = await install_service.finalize_install()
        return response.render_json(data=res.data), res.status_code
    
    @staticmethod
    async def not_found_api(request: Request, response: Response):
        path = request.params.get("path", request.path)
        return response.render_json({"end_point_not_found": path}), 404

    @staticmethod
    async def restart_server(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "Le redémarrage manuel du serveur")

        pm_enabled = getattr(request.app.config, "PROCESS_MANAGER_ENABLED", None)
        if pm_enabled is None:
            pm_enabled = getattr(request.app.config, "SIDECAR_ENABLED", "true")
        if str(pm_enabled).lower() in ["false", "0", "off", "disabled"]:
            return response.render_json({
                "status": "error",
                "message": "Le Process Manager est désactivé. Le rechargement du serveur via le tableau de bord n'est pas disponible. Veuillez effectuer cette opération directement sur le serveur."
            }), 400

        res = request.app.schedule_restart() if hasattr(request.app, "schedule_restart") else request.app.reload()
        return response.render_json(res), 200

    @staticmethod
    async def soft_reload_server(request: Request, response: Response):
        if not hasattr(request.app, "soft_reload"):
            return response.render_json({
                "status": "error",
                "message": "Soft reload non supporté sur cette instance."
            }), 501
        await request.app.soft_reload()
        version = await request.app.bump_config_version() if hasattr(request.app, "bump_config_version") else None
        return response.render_json({
            "status": "reloaded",
            "config_version": version,
        }), 200

    @staticmethod
    async def stop_server(request: Request, response: Response):
        pm_enabled = getattr(request.app.config, "PROCESS_MANAGER_ENABLED", None)
        if pm_enabled is None:
            pm_enabled = getattr(request.app.config, "SIDECAR_ENABLED", "true")
        if str(pm_enabled).lower() in ["false", "0", "off", "disabled"]:
            return response.render_json({
                "status": "error",
                "message": "Le Process Manager est désactivé. L'arrêt du serveur via le tableau de bord n'est pas disponible. Veuillez effectuer cette opération directement sur le serveur."
            }), 400

        stopped = request.app.stop()
        if not stopped:
            return response.render_json({
                "status": "error",
                "message": "Le Process Manager est désactivé. L'arrêt du serveur via le tableau de bord n'est pas disponible."
            }), 400
        return response.render_json({"status": "Server stopped"})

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
