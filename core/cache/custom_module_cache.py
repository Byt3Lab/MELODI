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

    def get(self, key: str) -> Any:
        if not self.app or not self.target_module:
            return None
        payload = {"key": key}
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "cache_get", payload)
            )
        except Exception:
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        if not self.app or not self.target_module:
            return
        payload = {"key": key, "value": value, "ttl": ttl}
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "cache_set", payload)
            )
        except Exception:
            pass

    def delete(self, key: str) -> None:
        if not self.app or not self.target_module:
            return
        payload = {"key": key}
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "cache_delete", payload)
            )
        except Exception:
            pass

    def clear(self) -> None:
        if not self.app or not self.target_module:
            return
        payload = {}
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "cache_clear", payload)
            )
        except Exception:
            pass

    def exists(self, key: str) -> bool:
        if not self.app or not self.target_module:
            return False
        payload = {"key": key}
        try:
            loop = asyncio.get_event_loop()
            return bool(loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "cache_exists", payload)
            ))
        except Exception:
            return False
