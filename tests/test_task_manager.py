import sys
import os
import asyncio
import unittest
from unittest.mock import MagicMock, patch

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.tasks import (
    TaskManager,
    TaskBackend,
    TaskStatus,
    TaskRegistry,
    task,
    InternalTaskBackend,
    CeleryTaskBackend,
    CustomTaskBackend,
)

class TestTaskEngineAbstraction(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # Clear registry between tests
        TaskRegistry.get_instance().clear()

    async def test_task_decorator_and_registry(self):
        """Test @task decorator registers functions in TaskRegistry."""
        @task("commerce.calculate_total")
        def calculate_total(price: float, quantity: int) -> float:
            return price * quantity

        @task("commerce.async_process")
        async def async_process(item_id: str) -> str:
            await asyncio.sleep(0.01)
            return f"processed_{item_id}"

        registry = TaskRegistry.get_instance()
        self.assertTrue(registry.has("commerce.calculate_total"))
        self.assertTrue(registry.has("commerce.async_process"))

        task_def = registry.get("commerce.calculate_total")
        self.assertIsNotNone(task_def)
        self.assertFalse(task_def.is_async)

        async_task_def = registry.get("commerce.async_process")
        self.assertTrue(async_task_def.is_async)

    async def test_internal_backend_execution(self):
        """Test InternalTaskBackend queues, executes, updates status, and returns results."""
        @task("test.add")
        async def add_numbers(a: int, b: int) -> int:
            return a + b

        manager = TaskManager(active_backend_name="internal")
        
        # Test dispatch
        task_id = await manager.dispatch("test.add", 10, 20)
        self.assertTrue(task_id.startswith("task_"))

        # Wait for worker loop to process item
        await asyncio.sleep(0.15)

        status = await manager.get_status(task_id)
        self.assertEqual(status, TaskStatus.SUCCESS)

        result = await manager.get_result(task_id)
        self.assertEqual(result, 30)

    async def test_internal_backend_failure_handling(self):
        """Test InternalTaskBackend captures exception tracebacks on task failure."""
        @task("test.failing_task")
        async def failing_task():
            raise ValueError("Something went wrong!")

        manager = TaskManager(active_backend_name="internal")
        task_id = await manager.dispatch("test.failing_task")

        await asyncio.sleep(0.15)

        status = await manager.get_status(task_id)
        self.assertEqual(status, TaskStatus.FAILED)

        result = await manager.get_result(task_id)
        self.assertIn("Something went wrong!", str(result))

    async def test_internal_backend_cancel(self):
        """Test cancelling a queued task in InternalTaskBackend."""
        @task("test.slow_task")
        async def slow_task():
            await asyncio.sleep(2.0)
            return "done"

        backend = InternalTaskBackend()
        # Manually create task without starting workers immediately
        task_id = f"task_test_cancel"
        backend._tasks[task_id] = {
            "task_id": task_id,
            "task_name": "test.slow_task",
            "status": TaskStatus.QUEUED,
            "result": None,
            "error": None
        }

        cancelled = await backend.cancel(task_id)
        self.assertTrue(cancelled)
        status = await backend.get_status(task_id)
        self.assertEqual(status, TaskStatus.CANCELLED)

    async def test_argument_serialization_validation(self):
        """Test TaskManager rejects non-JSON serializable parameters."""
        @task("test.dummy")
        def dummy_task(arg):
            pass

        manager = TaskManager(active_backend_name="internal")

        class UnserializableObject:
            pass

        with self.assertRaises(TypeError):
            await manager.dispatch("test.dummy", UnserializableObject())

    async def test_immediate_execute(self):
        """Test task_manager.execute(...) executes task inline/synchronously."""
        @task("test.inline")
        async def inline_task(x: int) -> int:
            return x * 2

        manager = TaskManager()
        res = await manager.execute("test.inline", 5)
        self.assertEqual(res, 10)

    async def test_celery_status_mapping(self):
        """Test CeleryTaskBackend status mapping without requiring a running Celery server."""
        celery_backend = CeleryTaskBackend()
        
        self.assertEqual(celery_backend.CELERY_STATUS_MAP.get("PENDING"), TaskStatus.QUEUED)
        self.assertEqual(celery_backend.CELERY_STATUS_MAP.get("STARTED"), TaskStatus.RUNNING)
        self.assertEqual(celery_backend.CELERY_STATUS_MAP.get("SUCCESS"), TaskStatus.SUCCESS)
        self.assertEqual(celery_backend.CELERY_STATUS_MAP.get("FAILURE"), TaskStatus.FAILED)
        self.assertEqual(celery_backend.CELERY_STATUS_MAP.get("REVOKED"), TaskStatus.CANCELLED)
        self.assertEqual(celery_backend.CELERY_STATUS_MAP.get("RETRY"), TaskStatus.RETRY)

    async def test_custom_backend_registration(self):
        """Test registering a custom task backend provided by a custom module."""
        class MockCustomBackend(TaskBackend):
            def __init__(self):
                self.dispatched = []

            async def dispatch(self, task_name: str, *args, **kwargs) -> str:
                t_id = f"custom_task_{len(self.dispatched)}"
                self.dispatched.append(task_name)
                return t_id

            async def get_status(self, task_id: str) -> str:
                return TaskStatus.RUNNING

            async def get_result(self, task_id: str) -> str:
                return "custom_result"

            async def cancel(self, task_id: str) -> bool:
                return True

            async def test_backend(self) -> dict:
                return {"success": True, "message": "Custom backend operational", "ping_ms": 0.5}

        custom_engine = MockCustomBackend()
        manager = TaskManager()
        manager.register_backend("my_custom_engine", custom_engine)
        manager.set_active_backend("my_custom_engine")

        t_id = await manager.dispatch("custom.action", param="value")
        self.assertEqual(t_id, "custom_task_0")
        self.assertEqual(await manager.get_status(t_id), TaskStatus.RUNNING)
        self.assertEqual(await manager.get_result(t_id), "custom_result")
        
        test_res = await manager.test_backend("my_custom_engine")
        self.assertTrue(test_res["success"])
        self.assertIn("Custom backend operational", test_res["message"])


if __name__ == "__main__":
    unittest.main()
