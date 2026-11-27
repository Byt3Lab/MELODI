from __future__ import annotations
import re
from typing import TYPE_CHECKING, Callable
from core.utils import is_async_function

if TYPE_CHECKING:
    from core.module import Module

class Router:
    def __init__(self, id: str, type_router:str="web", module: Module | None = None):
        self.id = id
        self.module :Module|None = module
        self.type_router = type_router
        self.app :Application|None = module.app if module else None
        self.routes: dict[str, list[dict]] = {
            "GET": [],
            "POST": [],
            "PUT": [],
            "DELETE": [],
            "PATCH": [],
            "OPTIONS": [],
            "HEAD": [],
            "TRACE": [],
            "CONNECT": []
        }
        self.static_routes: dict[str, dict[str, dict]] = {
            "GET": {},
            "POST": {},
            "PUT": {},
            "DELETE": {},
            "PATCH": {},
            "OPTIONS": {},
            "HEAD": {},
            "TRACE": {},
            "CONNECT": {}
        }
        self.children: list[dict] = []  # Stocke {"router": Router, "prefix": str}
        self.middlewares: list[Callable] = []

    def add_route(self, path: str, controller: Callable | None = None, methods: list[str] = ["GET"], middlewares: list[Callable] = [], options: dict | None = None):
        """
        Ajoute une route au routeur actuel.
        Supporte les routes statiques exactes et les routes dynamiques (<name>, <int:id>, <path:filepath>).
        Peut s'utiliser de deux manières :
        1. router.add_route("/home", controller=mon_controller_func)
        2. @router.add_route("/home")
        """

        def decorator(c):
            # Normalisation du chemin
            cleaned_path = "/" + path.strip("/") if path != "/" else "/"
            has_params = "<" in cleaned_path and ">" in cleaned_path
            
            # Convert Werkzeug-style <type:name> or <name> to named regex groups.
            def _to_regex(m):
                raw = m.group(1)
                if ":" in raw:
                    converter, name = raw.split(":", 1)
                    if converter == "path":
                        return f"(?P<{name}>.+)"
                    elif converter == "int":
                        return f"(?P<{name}>[0-9]+)"
                    else:
                        return f"(?P<{name}>[^/]+)"
                return f"(?P<{raw}>[^/]+)"
            
            pattern = re.sub(r"<([^>]+)>", _to_regex, cleaned_path)
            regex = re.compile(f"^{pattern}$")

            for method in methods:
                method = method.upper()
                # Enregistrement complet incluant les middlewares spécifiques et les options
                if method not in self.routes:
                    raise ValueError(f"Méthode HTTP invalide : {method}")
            
                route_data = {
                    "path": cleaned_path,
                    "controller": c,
                    "methods": [m.upper() for m in methods],
                    "regex": regex,
                    "middlewares": middlewares or [],
                    "options": options or {}
                }
                self.routes[method].append(route_data)
                if not has_params:
                    self.static_routes[method][cleaned_path] = route_data
            return c  # Retourne l'objet décoré d'origine

        # Si le contrôleur est passé directement en argument
        if controller is not None:
            return decorator(controller)
        
        return decorator
    
    def add_router(self, router: 'Router', url_prefix: str = ""):
        if not isinstance(router, Router):
            raise f"router is not instance of router"

        self.children.append({
            "router": router,
            "prefix": url_prefix.strip("/")
        })

    def add_child(self, router: 'Router', url_prefix: str = ""):
        self.add_router(router, url_prefix)

    def add_middleware(self, middleware: Callable):
        if not callable(middleware):
            raise TypeError(f"Middleware doit être appelable (Callable)")
        self.middlewares.append(middleware)

    def match(self, path: str, method: str) -> tuple[Callable | None, dict, list[Callable]|None, dict|None, 'Module'|None]:
        """
        Recherche récursivement la route.
        Retourne un tuple : (Controller, URL_Params, Total_Middlewares, Options)
        """
        
        cleaned_path = "/" + path.strip("/") if path != "/" else "/"
        method = method.upper()
        
        if method not in self.routes:
            raise ValueError(f"Méthode HTTP '{method}' invalide")

        # 1. Analyse instantanée O(1) des routes statiques
        if cleaned_path in self.static_routes[method]:
            route = self.static_routes[method][cleaned_path]
            total_middlewares = list(self.middlewares) + route["middlewares"]
            return route["controller"], {}, total_middlewares, route["options"], getattr(self, 'module', None)

        # 2. Analyse séquentielle des Regex pour la méthode demandée
        for route in self.routes[method]:
            match = route["regex"].match(cleaned_path)
            if match:
                total_middlewares = list(self.middlewares) + route["middlewares"]
                return route["controller"], match.groupdict(), total_middlewares, route["options"], getattr(self, 'module', None)
            
        # 3. Analyse récursive des routeurs enfants (sous-groupes)
        for child_info in self.children:
            child: 'Router' = child_info["router"]
            prefix = child_info["prefix"]
            
            if prefix:
                prefix_path = "/" + prefix
                if cleaned_path.startswith(prefix_path):
                    remaining = cleaned_path[len(prefix_path):]
                    if not remaining:
                        remaining = "/"
                    elif not remaining.startswith("/"):
                        remaining = "/" + remaining
                    
                    controller, params, child_middlewares, options, module = child.match(remaining, method)
                    if controller:
                        # Fusion en cascade : Mes middlewares + ceux de l'enfant (et des sous-routes)
                        return controller, params, self.middlewares + child_middlewares, options, module
            else:
                controller, params, child_middlewares, options, module = child.match(cleaned_path, method)
                if controller:
                    return controller, params, self.middlewares + child_middlewares, options, module

        return None, {}, [], None, None

__all__ = ["Router"]