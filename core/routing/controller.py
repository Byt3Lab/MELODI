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
    def __init__(self):
        self.router: Router|AdminRouter|None = None
        self.module:Module|None = None
        self.app:Application|None = None
    def set_router(self, router: Router|AdminRouter):
        print("Controller.module=", router.module)
        self.router = router
        self.module = router.module
        # self.app = router.app

    @abstractmethod
    async def handler(self, request: Request, response: Response) -> Response | None:
        pass
