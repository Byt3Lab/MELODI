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
        self.routes: list[dict] = []
        self.children: list[dict] = []  # Stocke {"router": Router, "prefix": str}
        self.middlewares: list[Middleware] = []

    def add_route(self, path: str, controller: Controller | None = None, methods: list[str] = ["GET"], middlewares: list[Middleware] = [], options: dict | None = None):
        """
        Ajoute une route au routeur actuel.
        Peut s'utiliser de deux manières :
        1. router.add_route("/home", controller=MonController())
        2. @router.add_route("/home")
        """
        from core.routing.controller import Controller

        def decorator(c):
            # Determine if 'c' is a controller instance (has .handler) or a plain async callable
            if hasattr(c, 'handler') and not callable(c):
                handler_callable = c.handler
                instance = c
            elif isinstance(c, type) and hasattr(c, 'handler'):
                # Class passed (not instance) — instantiate without args (unusual)
                instance = c()
                handler_callable = instance.handler
            elif hasattr(c, 'handler'):
                # Instance with handler method
                handler_callable = c.handler
                instance = c
            else:
                handler_callable = c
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
            
            # Enregistrement complet incluant les middlewares spécifiques et les options
            self.routes.append({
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

    def add_child(self, router: 'Router', url_prefix: str = ""):
        self.add_router(router, url_prefix)

    def add_middleware(self, middleware: Middleware):
        if not isinstance(middleware, Middleware):
            raise TypeError(f"Middleware doit être une instance de Middleware")
        self.middlewares.append(middleware)

    def before_request(self):
        """Décorateur pour ajouter un middleware s'exécutant avant la route."""
        def decorator(f):
            # On convertit le callable en Middleware si nécessaire
            # (Implémentation simplifiée pour compatibilité)
            from core.routing.middleware import Middleware
            class CallbackMiddleware(Middleware):
                async def execute(self, request, response):
                    return await f(request, response)
            self.add_middleware(CallbackMiddleware())
            return f
        return decorator

    def after_request(self):
        """Décorateur pour ajouter un middleware s'exécutant après la route."""
        # Note: Le nouveau système de middleware est principalement 'before'
        # Pour une vraie compatibilité 'after', il faudrait modifier le Dispatcher
        def decorator(f):
            return f
        return decorator

    def add_many_routes(self, routes: list[dict], before_request: list[Middleware] | None = None):
        """
        Ajoute plusieurs routes d'un coup.
        Prend en charge la récursion optionnelle via 'children'.
        """
        for route in routes:
            path = route.get("path")
            methods = route.get("methods", ["GET"])
            controller = route.get("controller")
            children = route.get("children", [])
            middlewares = route.get("middlewares", [])
            
            # Fusionner avec les middlewares passés à add_many_routes
            total_middlewares = (before_request or []) + (middlewares or [])
            
            self.add_route(path, controller=controller, methods=methods, middlewares=total_middlewares)
            
            if children:
                # Pour les enfants, on crée un sous-routeur ou on aplatit?
                # Ici on aplatit pour simplifier si le prefix est géré
                for child in children:
                    child_path = path.rstrip("/") + "/" + child.get("path").lstrip("/")
                    child_copy = child.copy()
                    child_copy["path"] = child_path
                    # On réutilise les middlewares du parent
                    child_copy["middlewares"] = total_middlewares + child.get("middlewares", [])
                    self.add_many_routes([child_copy])

    def match(self, path: str, method: str) -> tuple[Controller | None, dict, list[Middleware]]:
        """
        Recherche récursivement la route.
        Retourne un tuple : (Controller, URL_Params, Total_Middlewares)
        """
        from core.routing.controller import Controller
        method = method.upper()
        cleaned_path = "/" + path.strip("/") if path != "/" else "/"

        # 1. Analyse des routes du routeur actuel
        for route in self.routes:
            if method in route["methods"]:
                match = route["regex"].match(cleaned_path)
                if match:
                    # Fusion : Middlewares du routeur actuel + Middlewares dédiés à la route
                    total_middlewares = list(self.middlewares) + route["middlewares"]
                    return route["controller"], match.groupdict(), total_middlewares
        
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
                    
                    controller, params, child_middlewares = child.match(remaining, method)
                    if controller:
                        # Fusion en cascade : Mes middlewares + ceux de l'enfant (et des sous-routes)
                        return controller, params, self.middlewares + child_middlewares
            else:
                controller, params, child_middlewares = child.match(cleaned_path, method)
                if controller:
                    return controller, params, self.middlewares + child_middlewares

        return None, {}, []

    # ------------------------------------------------------------------ #
    # Session and Request helpers                                          #
    # ------------------------------------------------------------------ #
    def get_session(self, key: str | None = None):
        from quart import session
        try:
            if isinstance(key, str):
                return session.get(key)
            return session
        except Exception:
            return None

    def set_session(self, key: str, value) -> bool:
        from quart import session
        try:
            session[key] = value
            return True
        except Exception:
            return False

    def delete_session(self, key: str) -> bool:
        from quart import session
        try:
            session.pop(key, None)
            return True
        except Exception:
            return False

    async def abort(self, code: int, description: str = None):
        from quart import abort as quart_abort
        return quart_abort(code, description=description)

    async def make_response(self, content, status_code: int = 200, headers: dict = None):
        from quart import make_response as quart_make_response
        response = await quart_make_response(content, status_code)
        if headers:
            for key, value in headers.items():
                response.headers[key] = value
        return response

    def render_json(self, data: dict, status_code: int = 200, headers: dict = None):
        from quart import jsonify
        # quart.jsonify creates a response immediately, returning it
        # Actually jsonify is synchronous and returns a response builder in Flask, but in Quart it might need to wait or just return standard Response.
        # Quart's jsonify returns Response
        res = jsonify(data)
        res.status_code = status_code
        if headers:
            for k, v in headers.items():
                res.headers[k] = v
        return res

    def jwt_encode(self, payload: dict, expiration_days: int = 7) -> str:
        import jwt, datetime
        secret = self.app.config.SECRET_KEY if self.app else "secret"
        payload_copy = payload.copy()
        payload_copy["exp"] = datetime.datetime.utcnow() + datetime.timedelta(days=expiration_days)
        return jwt.encode(payload_copy, secret, algorithm="HS256")

    def jwt_decode(self, token: str) -> dict | None:
        import jwt
        secret = self.app.config.SECRET_KEY if self.app else "secret"
        try:
            return jwt.decode(token, secret, algorithms=["HS256"])
        except Exception:
            return None

__all__ = ["Router"]