import functools
import inspect
from typing import Callable, Any, Optional

class TaskDefinition:
    """Encapsulates a registered MELODI task declaration."""
    def __init__(self, name: str, func: Callable, module: Optional[str] = None):
        self.name = name
        self.func = func
        self.module = module or getattr(func, "__module__", "unknown")
        self.is_async = inspect.iscoroutinefunction(func)

    def __call__(self, *args, **kwargs):
        return self.func(*args, **kwargs)


class TaskRegistry:
    """Registry holding all declared MELODI task definitions."""
    _instance: Optional["TaskRegistry"] = None

    def __init__(self):
        self._tasks: dict[str, TaskDefinition] = {}

    @classmethod
    def get_instance(cls) -> "TaskRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, name: str, func: Callable, module: Optional[str] = None) -> TaskDefinition:
        """Register a function under a task name."""
        if not name or not isinstance(name, str):
            raise ValueError("Task name must be a non-empty string.")
        
        task_def = TaskDefinition(name=name, func=func, module=module)
        self._tasks[name] = task_def
        return task_def

    def get(self, name: str) -> Optional[TaskDefinition]:
        return self._tasks.get(name)

    def has(self, name: str) -> bool:
        return name in self._tasks

    def list_tasks(self) -> dict[str, dict[str, Any]]:
        return {
            name: {
                "name": name,
                "module": task_def.module,
                "is_async": task_def.is_async,
                "func_name": task_def.func.__name__
            }
            for name, task_def in self._tasks.items()
        }

    def clear(self):
        self._tasks.clear()


def task(name: str, module: Optional[str] = None):
    """
    Decorator to register a function as a MELODI task.
    
    Usage:
        @task("commerce.generate_invoice_pdf")
        async def generate_invoice_pdf(invoice_id: str):
            ...
    """
    def decorator(func: Callable):
        registry = TaskRegistry.get_instance()
        task_def = registry.register(name, func, module=module)
        
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)
        
        wrapper.__task_def__ = task_def
        return wrapper
    return decorator
