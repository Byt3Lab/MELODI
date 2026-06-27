from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from core.routing.request import Request
from core.routing.response import Response

if TYPE_CHECKING:
    from core.routing.router import Router
    from core.routing.admin_router import AdminRouter
    from core.module.module import Module
    from core import Application

class Controller(ABC):
    """Base controller. Abstract — must implement handler()."""
    def __init__(self, router:Router|AdminRouter|None = None):
        self.router = router
        self.module:Module|None = getattr(router, 'module', None)
        self.app:Application|None = getattr(router, 'app', None)

    @abstractmethod
    async def handler(self, request: Request, response: Response) -> Response | None:
        pass
