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

    async def load_site_active_db(self):
        from core.utils import get_config_db, save_config_db, get_config, delete_config
        val = await get_config_db("site_active", app=self.app)
        if val is None or not str(val).strip():
            file_val = get_config("site_active")
            if file_val and str(file_val).strip():
                val = str(file_val).strip()
                await save_config_db("site_active", val, app=self.app)
                delete_config("site_active")
        self.site_active = str(val).strip() if val else "base"
    
    def update_public_router(self):
        """
        Met à jour de façon déterministe le routeur racine dans app.public_router
        avec le routeur du site actuellement actif.
        Préserve les autres routeurs enfants (comme base_web_special).
        """
        if hasattr(self.app, 'public_router') and self.app.public_router:
            active_router = self.get_active_router()
            known_site_routers = {site["router"] for site in self.list_sites.values() if isinstance(site, dict) and "router" in site}
            for child in self.app.public_router.children:
                if child.get("is_site") or child.get("router") in known_site_routers:
                    child["router"] = active_router
                    child["is_site"] = True
                    child["prefix"] = ""
                    return
            self.app.public_router.children.append({
                "router": active_router,
                "prefix": "",
                "is_site": True
            })

    def set_site_active(self, module_name:str):
        if module_name not in self.list_sites:
            raise ValueError(f"Module name {module_name} not found")
        from core.utils import save_config_db, run_background
        try:
            run_background(save_config_db("site_active", module_name, app=self.app))
        except Exception:
            pass
        
        self.site_active = module_name
        self.update_public_router()

    async def set_site_active_async(self, module_name:str):
        if module_name not in self.list_sites:
            raise ValueError(f"Module name {module_name} not found")
        from core.utils import save_config_db
        await save_config_db("site_active", module_name, app=self.app)
        
        self.site_active = module_name
        self.update_public_router()

    def clear(self):
        from core.utils import save_config_db, run_background
        try:
            run_background(save_config_db("site_active", "base", app=self.app))
        except Exception:
            pass
        self.site_active = "base"
        self.update_public_router()

    async def clear_async(self):
        from core.utils import save_config_db
        try:
            await save_config_db("site_active", "base", app=self.app)
        except Exception:
            pass
        self.site_active = "base"
        self.update_public_router()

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