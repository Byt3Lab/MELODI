from __future__ import annotations
import re
from inspect import isclass
from typing import TYPE_CHECKING
from core.utils import is_async_function
from core.routing.middleware import Middleware

if TYPE_CHECKING:
    from core.routing.controller import Controller
    from core.module.module import Module

class Router:
    def __init__(self, id: str, type_router:str="web", module: Module | None = None):
        self.id = id
        self.module = module
        self.type_router = type_router
        self.app = module.app if module else None
        self.routes: dict[str, dict] = {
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
        self.children: list[dict] = []  # Stocke {"router": Router, "prefix": str}
        self.middlewares: list[Middleware] = []

    def add_route(self, path: str, controller: Controller | None = None, methods: list[str] = ["GET"], middlewares: list[Middleware] = [], options: dict | None = None):
        """
        Ajoute une route au routeur actuel.
        Peut s'utiliser de deux manières :
        1. router.add_route("/home", controller=MonController())
        2. @router.add_route("/home")
        """

        def decorator(c):
            # Determine if 'c' is a controller instance (has .handler) or a plain async callable
            if not hasattr(c, 'handler'):
                raise TypeError(f"Le handler ou la méthode 'handler' de '{getattr(c, '__name__', type(c).__name__)}' doit être une fonction asynchrone (async def).")
            
            handler_callable = c.handler
            instance = c

            if not is_async_function(handler_callable):
                raise TypeError(f"Le handler ou la méthode 'handler' de '{getattr(c, '__name__', type(c).__name__)}' doit être une fonction asynchrone (async def).")
            
            # Nettoyage et normalisation du chemin
            cleaned_path = "/" + path.strip("/") if path != "/" else "/"
            
            # Convert Werkzeug-style <type:name> or <name> to named regex groups.
            def _to_regex(m):
                raw = m.group(1)
                if ":" in raw:
                    converter, name = raw.split(":", 1)
                    if converter == "path":
                        return f"(?P<{name}>.+)"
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
            
                self.routes[method].append({
                    "path": cleaned_path,
                    "controller": instance,
                    "methods": [m.upper() for m in methods],
                    "regex": regex,
                    "middlewares": middlewares or [],
                    "options": options or {}
                })
            return c  # Retourne l'objet décoré d'origine

        # Si le contrôleur est passé directement en argument
        if controller is not None:
            return decorator(controller)
        
        return decorator
    
    def add_router(self, router: 'Router', url_prefix: str = ""):
        self.children.append({
            "router": router,
            "prefix": url_prefix.strip("/")
        })
        print(self.routes)

    def add_child(self, router: 'Router', url_prefix: str = ""):
        self.add_router(router, url_prefix)

    def add_middleware(self, middleware: Middleware):
        if not isinstance(middleware, Middleware):
            raise TypeError(f"Middleware doit être une instance de Middleware")
        self.middlewares.append(middleware)

    def match(self, path: str, method: str) -> tuple[Controller | None, dict, list[Middleware], dict|None]:
        """
        Recherche récursivement la route.
        Retourne un tuple : (Controller, URL_Params, Total_Middlewares, Options)
        """
        from core.routing.controller import Controller
        method = method.upper()
        cleaned_path = "/" + path.strip("/") if path != "/" else "/"
        method = method.upper()
        
        if method not in self.routes:
            raise ValueError(f"Méthode HTTP '{method}' invalide")

        # 1. Analyse des routes du routeur actuel
        # 1. Analyse séquentielle des Regex pour la méthode demandée
        print(f"self.routes[method] : {self.routes[method]}")
        for route in self.routes[method]:
            match = route["regex"].match(cleaned_path)
            if match:
                total_middlewares = list(self.middlewares) + route["middlewares"]
                return route["controller"], match.groupdict(), total_middlewares, route["options"]
            
        # 2. Analyse récursive des routeurs enfants (sous-groupes)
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
                    
                    controller, params, child_middlewares, options = child.match(remaining, method)
                    if controller:
                        # Fusion en cascade : Mes middlewares + ceux de l'enfant (et des sous-routes)
                        return controller, params, self.middlewares + child_middlewares, options
            else:
                controller, params, child_middlewares, options = child.match(cleaned_path, method)
                if controller:
                    return controller, params, self.middlewares + child_middlewares, options

        return None, {}, [], None

__all__ = ["Router"]