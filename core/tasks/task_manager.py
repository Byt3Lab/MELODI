import json
import logging
import uuid
import asyncio
from typing import Any, Optional, TYPE_CHECKING
from core.tasks.task_interface import TaskBackend
from core.tasks.status import TaskStatus
from core.tasks.registry import TaskRegistry, task
from core.tasks.backends.internal_backend import InternalTaskBackend
from core.tasks.backends.celery_backend import CeleryTaskBackend
from core.tasks.backends.taskiq_backend import TaskiqTaskBackend
from core.tasks.backends.custom_backend import CustomTaskBackend

if TYPE_CHECKING:
    from core import Application

logger = logging.getLogger("core.tasks")

ALLOWED_SERIALIZABLE_TYPES = (
    str, int, float, bool, type(None), dict, list, tuple, uuid.UUID
)

def _validate_serializable(value: Any, arg_name: str = "argument"):
    """Check if value is JSON serializable for background task boundaries."""
    if isinstance(value, (dict, list, tuple)):
        items = value.items() if isinstance(value, dict) else enumerate(value)
        for k, v in items:
            _validate_serializable(v, f"{arg_name}[{k}]")
    elif not isinstance(value, ALLOWED_SERIALIZABLE_TYPES):
        raise TypeError(
            f"Task argument '{arg_name}' of type '{type(value).__name__}' is not serializable. "
            f"Only simple types (str, int, float, bool, dict, list, UUID) are allowed."
        )

