from core.adapters.quart_adapter import QuartAdapter
from functools import wraps
import inspect
from core.routing.dispatcher import Dispatcher
from core.routing.admin_dispatcher import AdminDispatcher
from core.routing.request import Request
from core.routing.response import Response

class Server(QuartAdapter):
    def __init__(self):
        super().__init__()
        self.admin_dispatcher:AdminDispatcher = None
        self.public_dispatcher:Dispatcher = None
        self.api_dispatcher:AdminDispatcher = None

        @self.app.route('/admin', defaults={'path': ''}, methods=['GET', 'POST', 'PUT', 'DELETE'])
        @self.app.route('/admin/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
        async def admin_dispacher(path):
            if self.admin_dispatcher is None:
                return "Dispatcher not initialized", 500
            
            request = Request()
            response = Response()
            return await self.admin_dispatcher.dispatch(path, request, response)

        @self.app.route('/api', defaults={'path': ''}, methods=['GET', 'POST', 'PUT', 'DELETE'])
        @self.app.route('/api/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
        async def api_dispacher(path):
            if self.api_dispatcher is None:
                return "Dispatcher not initialized", 500
            
            request = Request()
            response = Response()
            return await self.api_dispatcher.dispatch(path, request, response)

        @self.app.route('/', defaults={'path': ''}, methods=['GET', 'POST', 'PUT', 'DELETE'])
        @self.app.route('/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
        async def public_dispatcher(path):
            if self.public_dispatcher is None:
                return "Dispatcher not initialized", 500
            
            request = Request()
            response = Response()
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
                    if inspect.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    return func(*args, **kwargs)

                return wrapper

            return decorator

        # called directly with a function
        func = f

        @self.app.context_processor
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if inspect.iscoroutinefunction(func):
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
                    if inspect.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    return func(*args, **kwargs)

                return wrapper

            return decorator

        func = f

        @self.app.before_serving
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if inspect.iscoroutinefunction(func):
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