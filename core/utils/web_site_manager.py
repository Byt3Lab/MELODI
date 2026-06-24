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
        path_file = os.path.join(self.PATH_DIR_CONFIG, "site_active.txt")
        if os.path.exists(path_file):
            with open(path_file, "r", encoding="utf-8") as f:
                self.site_active = f.read().strip()
        else:
            self.site_active = "base"
    
    def set_site_active(self, module_name:str):
        if module_name not in self.list_sites:
            raise ValueError(f"Module name {module_name} not found")
        path_file = os.path.join(self.PATH_DIR_CONFIG, "site_active.txt")
        with open(path_file, "w", encoding="utf-8") as f:
            f.write(module_name)
        self.site_active = module_name

    def register_site(self, module_name:str, router:Router, infos:dict|None):
        self.list_sites[module_name] = {
            "router": router,
            "infos": infos
        }

    def get_active_router(self) -> Router:
        from core.routing import Routers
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