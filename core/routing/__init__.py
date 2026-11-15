from .router import Router
from .dispatcher import Dispatcher
from .request import Request
from .response import Response
from .decorator import require_permission, require_entitlement

# Aliases de transition pour rétrocompatibilité
AdminRouter = Router
AdminDispatcher = Dispatcher

__all__ = [
    "Router",
    "Dispatcher",
    "Request",
    "Response",
    "AdminRouter",
    "AdminDispatcher",
    "require_permission",
    "require_entitlement",
]
