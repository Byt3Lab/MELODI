from core.routing.request import Request
from core.routing.response import Response
from core.routing.admin_router import AdminRouter

class AdminDispatcher:
    def __init__(self, admin_router: AdminRouter | None = None, type_dispatcher:str = "web"):
        if admin_router and not isinstance(admin_router, AdminRouter):
            raise TypeError("AdminDispatcher requiert une instance de AdminRouter")
        self.admin_router = admin_router
        self.type_dispatcher = type_dispatcher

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

        controller, middlewares, options = self.admin_router.match(path, method)

        request.options = options
        response.set_module(self.admin_router.module)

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
                middleware_res = await middleware.execute(request, response)
                if isinstance(middleware_res, Response):
                    return middleware_res

            # 3. Exécution du contrôleur d'administration final
            controller_res = await controller.handler(request, response)
            
            if controller_res:
                return controller_res
                
            return await response.send_response("Error"), 500

        except Exception as e:
            # Isolation des erreurs d'administration pour préserver le reste de l'application
            return await response.send_response({"error": f"[Admin Error] Erreur critique d'administration : {str(e)}"}), 500

__all__ = ["AdminDispatcher"]