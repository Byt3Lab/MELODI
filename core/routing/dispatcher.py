from __future__ import annotations
from typing import TYPE_CHECKING
from core.routing.request import Request
from core.routing.response import Response

if TYPE_CHECKING:
    from core.routing.router import Router
    from core import Application

class Dispatcher:
    def __init__(self, app:Application, router: Router, type_dispatcher:str = "web"):
        from core.application import Application
        if not isinstance(app, Application):
            raise TypeError(f"Application : {type(app).__name__} must be an instance of Application")
        from core.routing.router import Router
        if not isinstance(router, Router):
            raise TypeError(f"Router : {type(router).__name__} must be an instance of Router")
        
        self.app = app
        self.router = router
        self.type_dispatcher = type_dispatcher

        self.router.app = self.app
    
    async def dispatch(self, path: str, request: Request, response: Response):
        if not isinstance(request, Request):
            raise TypeError(f"Request : {type(request).__name__} must be an instance of Request")
        if not isinstance(response, Response):
            raise TypeError(f"Response : {type(response).__name__} must be an instance of Response")
        
        # Ensure path starts with /
        if not path.startswith("/"):
            path = "/" + path

        # 1. Initialize request data from Quart's context
        await request.init_set()

        # 2. Match route
        controller, params, route_middlewares, options, matched_module = self.router.match(path, request.method)
        if not controller:
            if self.type_dispatcher == "web":
                return await self.app.render_404_page(request, response)
            elif self.type_dispatcher in ("api", "api_admin"):
                return response.send_json({"error": f"Le endpoint api '{request.method} {path}' n'existe pas."}), 404
            else:
                raise ValueError(f"Type d'administration invalide : {self.type_dispatcher}")
        
        request.params = params
        request.options = options
        
        request.app = self.app
        request.module = getattr(controller, 'module', None) or matched_module or self.router.module

        response.set_module(getattr(controller, 'module', None) or matched_module or self.router.module)

        # 3. Handle global and route-specific middlewares
        # (Router.match now returns fused middlewares)
        for middleware in route_middlewares:
            if not callable(middleware):
                raise TypeError(f"Middleware : {type(middleware).__name__} must be an instance of Middleware")
           
            res = await middleware(request, response)
            
            if res is not None:
                return res

        # 4. Execute handler
        try:
            if hasattr(controller, 'handler'):
                result = await controller.handler(request, response)
            else:
                result = await controller(request, response)
            if result is not None:
                return result
            return await response.send_response("Error"), 500
        except Exception as e:
            from core.error_tracking import MelodiError, ErrorSource

            if isinstance(e, MelodiError) and not e.reportable:
                status = int(getattr(e, "http_status", 400) or 400)
                user_msg = e.user_message or str(e)
                if self.type_dispatcher in ("api", "api_admin"):
                    return response.send_json({"error": user_msg, "code": e.code}), status
                return await response.send_response(user_msg), status

            import traceback
            traceback.print_exc()
            print(f"Error dispatching {path}: {e}")

            error_id = None
            tracker = getattr(self.app, "error_tracker", None)
            if tracker is not None:
                try:
                    source = ErrorSource.API.value if self.type_dispatcher in ("api", "api_admin") else ErrorSource.HTTP.value
                    error_id = await tracker.capture_exception(
                        e,
                        source=source,
                        request=request,
                        context={"dispatcher": self.type_dispatcher},
                    )
                except Exception:
                    error_id = None

            if error_id and hasattr(response, "set_header"):
                try:
                    response.set_header("X-Error-Id", error_id)
                except Exception:
                    pass

            is_prod = getattr(getattr(self.app, "config", None), "ENV", "dev") == "prod"
            err_msg = "Internal Server Error" if is_prod else f"Internal Server Error: {e}"
            status = int(getattr(e, "http_status", 500) or 500) if isinstance(e, MelodiError) else 500
            if self.type_dispatcher in ("api", "api_admin"):
                payload = {"error": err_msg}
                if error_id:
                    payload["error_id"] = error_id
                if isinstance(e, MelodiError):
                    payload["code"] = e.code
                return response.send_json(payload), status
            if error_id:
                return await response.send_response(f"{err_msg} (Réf: {error_id})"), status
            return await response.send_response(err_msg), status