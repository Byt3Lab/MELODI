from __future__ import annotations
from typing import TYPE_CHECKING

from core.routing import Request
from core.routing import Response
from core.routing import AdminRouter

if TYPE_CHECKING:
    from core.routing import Router
    from core import Application

class AdminDispatcher:
    def __init__(self, app:Application, admin_router: AdminRouter | None = None, type_dispatcher:str = "web"):
        from core.application import Application

        if not isinstance(app, Application):
            raise TypeError(f"Application : {type(app).__name__} must be an instance of Application")
        if admin_router and not isinstance(admin_router, AdminRouter):
            raise TypeError("AdminDispatcher requiert une instance de AdminRouter")
        self.app = app
        self.admin_router = admin_router
        self.type_dispatcher = type_dispatcher

        self.admin_router.app = self.app

    async def dispatch(self, path: str, request: Request, response: Response) -> Response:
        """
        Orchestre les requêtes de l'espace d'administration statique de MELODI.
        """
        if not isinstance(request, Request):
            raise TypeError(f"Request invalide, reçu : {type(request).__name__}")
        if not isinstance(response, Response):
            raise TypeError(f"Response invalide, reçu : {type(response).__name__}")

        await request.init_set()

        method = request.method

        if not self.admin_router:
            return await response.send_response("Admin router not initialized"), 500

        controller, middlewares, options, matched_module = self.admin_router.match(path, method)

        request.options = options
        request.app = self.app
        request.module = getattr(controller, 'module', None) or matched_module or self.admin_router.module
        response.set_module(getattr(controller, 'module', None) or matched_module or self.admin_router.module)

        if not controller:
            if self.type_dispatcher == "web":
                return await response.send_response(f"La page d'administration '{method} {path}' n'existe pas."), 404
            elif self.type_dispatcher == "api":
                return response.send_json({"error": f"Le endpoint api '{method} {path}' n'existe pas."}), 404
            else:
                raise ValueError(f"Type d'administration invalide : {self.type_dispatcher}")
        
        try:
            # 2. Exécution séquentielle de la pile de Middlewares (ex: AuthAdmin, VerifLicence)
            for middleware in middlewares:
                if not callable(middleware):
                    raise TypeError(f"Middleware : {type(middleware).__name__} must be an instance of Middleware")
                
                middleware_res = await middleware(request, response)
                if middleware_res is not None:
                    return middleware_res

            # 3. Exécution du contrôleur d'administration final
            if not callable(controller):
                raise TypeError(f"Controller : {type(controller).__name__} must be a callable")
            controller_res = await controller(request, response)
            if controller_res:
                return controller_res
            return await response.send_response("Error"), 500
        except Exception as e:
            import traceback
            traceback.print_exc()
            # Isolation des erreurs d'administration pour préserver le reste de l'application
            print(f"Error dispatching {path}: {e}")
            if self.type_dispatcher == "api":
                return await response.send_json({"error":f"[Admin Error] Erreur critique d'administration: {e}"}), 500
            return await response.send_response({"error": f"[Admin Error] Erreur critique d'administration : {str(e)}"}), 500
__all__ = ["AdminDispatcher"]