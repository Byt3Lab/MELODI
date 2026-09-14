from __future__ import annotations

import asyncio
from typing import Any, Optional, TYPE_CHECKING
from .cache_interface import CacheInterface

if TYPE_CHECKING:
    from core import Application


class CustomModuleCache(CacheInterface):
    """
    Cache backend that delegates cache operations to a custom module via ActionManager.
    Target module must register actions: `cache_get`, `cache_set`, `cache_delete`, `cache_clear`, `cache_exists`.
    """

    def __init__(self, app: Application, target_module: str):
        self.app = app
        self.target_module = target_module

    async def async_get(self, key: str) -> Any:
        if not self.app or not self.target_module:
            return None
        payload = {"key": key}
        try:
            return await self.app.hook_manager.action.execute(self.target_module, "cache_get", payload)
        except Exception:
            return None

    async def async_set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        if not self.app or not self.target_module:
            return
        payload = {"key": key, "value": value, "ttl": ttl}
        try:
            await self.app.hook_manager.action.execute(self.target_module, "cache_set", payload)
        except Exception:
            pass

    async def async_delete(self, key: str) -> None:
        if not self.app or not self.target_module:
            return
        payload = {"key": key}
        try:
            await self.app.hook_manager.action.execute(self.target_module, "cache_delete", payload)
        except Exception:
            pass

    async def async_clear(self) -> None:
        if not self.app or not self.target_module:
            return
        payload = {}
        try:
            await self.app.hook_manager.action.execute(self.target_module, "cache_clear", payload)
        except Exception:
            pass

    async def async_exists(self, key: str) -> bool:
        if not self.app or not self.target_module:
            return False
        payload = {"key": key}
        try:
            res = await self.app.hook_manager.action.execute(self.target_module, "cache_exists", payload)
            return bool(res)
        except Exception:
            return False

    def get(self, key: str) -> Any:
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                # Running loop cannot use run_until_complete, return None or schedule
                return None
        except RuntimeError:
            pass
        payload = {"key": key}
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.async_get(key))
        except Exception:
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                asyncio.create_task(self.async_set(key, value, ttl))
                return
        except RuntimeError:
            pass
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(self.async_set(key, value, ttl))
        except Exception:
            pass

    def delete(self, key: str) -> None:
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                asyncio.create_task(self.async_delete(key))
                return
        except RuntimeError:
            pass
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(self.async_delete(key))
        except Exception:
            pass

    def clear(self) -> None:
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                asyncio.create_task(self.async_clear())
                return
        except RuntimeError:
            pass
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(self.async_clear())
        except Exception:
            pass

    def exists(self, key: str) -> bool:
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                return False
        except RuntimeError:
            pass
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.async_exists(key))
        except Exception:
            return False

