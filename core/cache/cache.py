from __future__ import annotations

from typing import Any, Optional, TYPE_CHECKING
from .memory_cache import MemoryCache
from .file_cache import FileCache
from .redis_cache import RedisCache
from .custom_module_cache import CustomModuleCache

if TYPE_CHECKING:
   from .cache_interface import CacheInterface
   from core import Application

class Cache:
    """
    Main Cache service class that delegates to a configured backend.
    """
    
    def __init__(self, type: str = "memory", app: Application | None = None, **kwargs):
        self.app = app
        self.backend: CacheInterface = self._create_backend(type, **kwargs)

    def _create_backend(self, type: str = "memory", **kwargs) -> CacheInterface:
        if type in ["memory", "local_memory"]:
            return MemoryCache()
        elif type == "file":
            return FileCache(**kwargs)
        elif type == "redis":
            return RedisCache(**kwargs)
        elif type == "custom_module":
            target_module = kwargs.get("target_module") or (getattr(self.app.config, "CUSTOM_CACHE_MODULE", "") if self.app else "")
            return CustomModuleCache(app=self.app, target_module=target_module)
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