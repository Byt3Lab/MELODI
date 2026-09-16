from abc import ABC, abstractmethod
from typing import Any, Optional

class TaskBackend(ABC):
    """
    Abstract base class for MELODI Task Backends.
    All task engine drivers (Internal, Celery, Custom) must implement this interface.
    """

    @abstractmethod
    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        """
        Dispatch a registered task for background execution.
        Must return a standardized task_id string.
        """
        pass

    @abstractmethod
    async def get_status(self, task_id: str) -> str:
        """
        Query the execution status of a task by its task_id.
        Must return one of TaskStatus values (QUEUED, RUNNING, SUCCESS, FAILED, CANCELLED, RETRY).
        """
        pass

    @abstractmethod
    async def get_result(self, task_id: str) -> Any:
        """
        Get the return value or failure detail of a completed task.
        """
        pass

    @abstractmethod
    async def cancel(self, task_id: str) -> bool:
        """
        Attempt to cancel a queued or running task.
        Returns True if successfully cancelled, False otherwise.
        """
        pass

    @abstractmethod
    async def test_backend(self) -> dict:
        """
        Conduct a health / ping diagnostic test on the backend engine.
        Returns dict with keys: success (bool), message (str), ping_ms (float).
        """
        pass
