from __future__ import annotations
from inspect import isclass
from typing import TYPE_CHECKING
from core.utils import is_async_function
from core.routing.middleware import Middleware
from core.routing.controller import Controller

if TYPE_CHECKING:
    from core.module.module import Module

class AdminRouter:
    def __init__(self, id: str, type_router:str = "web", module: Module | None = None):
        self.id = id
        self.module = module
        self.type_router = type_router
        self.app = module.app if module else None
        self.routes: dict[str, dict] = {}  # Clé : "METHOD:path" -> Valeur : dict configuration
        self.children: list[dict] = []     # Sous-routeurs d'administration
        self.middlewares: list[Middleware] = []

    def add_route(self, path: str, controller: Controller | None = None, methods: list[str] = ["GET"], middlewares: list[Middleware] = [], options: dict | None = None):
        """
        Ajoute une route statique d'administration.
        Exemple : /products ou /settings
        """
        def decorator(c: Controller):
            if isinstance(c, Controller) or (isclass(c) and issubclass(c, Controller)):
                handler_callable = c.handler if isinstance(c, Controller) else c.handler
                instance = c if isinstance(c, Controller) else c()
            else:
                handler_callable = c
                instance = c

            if not is_async_function(handler_callable):
                raise TypeError(f"Le handler de '{getattr(c, '__name__', str(c))}' doit être asynchrone.")
            
            # Normalisation stricte du chemin statique (ex: "/products")
            cleaned_path = "/" + path.strip("/") if path != "/" else "/"
            
            # Enregistrement direct pour chaque méthode HTTP demandée
            for method in methods:
                route_key = f"{method.upper()}:{cleaned_path}"
                self.routes[route_key] = {
                    "path": cleaned_path,
                    "controller": instance,
                    "middlewares": middlewares or [],
                    "options": options or {}
                }
            return c

        if controller is not None:
            return decorator(controller)
        
        return decorator

    def add_router(self, router: 'AdminRouter', url_prefix: str = ""):
        self.children.append({
            "router": router,
            "prefix": url_prefix.strip("/")
        })

    def add_middleware(self, middleware: Middleware):
        if not isinstance(middleware, Middleware):
            raise TypeError("Middleware doit être une instance de Middleware")
        self.middlewares.append(middleware)

    def match(self, path: str, method: str) -> tuple[Controller | None, list[Middleware]]:
        """
        Recherche par correspondance exacte (Statique).
        Retourne : (Controller, Total_Middlewares) - Pas de dictionnaire de paramètres requis !
        """
        method = method.upper()
        cleaned_path = "/" + path.strip("/") if path != "/" else "/"
        route_key = f"{method}:{cleaned_path}"

        # 1. Recherche directe dans le routeur admin actuel
        if route_key in self.routes:
            route = self.routes[route_key]
            total_middlewares = list(self.middlewares) + route["middlewares"]
            return route["controller"], total_middlewares

        # 2. Recherche dans les sous-routeurs admin (ex: modules d'administration)
        for child_info in self.children:
            child: 'AdminRouter' = child_info["router"]
            prefix = child_info["prefix"]

            if prefix:
                prefix_path = "/" + prefix
                if cleaned_path.startswith(prefix_path):
                    # Découpage du préfixe fixe
                    remaining = cleaned_path[len(prefix_path):]
                    remaining = "/" + remaining.strip("/") if remaining != "/" else "/"
                    
                    controller, child_middlewares = child.match(remaining, method)
                    if controller:
                        return controller, self.middlewares + child_middlewares
            else:
                controller, child_middlewares = child.match(cleaned_path, method)
                if controller:
                    return controller, self.middlewares + child_middlewares

        return None, []

__all__ = ["AdminRouter"]