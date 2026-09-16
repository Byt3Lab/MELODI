import time
from typing import Any, Optional
from core.tasks.task_interface import TaskBackend
from core.tasks.status import TaskStatus

class CustomTaskBackend(TaskBackend):
    """
    Proxy task backend that delegates to a custom task backend registered by an external module.
    """

    def __init__(self, target_backend: Optional[TaskBackend] = None, backend_name: str = "custom"):
        self.target_backend = target_backend
        self.backend_name = backend_name

    def set_backend(self, backend: TaskBackend):
        if not isinstance(backend, TaskBackend):
            raise TypeError("Target backend must implement TaskBackend interface.")
        self.target_backend = backend

    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        if not self.target_backend:
            raise RuntimeError(f"No custom TaskBackend implementation registered for '{self.backend_name}'.")
        return await self.target_backend.dispatch(task_name, *args, **kwargs)

    async def get_status(self, task_id: str) -> str:
        if not self.target_backend:
            return TaskStatus.FAILED
        return await self.target_backend.get_status(task_id)

    async def get_result(self, task_id: str) -> Any:
        if not self.target_backend:
            return None
        return await self.target_backend.get_result(task_id)

    async def cancel(self, task_id: str) -> bool:
        if not self.target_backend:
            return False
        return await self.target_backend.cancel(task_id)

    async def test_backend(self) -> dict:
        start = time.perf_counter()
        if not self.target_backend:
            return {
                "success": False,
                "message": f"Aucun backend personnalisé enregistré pour '{self.backend_name}'.",
                "ping_ms": 0
            }
        try:
            res = await self.target_backend.test_backend()
            return res
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "message": f"Erreur lors du test du backend personnalisé '{self.backend_name}' : {str(exc)}",
                "ping_ms": elapsed_ms
            }
