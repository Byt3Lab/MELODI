from __future__ import annotations
from inspect import isclass
from typing import TYPE_CHECKING
from core.utils import is_async_function
from core.routing.middleware import Middleware
from core.routing.controller import Controller

if TYPE_CHECKING:
    from core.module.module import Module

class AdminRouter:
    def __init__(self, id: str, type_router: str = "web", module: Module | None = None):
        self.id = id
        self.module = module
        self.type_router = type_router
        self.app = module.app if module else None
        self.routes: dict[str, dict] = {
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
        self.children: list[dict] = []     # Sous-routeurs d'administration
        self.middlewares: list[Middleware] = []

    def add_route(self, path: str, controller: Controller | type[Controller] | None = None, methods: list[str] = ["GET"], middlewares: list[Middleware] = [], options: dict | None = None):
        """
        Ajoute une route statique d'administration.
        Supporte l'appel direct et le mode décorateur.
        Exemple : @admin_router.add_route("/settings")
        """
        def decorator(c: Controller | type[Controller]):
            print(f"Adding route {path} to admin router {self.id}")

            # 1. Résolution de l'instance du contrôleur
            if isinstance(c, Controller) or (isclass(c) and issubclass(c, Controller)):
                handler_callable = c.handler if isinstance(c, Controller) else c.handler
                instance = c if isinstance(c, Controller) else c()
            else:
                raise TypeError(f"Le handler '{getattr(c, '__name__', str(c))}' doit être une instance ou une sous-classe de Controller.")

            # 2. Validation de l'asynchronisme
            if not is_async_function(handler_callable):
                raise TypeError(f"La méthode 'handler' de '{type(instance).__name__}' doit être une fonction asynchrone (async def).")
            
            # 3. Normalisation stricte du chemin statique (ex: "/products")
            cleaned_path = "/" + path.strip("/") if path != "/" else "/"
            
            # 4. Enregistrement direct O(1) pour chaque méthode HTTP demandée
            for method in methods:
                if method.upper() not in self.routes:
                    raise ValueError(f"Méthode HTTP '{method.upper()}' invalide")
                self.routes[method.upper()][cleaned_path] = {
                    "path": cleaned_path,
                    "controller": instance,
                    "middlewares": middlewares or [],
                    "options": options or {}
                }
            return c

        # Gestion du mode d'appel direct ou décorateur
        if controller is not None:
            return decorator(controller)
        return decorator

    def add_router(self, router: 'AdminRouter', url_prefix: str = ""):
        if not isinstance(router, AdminRouter):
            raise f"router is not instance of Admin router"

        self.children.append({
            "router": router,
            "prefix": url_prefix.strip("/")
        })

    def add_middleware(self, middleware: Middleware):
        if not isinstance(middleware, Middleware):
            raise TypeError("Middleware doit être une instance de Middleware")
        self.middlewares.append(middleware)

    def match(self, path: str, method: str) -> tuple[Controller | None, list[Middleware]|None, dict|None]:
        """
        Recherche par correspondance exacte (Statique).
        Retourne : (Controller, Total_Middlewares, Options)
        """
        cleaned_path = "/" + path.strip("/") if path != "/" else "/"
        
        if method not in self.routes:
            raise ValueError(f"Méthode HTTP '{method}' invalide")
        
        if cleaned_path in self.routes[method]:
            route = self.routes[method][cleaned_path]
            total_middlewares = list(self.middlewares) + route["middlewares"]
            return route["controller"], total_middlewares, route["options"]

        # 2. Recherche dans les sous-routeurs admin (ex: modules d'administration)
        for child_info in self.children:
            child: 'AdminRouter' = child_info["router"]
            prefix = child_info["prefix"]

            if prefix:
                prefix_path = "/" + prefix
                if cleaned_path.startswith(prefix_path):
                    remaining = cleaned_path[len(prefix_path):]
                    remaining = "/" + remaining.strip("/") if remaining != "/" else "/"
                    
                    controller, child_middlewares, options = child.match(remaining, method)
                    if controller:
                        return controller, self.middlewares + child_middlewares, options
            else:
                controller, child_middlewares, options = child.match(cleaned_path, method)
                if controller:
                    return controller, self.middlewares + child_middlewares, options

        return None, [], None

__all__ = ["AdminRouter"]