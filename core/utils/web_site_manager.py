from __future__ import annotations
import os
import pathlib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.application import Application
    from core.routing import Router 

class WebSiteManager:
    def __init__(self, app:Application):
        self.app = app
        self.list_sites:dict[str, dict[str, Router|dict]] = {}
        self.site_active:str = "base"
        self.PATH_DIR_CONFIG = self.app.config.PATH_DIR_CONFIG
        self.load_site_active()

    def load_site_active(self):
        from core.utils import get_config
        val = get_config("site_active")
        self.site_active = str(val).strip() if val else "base"
    
    def set_site_active(self, module_name:str):
        if module_name not in self.list_sites:
            raise ValueError(f"Module name {module_name} not found")
        from core.utils import save_config, save_config_db, run_background
        save_config("site_active", module_name)
        try:
            run_background(save_config_db("site_active", module_name, app=self.app))
        except Exception:
            pass
        
        old_router = self.get_active_router()
        self.site_active = module_name
        new_router = self.get_active_router()
        
        if hasattr(self.app, 'public_router') and self.app.public_router:
            for child in self.app.public_router.children:
                if child["router"] == old_router:
                    child["router"] = new_router
                    break

    async def set_site_active_async(self, module_name:str):
        if module_name not in self.list_sites:
            raise ValueError(f"Module name {module_name} not found")
        from core.utils import save_config, save_config_db
        await save_config_db("site_active", module_name, app=self.app)
        save_config("site_active", module_name)
        
        old_router = self.get_active_router()
        self.site_active = module_name
        new_router = self.get_active_router()
        
        if hasattr(self.app, 'public_router') and self.app.public_router:
            for child in self.app.public_router.children:
                if child["router"] == old_router:
                    child["router"] = new_router
                    break

    def clear(self):
        from core.utils import save_config
        save_config("site_active", "base")
        
        old_router = self.get_active_router()
        self.site_active = "base"
        new_router = self.get_active_router()
        
        if hasattr(self.app, 'public_router') and self.app.public_router:
            for child in self.app.public_router.children:
                if child["router"] == old_router:
                    child["router"] = new_router
                    break

    def register_site(self, module_name:str, router:Router, infos:dict|None):
        self.list_sites[module_name] = {
            "router": router,
            "infos": infos
        }

    def get_active_router(self) -> Router:
        from core.routing import Router
        """
        Retourne le routeur actif pour le dispatcher public.
        Sécurisé par un fallback automatique sur le site 'base'.
        """
        if self.site_active in self.list_sites:
            return self.list_sites[self.site_active]["router"]
        
        if "base" in self.list_sites:
            return self.list_sites["base"]["router"]
            
        return Router("default")

    def get_site(self, module_name:str):
        if module_name not in self.list_sites:
            raise ValueError(f"Module name {module_name} not found")
        return self.list_sites[module_name]

    def get_sites(self):
        return self.list_sites