from __future__ import annotations
from typing import TYPE_CHECKING
from core.routing.request import Request
from core.routing.response import Response

if TYPE_CHECKING:
    from core.routing.router import Router

class Dispatcher:
    def __init__(self, router: Router):
        from core.routing.router import Router
        if not isinstance(router, Router):
            raise TypeError(f"Router : {type(router).__name__} must be an instance of Router")
        
        self.router = router
    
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
        handler, params, route_middlewares = self.router.match(path, request.method)
        if not handler:
            return await response.send_response(f"Route {path} [{request.method}] not found"), 404
        
        request.params = params

        # 3. Handle global and route-specific middlewares
        # (Router.match now returns fused middlewares)
        for middleware in route_middlewares:
            res = await middleware.execute(request, response)
            if res is not None:
                return res

        # 4. Execute handler
        try:
            # The handler can be a callable or a Controller's handler method
            if hasattr(handler, 'handler'):
                result = await handler.handler(request, response)
            else:
                result = await handler(request, response)
            return result
        except Exception as e:
            print(f"Error dispatching {path}: {e}")
            return await response.send_response(f"Internal Server Error: {e}"), 500