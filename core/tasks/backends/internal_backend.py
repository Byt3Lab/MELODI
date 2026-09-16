import asyncio
import time
import uuid
import traceback
from typing import Any, Optional
from core.tasks.task_interface import TaskBackend
from core.tasks.status import TaskStatus
from core.tasks.registry import TaskRegistry

class InternalTaskBackend(TaskBackend):
    """
    Internal task execution engine for MELODI ERP.
    Uses native asyncio.Queue and asynchronous background worker coroutines.
    Requires no external dependencies (No Redis, No Celery needed).
    """

    def __init__(self, num_workers: int = 2):
        self.num_workers = num_workers
        self._queue: Optional[asyncio.Queue] = None
        self._tasks: dict[str, dict[str, Any]] = {}
        self._workers: list[asyncio.Task] = []
        self._running = False

    def _ensure_initialized(self):
        """Ensure queue and worker loop are initialized on current event loop."""
        if self._queue is None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None

            if loop and loop.is_running():
                self._queue = asyncio.Queue()
                self._start_workers()

    def _start_workers(self):
        if self._running:
            return
        self._running = True
        for i in range(self.num_workers):
            worker_task = asyncio.create_task(self._worker_loop(i))
            self._workers.append(worker_task)

    async def _worker_loop(self, worker_id: int):
        while self._running:
            try:
                if self._queue is None:
                    await asyncio.sleep(0.1)
                    continue

                item = await self._queue.get()
                if item is None:  # Shutdown sentinel
                    self._queue.task_done()
                    break

                task_id, task_name, args, kwargs = item
                task_data = self._tasks.get(task_id)

                if not task_data or task_data["status"] == TaskStatus.CANCELLED:
                    self._queue.task_done()
                    continue

                # Mark as running
                task_data["status"] = TaskStatus.RUNNING
                task_data["started_at"] = time.time()

                registry = TaskRegistry.get_instance()
                task_def = registry.get(task_name)

                if not task_def:
                    task_data["status"] = TaskStatus.FAILED
                    task_data["error"] = f"Task '{task_name}' is not registered in TaskRegistry."
                    task_data["finished_at"] = time.time()
                    self._queue.task_done()
                    continue

                try:
                    if task_def.is_async:
                        result = await task_def.func(*args, **kwargs)
                    else:
                        result = await asyncio.to_thread(task_def.func, *args, **kwargs)

                    task_data["status"] = TaskStatus.SUCCESS
                    task_data["result"] = result
                except Exception as exc:
                    task_data["status"] = TaskStatus.FAILED
                    task_data["error"] = str(exc)
                    task_data["traceback"] = traceback.format_exc()
                finally:
                    task_data["finished_at"] = time.time()
                    self._queue.task_done()

            except asyncio.CancelledError:
                break
            except Exception as e:
                await asyncio.sleep(0.1)

    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        self._ensure_initialized()
        
        task_id = f"task_{uuid.uuid4().hex}"
        self._tasks[task_id] = {
            "task_id": task_id,
            "task_name": task_name,
            "args": args,
            "kwargs": kwargs,
            "status": TaskStatus.QUEUED,
            "result": None,
            "error": None,
            "created_at": time.time(),
            "started_at": None,
            "finished_at": None
        }

        if self._queue is not None:
            await self._queue.put((task_id, task_name, args, kwargs))
        else:
            # Fallback if loop is not running yet
            loop = asyncio.get_running_loop()
            if self._queue is None:
                self._queue = asyncio.Queue()
                self._start_workers()
            await self._queue.put((task_id, task_name, args, kwargs))

        return task_id

    async def get_status(self, task_id: str) -> str:
        task_data = self._tasks.get(task_id)
        if not task_data:
            return TaskStatus.FAILED
        return task_data["status"]

    async def get_result(self, task_id: str) -> Any:
        task_data = self._tasks.get(task_id)
        if not task_data:
            return None
        if task_data["status"] == TaskStatus.FAILED:
            return task_data.get("error")
        return task_data.get("result")

    async def cancel(self, task_id: str) -> bool:
        task_data = self._tasks.get(task_id)
        if not task_data:
            return False
        if task_data["status"] == TaskStatus.QUEUED:
            task_data["status"] = TaskStatus.CANCELLED
            task_data["finished_at"] = time.time()
            return True
        return False

    async def shutdown(self):
        self._running = False
        if self._queue:
            for _ in self._workers:
                await self._queue.put(None)
            for w in self._workers:
                w.cancel()
            self._workers.clear()

    async def test_backend(self) -> dict:
        start = time.perf_counter()
        try:
            self._ensure_initialized()
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": True,
                "message": "Internal asyncio task engine is active and operational.",
                "ping_ms": elapsed_ms,
                "active_workers": len(self._workers),
                "queued_count": self._queue.qsize() if self._queue else 0
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "message": f"Internal task engine failure: {str(exc)}",
                "ping_ms": elapsed_ms
            }
