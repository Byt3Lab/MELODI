from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from core.routing.request import Request
from core.routing.response import Response

if TYPE_CHECKING:
    from core.routing.router import Router
    from core.routing.admin_router import AdminRouter

class Controller(ABC):
    """Base controller. Abstract — must implement handler()."""
    def __init__(self, router: Router|AdminRouter|None=None):
        self.router = router
        self.module = router.module if router else None
        self.app = self.module.app if self.module else None
        
    @abstractmethod
    async def handler(self, request: Request, response: Response) -> Response | None:
        pass
