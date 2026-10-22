from __future__ import annotations

from typing import Any, Optional, TYPE_CHECKING
from .memory_cache import MemoryCache
from .file_cache import FileCache
from .redis_cache import RedisCache
from .custom_module_cache import CustomModuleCache

if TYPE_CHECKING:
   from .cache_interface import CacheInterface
   from core import Application

import logging

logger = logging.getLogger("core.cache")

class Cache:
    """
    Main Cache service class that delegates directly to a configured backend.
    """
    
    def __init__(self, type: str = "memory", app: Application | None = None, backend: str | None = None, **kwargs):
        self.app = app
        backend_type = backend or type
        self.backend: CacheInterface = self._create_backend(backend_type, **kwargs)

    def _create_backend(self, type: str = "memory", **kwargs) -> CacheInterface:
        backend_kwargs = kwargs.copy()
        target_module = backend_kwargs.pop("target_module", None)

        if type in ["memory", "local_memory"]:
            return MemoryCache()
        elif type == "file":
            cache_dir = backend_kwargs.pop("cache_dir", ".cache_storage")
            return FileCache(cache_dir=cache_dir)
        elif type == "redis":
            host = backend_kwargs.pop("host", "localhost")
            port = backend_kwargs.pop("port", 6379)
            db = backend_kwargs.pop("db", 0)
            password = backend_kwargs.pop("password", None)
            return RedisCache(host=host, port=port, db=db, password=password, **backend_kwargs)
        elif type == "custom_module":
            mod = target_module or (getattr(self.app.config, "CUSTOM_CACHE_MODULE", "") if self.app else "")
            return CustomModuleCache(app=self.app, target_module=mod)
        else:
            return MemoryCache()


    def reload_backend(self, type: str = "memory", **kwargs):
        self.backend = self._create_backend(type, **kwargs)

    def get(self, key: str) -> Any:
        return self.backend.get(key)

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        self.backend.set(key, value, ttl)

    def delete(self, key: str) -> None:
        self.backend.delete(key)

    def clear(self) -> None:
        self.backend.clear()

    def exists(self, key: str) -> bool:
        return self.backend.exists(key)

    def remember(self, key: str, callback, ttl: Optional[int] = None) -> Any:
        """
        Get an item from the cache, or execute the given callback and store the result.
        """
        value = self.get(key)
        if value is not None:
            return value
        
        value = callback()
        self.set(key, value, ttl)
        return value


    @staticmethod
    async def test_backend(type: str = "local_memory", app: Application | None = None, **kwargs) -> dict:
        """
        Tests connection and write/read speed for a target cache backend.
        Returns dict with keys: success (bool), message (str), ping_ms (float).
        """
        import time
        start = time.perf_counter()
        try:
            if type in ["memory", "local_memory"]:
                test_cache = MemoryCache()
            elif type == "file":
                test_cache = FileCache()
            elif type == "redis":
                host = kwargs.get("host", "localhost")
                port = int(kwargs.get("port", 6379))
                password = kwargs.get("password") or None
                db = int(kwargs.get("db", 0))
                test_cache = RedisCache(host=host, port=port, password=password, db=db, socket_timeout=3.0)
                if hasattr(test_cache, "ping"):
                    test_cache.ping()
            elif type == "custom_module":
                target_module = kwargs.get("target_module")
                if not target_module:
                    return {"success": False, "message": "Aucun module de cache cible n'a été spécifié.", "ping_ms": 0}
                if app and hasattr(app, "module_manager"):
                    loaded_mods = getattr(app.module_manager, "modules", {})
                    if target_module not in loaded_mods:
                        return {"success": False, "message": f"Le module '{target_module}' n'est pas actif.", "ping_ms": 0}
                test_cache = CustomModuleCache(app=app, target_module=target_module)
            else:
                return {"success": False, "message": f"Type de cache inconnu: {type}", "ping_ms": 0}

            # Conduct read/write diagnostic ping
            test_key = "__melodi_ping_test__"
            test_val = f"ping_{time.time()}"

            if hasattr(test_cache, "async_set"):
                await test_cache.async_set(test_key, test_val, ttl=10)
                read_res = await test_cache.async_get(test_key)
                await test_cache.async_delete(test_key)
            else:
                test_cache.set(test_key, test_val, ttl=10)
                read_res = test_cache.get(test_key)
                test_cache.delete(test_key)

            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            
            if type == "custom_module" and read_res is None:
                # Custom module may respond asynchronously or return custom payload
                return {"success": True, "message": f"Module '{target_module}' contacté avec succès.", "ping_ms": elapsed_ms}

            return {"success": True, "message": f"Connexion au cache ({type}) réussie !", "ping_ms": elapsed_ms}

        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {"success": False, "message": f"Échec de connexion au cache ({type}): {str(exc)}", "ping_ms": elapsed_ms}