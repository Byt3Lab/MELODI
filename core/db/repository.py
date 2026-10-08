from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from core.module import Module

class Repository:
    def __init__(self, module: Module | Any = None):
        if module is not None and hasattr(module, "module_manager") and hasattr(module, "db"):
            # L'instance passée est l'Application elle-même
            self.module = module.module_manager.get_module("base") if hasattr(module.module_manager, "get_module") else None
            self.db = module.db
        elif module is not None and hasattr(module, "app") and getattr(module, "app", None) and getattr(module, "app") != module:
            self.module = module
            self.db = getattr(module.app, "db", None)
        elif module is not None and hasattr(module, "db"):
            self.module = None
            self.db = module.db
        else:
            self.module = module
            self.db = None
        
    def get_session(self):
        if not self.db:
            raise RuntimeError("Base de données non disponible sur ce Repository.")
        return self.db.get_session()

    async def execute(self, query: str | Any, params: dict = None, query_type: str = "read"):
        if not self.db:
            raise RuntimeError("Base de données non disponible sur ce Repository.")
        return await self.db.execute(query, params, query_type)