class TaskManager:
    """
    Central Manager for Task Engine Abstraction in MELODI ERP.
    Modules use TaskManager to dispatch tasks without coupling to Celery or internal queues.
    """

    def __init__(self, active_backend_name: str = "internal", app: Optional["Application"] = None, **kwargs):
        self.app = app
        self.registry = TaskRegistry.get_instance()
        self._backends: dict[str, TaskBackend] = {}
        self.active_backend_name = active_backend_name

        # Register default backends
        self.register_backend("internal", InternalTaskBackend())
        self.register_backend("taskiq", TaskiqTaskBackend())
        self.register_backend("celery", TaskiqTaskBackend())

    def register_backend(self, name: str, backend: TaskBackend):
        """Register a new task execution engine backend."""
        if not name or not isinstance(name, str):
            raise ValueError("Backend name must be a non-empty string.")
        if not isinstance(backend, TaskBackend):
            raise TypeError("Backend instance must implement TaskBackend interface.")

        self._backends[name] = backend
        logger.info(f"[TaskManager] Registered task backend '{name}' ({type(backend).__name__})")

    def get_backend(self, name: Optional[str] = None) -> TaskBackend:
        """Get backend by name, defaulting to active_backend_name."""
        target_name = name or self.active_backend_name

        if target_name not in self._backends:
            # Check if custom module backend can be dynamically wrapped
            if self.app and hasattr(self.app, "module_manager"):
                loaded_mods = getattr(self.app.module_manager, "modules", {})
                custom_mod = getattr(self.app.config, "CUSTOM_TASK_MODULE", "")
                if custom_mod and custom_mod in loaded_mods:
                    # Allow module to have registered its backend or register proxy
                    proxy = CustomTaskBackend(backend_name=target_name)
                    self.register_backend(target_name, proxy)
                    return proxy
            
            logger.warning(f"[TaskManager] Backend '{target_name}' not found. Falling back to 'internal'.")
            return self._backends.get("internal", InternalTaskBackend())

        return self._backends[target_name]

    def set_active_backend(self, name: str):
        """Set the active task execution backend name."""
        if name not in self._backends:
            # Check if target is custom name
            proxy = CustomTaskBackend(backend_name=name)
            self.register_backend(name, proxy)
        self.active_backend_name = name
        logger.info(f"[TaskManager] Active task backend changed to '{name}'")

    def reload_backend(self, name: str = "internal", **kwargs):
        """Reconfigure or re-initialize backend with updated parameters."""
        if name in ("taskiq", "celery"):
            redis_host = kwargs.get("redis_host") or getattr(self.app.config, "REDIS_HOST", "localhost") if self.app else "localhost"
            redis_port = int(kwargs.get("redis_port") or getattr(self.app.config, "REDIS_PORT", 6379)) if self.app else 6379
            redis_db = int(kwargs.get("redis_db") or getattr(self.app.config, "REDIS_DB", 0)) if self.app else 0
            redis_password = kwargs.get("redis_password") or getattr(self.app.config, "REDIS_PASSWORD", None) if self.app else None
            broker_url = kwargs.get("broker_url") or getattr(self.app.config, "TASKIQ_BROKER_URL", None) or getattr(self.app.config, "CELERY_BROKER_URL", None) if self.app else None
            result_backend = kwargs.get("result_backend") or getattr(self.app.config, "TASKIQ_RESULT_BACKEND", None) or getattr(self.app.config, "CELERY_RESULT_BACKEND", None) if self.app else None

            taskiq_backend = TaskiqTaskBackend(
                broker_url=broker_url,
                result_backend=result_backend,
                redis_host=redis_host,
                redis_port=redis_port,
                redis_db=redis_db,
                redis_password=redis_password
            )
            self.register_backend("taskiq", taskiq_backend)
            self.register_backend("celery", taskiq_backend)

        elif name == "internal":
            num_workers = int(kwargs.get("num_workers") or kwargs.get("task_internal_workers") or 2)
            queue_mode = kwargs.get("queue_mode") or kwargs.get("task_internal_queue_mode") or "auto"
            redis_host = kwargs.get("redis_host") or kwargs.get("task_internal_redis_host") or (getattr(self.app.config, "REDIS_HOST", "localhost") if self.app else "localhost")
            redis_port = int(kwargs.get("redis_port") or kwargs.get("task_internal_redis_port") or (getattr(self.app.config, "REDIS_PORT", 6379) if self.app else 6379))
            redis_password = kwargs.get("redis_password") or kwargs.get("task_internal_redis_password") or (getattr(self.app.config, "REDIS_PASSWORD", None) if self.app else None)
            redis_db = int(kwargs.get("redis_db") or kwargs.get("task_internal_redis_db") or (getattr(self.app.config, "REDIS_DB", 0) if self.app else 0))
            redis_queue_key = kwargs.get("redis_queue_key") or kwargs.get("task_internal_redis_key") or "melodi:tasks:internal_queue"

            # Cleanly shutdown previous internal backend if exists
            old_backend = self._backends.get("internal")
            if old_backend and hasattr(old_backend, "shutdown"):
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(old_backend.shutdown())
                except RuntimeError:
                    pass

            self.register_backend("internal", InternalTaskBackend(
                num_workers=num_workers,
                queue_mode=queue_mode,
                redis_host=redis_host,
                redis_port=redis_port,
                redis_password=redis_password,
                redis_db=redis_db,
                redis_queue_key=redis_queue_key
            ))

        self.set_active_backend(name)

    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        """
        Dispatch a registered task for asynchronous execution.
        Returns standardized task_id.
        """
        # Validate task parameters serialization
        for i, arg in enumerate(args):
            _validate_serializable(arg, f"arg_{i}")
        for k, v in kwargs.items():
            _validate_serializable(v, f"kwarg_{k}")

        backend = self.get_backend()
        return await backend.dispatch(task_name, *args, **kwargs)

    async def get_status(self, task_id: str) -> str:
        """Query task execution status."""
        backend = self.get_backend()
        return await backend.get_status(task_id)

    async def get_result(self, task_id: str) -> Any:
        """Retrieve task result or error payload."""
        backend = self.get_backend()
        return await backend.get_result(task_id)

    async def cancel(self, task_id: str) -> bool:
        """Cancel queued task."""
        backend = self.get_backend()
        return await backend.cancel(task_id)

    async def execute(self, task_name: str, *args, **kwargs) -> Any:
        """
        Execute task immediately in-process (synchronous/inline call).
        Does not dispatch to background worker queue.
        """
        task_def = self.registry.get(task_name)
        if not task_def:
            raise KeyError(f"Task '{task_name}' is not registered in TaskRegistry.")

        if task_def.is_async:
            return await task_def.func(*args, **kwargs)
        else:
            return await asyncio.to_thread(task_def.func, *args, **kwargs)

    async def test_backend(self, name: Optional[str] = None, **kwargs) -> dict:
        """Diagnostic health check for specified or active backend."""
        target_name = name or self.active_backend_name
        
        if kwargs and target_name in ("taskiq", "celery"):
            redis_host = kwargs.get("redis_host", "localhost")
            redis_port = int(kwargs.get("redis_port", 6379))
            redis_db = int(kwargs.get("redis_db", 0))
            redis_password = kwargs.get("redis_password") or None
            broker_url = kwargs.get("broker_url") or kwargs.get("taskiq_broker_url") or kwargs.get("celery_broker_url") or None
            test_backend = TaskiqTaskBackend(
                broker_url=broker_url,
                redis_host=redis_host,
                redis_port=redis_port,
                redis_db=redis_db,
                redis_password=redis_password
            )
            return await test_backend.test_backend()

        if kwargs and target_name == "internal":
            test_backend = InternalTaskBackend(
                num_workers=int(kwargs.get("num_workers", 2)),
                queue_mode=kwargs.get("queue_mode", "auto"),
                redis_host=kwargs.get("redis_host", "localhost"),
                redis_port=int(kwargs.get("redis_port", 6379)),
                redis_password=kwargs.get("redis_password") or None,
                redis_db=int(kwargs.get("redis_db", 0)),
                redis_queue_key=kwargs.get("redis_queue_key", "melodi:tasks:internal_queue")
            )
            res = await test_backend.test_backend()
            await test_backend.shutdown()
            return res

        backend = self.get_backend(target_name)
        return await backend.test_backend()
