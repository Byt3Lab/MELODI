from core.adapters.quart_adapter import QuartAdapter
from functools import wraps
import inspect


class Server(QuartAdapter):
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

__all__ = [
    "Server"
]