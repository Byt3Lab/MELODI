from core.adapters.quart_adapter import QuartAdapter
from functools import wraps
from core.routing.dispatcher import Dispatcher
from core.routing.admin_dispatcher import AdminDispatcher
from core.routing.request import Request
from core.routing.response import Response
from core.utils import is_async_function

class Server(QuartAdapter):
    def __init__(self):
        super().__init__()
        self.admin_dispatcher:AdminDispatcher = None
        self.public_dispatcher:Dispatcher = None
        self.api_dispatcher:Dispatcher = None
        self.api_admin_dispatcher:AdminDispatcher = None
        methods = ['GET', 'POST', 'PUT', 'DELETE']
        
        @self.app.route('/', defaults={'path': ''}, methods=methods)
        @self.app.route('/<path:path>', methods=methods)
        async def dispatcher(path):
            request = Request()
            response = Response()
            original_path = path
            request.original_path = original_path
            
            if (path.startswith("api/") or path == "api") and self.api_dispatcher is not None:
                request.type_request = "api"
                api_path = path[4:] if path.startswith("api/") else ""
                if (api_path.startswith("admin/") or api_path == "admin") and self.api_admin_dispatcher is not None:
                    admin_path = api_path[5:] if api_path.startswith("admin/") else ""
                    return await self.api_admin_dispatcher.dispatch(admin_path, request, response)
                return await self.api_dispatcher.dispatch(api_path, request, response)
            
            request.type_request = "web"

            if (path.startswith("admin/") or path == "admin") and self.admin_dispatcher is not None:
                admin_path = path[5:] if path.startswith("admin/") else ""
                return await self.admin_dispatcher.dispatch(admin_path, request, response)
                
            if self.public_dispatcher is None:
                return response.redirect("/admin")
       
            return await self.public_dispatcher.dispatch(path, request, response)
    
    def set_dispatcher(self, dispatcher: Dispatcher | AdminDispatcher, target:str):
        if not isinstance(dispatcher, (Dispatcher, AdminDispatcher)):
            raise TypeError(f"Dispatcher must be an instance of Dispatcher or AdminDispatcher, got {type(dispatcher).__name__}")
        match target:
            case "public":
                self.public_dispatcher = dispatcher
            case "admin":
                self.admin_dispatcher = dispatcher
            case "api":
                self.api_dispatcher = dispatcher
            case "api_admin":
                self.api_admin_dispatcher = dispatcher

    def context_processor(self, f=None):
        """Register a context processor. Can be used as a decorator or called
        directly with a function: `@server.context_processor` or
        `server.context_processor(func)`.
        """
        if f is None:
            def decorator(func):
                @self.app.context_processor
                @wraps(func)
                async def wrapper(*args, **kwargs):
                    if is_async_function(func):
                        return await func(*args, **kwargs)
                    return func(*args, **kwargs)

                return wrapper

            return decorator

        # called directly with a function
        func = f

        @self.app.context_processor
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if is_async_function(func):
                return await func(*args, **kwargs)
            return func(*args, **kwargs)

        return wrapper

    def set_secret_key(self, secret_key: str):
        self.app.secret_key = secret_key

    def before_serving(self, f=None):
        """Register a before_serving function. Can be used as a decorator or
        called directly with a coroutine: `@server.before_serving` or
        `server.before_serving(coro)`.
        """
        if f is None:
            def decorator(func):
                @self.app.before_serving
                @wraps(func)
                async def wrapper(*args, **kwargs):
                    if is_async_function(func):
                        return await func(*args, **kwargs)
                    return func(*args, **kwargs)

                return wrapper

            return decorator

        func = f

        @self.app.before_serving
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if is_async_function(func):
                return await func(*args, **kwargs)
            return func(*args, **kwargs)

        return wrapper

    def after_serving(self, f=None):
        """Register an after_serving function. Can be used as a decorator or
        called directly with a coroutine: `@server.after_serving` or
        `server.after_serving(coro)`.
        """
        if f is None:
            def decorator(func):
                @self.app.after_serving
                @wraps(func)
                async def wrapper(*args, **kwargs):
                    if is_async_function(func):
                        return await func(*args, **kwargs)
                    return func(*args, **kwargs)

                return wrapper

            return decorator

        func = f

        @self.app.after_serving
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if is_async_function(func):
                return await func(*args, **kwargs)
            return func(*args, **kwargs)

        return wrapper

    def run(self, host: str, port: int, debug: bool = False):
        self.app.run(host=host, port=port, debug=debug)

    def get_server(self):
        return self.app

    def get_app(self):
        return self.app

__all__ = [
    "Server"
]