from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from core.routing.request import Request
from core.routing.response import Response

if TYPE_CHECKING:
    from core.routing.router import Router
    from core.routing.router import Router

class Controller(ABC):
    """Base controller. Abstract — must implement handler()."""
    def __init__(self, router: Router):
        self.router = router
        self.module = router.module
        self.app = self.module.app if self.module else None
        
    @abstractmethod
    async def handler(self, request: Request, response: Response) -> Response | None:
        pass
