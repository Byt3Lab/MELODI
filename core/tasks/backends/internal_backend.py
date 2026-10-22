import asyncio
import json
import logging
import time
import uuid
import traceback
from typing import Any, Optional
from core.tasks.task_interface import TaskBackend
from core.tasks.status import TaskStatus
from core.tasks.registry import TaskRegistry

logger = logging.getLogger("core.tasks.internal")


class InternalTaskBackend(TaskBackend):
    """
    Internal task execution engine for MELODI ERP.
    Executes worker coroutines directly inside the MELODI application process.
    Supports:
      - Redis Queue (RPUSH / BLPOP) for persistence and multi-instance queue sharing.
      - Graceful auto-fallback to local in-memory asyncio.Queue if Redis is unavailable or unconfigured.
      - Pure in-memory mode for zero-dependency local execution.
    """

    def __init__(
        self,
        num_workers: int = 2,
        queue_mode: str = "auto",
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_password: Optional[str] = None,
        redis_db: int = 0,
        redis_queue_key: str = "melodi:tasks:internal_queue",
        redis_client: Optional[Any] = None
    ):
        self.num_workers = max(1, int(num_workers))
        self.queue_mode = (queue_mode or "auto").lower()  # "auto", "memory", "redis"
        self.redis_host = redis_host or "localhost"
        self.redis_port = int(redis_port) if str(redis_port).isdigit() else 6379
        self.redis_password = redis_password or None
        self.redis_db = int(redis_db) if str(redis_db).isdigit() else 0
        self.redis_queue_key = redis_queue_key or "melodi:tasks:internal_queue"

        self._redis_client = redis_client
        self._redis_available = False
        self._active_queue_type = "memory"  # "redis" or "memory"
        self._last_redis_check = 0.0

        self._queue: Optional[asyncio.Queue] = None
        self._tasks: dict[str, dict[str, Any]] = {}
        self._workers: list[asyncio.Task] = []
        self._running = False
        try:
            loop = asyncio.get_running_loop()
            self._init_lock = asyncio.Lock() if loop.is_running() else None
        except RuntimeError:
            self._init_lock = None

    async def _init_redis(self) -> bool:
        """Attempt to verify or establish connection to Redis."""
        if self.queue_mode == "memory":
            self._redis_available = False
            self._active_queue_type = "memory"
            return False

        if self._redis_client is not None:
            try:
                await self._redis_client.ping()
                self._redis_available = True
                self._active_queue_type = "redis"
                return True
            except Exception as e:
                logger.warning(f"[InternalTaskBackend] Injected Redis ping failed: {e}")
                self._redis_available = False
                self._active_queue_type = "memory" if self.queue_mode == "auto" else "redis"
                return False

        try:
            import redis.asyncio as aioredis
            client = aioredis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                password=self.redis_password,
                db=self.redis_db,
                socket_connect_timeout=1.0,
                decode_responses=True
            )
            await client.ping()
            self._redis_client = client
            self._redis_available = True
            self._active_queue_type = "redis"
            logger.info(f"[InternalTaskBackend] Connected to Redis queue at {self.redis_host}:{self.redis_port}")
            return True
        except Exception as exc:
            logger.debug(f"[InternalTaskBackend] Redis not reachable ({exc}). Mode: {self.queue_mode}")
            self._redis_available = False
            if self.queue_mode == "auto":
                self._active_queue_type = "memory"
            else:
                self._active_queue_type = "redis"  # strict redis mode requested
            return False

    async def _ensure_initialized_async(self):
        """Ensure queue, Redis connection, and worker tasks are running."""
        if self._queue is None:
            self._queue = asyncio.Queue()

        if self._init_lock is None:
            self._init_lock = asyncio.Lock()

        async with self._init_lock:
            # Check Redis connection if not yet established or periodic check
            now = time.time()
            if not self._redis_available and (now - self._last_redis_check > 5.0):
                self._last_redis_check = now
                await self._init_redis()

            if not self._running:
                self._start_workers()

    def _ensure_initialized(self):
        """Synchronous initialization helper for queue and workers."""
        if self._queue is None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None

            if loop and loop.is_running():
                self._queue = asyncio.Queue()
                if not self._running:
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
            task_id = None
            task_name = None
            args = []
            kwargs = {}

            try:
                # 1. Try to fetch from Redis if Redis queue is active
                if self._active_queue_type == "redis" and self._redis_client and self._redis_available:
                    try:
                        res = await self._redis_client.blpop([self.redis_queue_key], timeout=1.0)
                        if res is not None:
                            _, raw_payload = res
                            item_dict = json.loads(raw_payload)
                            task_id = item_dict.get("task_id")
                            task_name = item_dict.get("task_name")
                            args = item_dict.get("args", [])
                            kwargs = item_dict.get("kwargs", {})
                    except Exception as redis_err:
                        logger.warning(f"[InternalTaskBackend] Redis pop error: {redis_err}")
                        if self.queue_mode == "auto":
                            self._redis_available = False
                            self._active_queue_type = "memory"
                            logger.info("[InternalTaskBackend] Fallback to memory queue activated.")
                        await asyncio.sleep(0.5)
                        continue

                # 2. If no item from Redis, check in-memory queue
                if not task_id:
                    if self._queue is not None:
                        try:
                            item = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                            if item is None:  # Sentinel shutdown
                                self._queue.task_done()
                                break
                            task_id, task_name, args, kwargs = item
                        except asyncio.TimeoutError:
                            # Periodic retry to check if Redis came back online in auto mode
                            now = time.time()
                            if self.queue_mode == "auto" and not self._redis_available and (now - self._last_redis_check > 10.0):
                                self._last_redis_check = now
                                await self._init_redis()
                            continue
                    else:
                        await asyncio.sleep(0.2)
                        continue

                if not task_id:
                    continue

                # 3. Retrieve or build task metadata
                task_data = self._tasks.get(task_id)
                if not task_data:
                    task_data = {
                        "task_id": task_id,
                        "task_name": task_name,
                        "args": args,
                        "kwargs": kwargs,
                        "status": TaskStatus.RUNNING,
                        "result": None,
                        "error": None,
                        "created_at": time.time(),
                        "started_at": time.time(),
                        "finished_at": None
                    }
                    self._tasks[task_id] = task_data

                if task_data.get("status") == TaskStatus.CANCELLED:
                    if self._queue and not self._queue.empty():
                        try:
                            self._queue.task_done()
                        except ValueError:
                            pass
                    continue

                # 4. Mark task as running
                task_data["status"] = TaskStatus.RUNNING
                task_data["started_at"] = time.time()
                await self._persist_task_state(task_id, task_data)

                # 5. Execute task
                registry = TaskRegistry.get_instance()
                task_def = registry.get(task_name)

                if not task_def:
                    task_data["status"] = TaskStatus.FAILED
                    task_data["error"] = f"Task '{task_name}' is not registered in TaskRegistry."
                    task_data["finished_at"] = time.time()
                    await self._persist_task_state(task_id, task_data)
                    if self._queue:
                        try:
                            self._queue.task_done()
                        except ValueError:
                            pass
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
                    await self._persist_task_state(task_id, task_data)
                    if self._queue:
                        try:
                            self._queue.task_done()
                        except ValueError:
                            pass

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[InternalTaskBackend] Unexpected error in worker loop {worker_id}: {e}")
                await asyncio.sleep(0.2)

    async def _persist_task_state(self, task_id: str, task_data: dict[str, Any]):
        """Persist task status and results in Redis hash if available."""
        if not (self._redis_client and self._redis_available):
            return

        try:
            res_val = task_data.get("result")
            res_str = ""
            if res_val is not None:
                try:
                    res_str = json.dumps(res_val)
                except Exception:
                    res_str = str(res_val)

            mapping = {
                "task_id": task_id,
                "task_name": str(task_data.get("task_name") or ""),
                "status": str(task_data.get("status") or ""),
                "result": res_str,
                "error": str(task_data.get("error") or ""),
                "started_at": str(task_data.get("started_at") or ""),
                "finished_at": str(task_data.get("finished_at") or "")
            }
            redis_data_key = f"{self.redis_queue_key}:data:{task_id}"
            await self._redis_client.hset(redis_data_key, mapping=mapping)
            await self._redis_client.expire(redis_data_key, 86400)  # 24h retention
        except Exception as err:
            logger.debug(f"[InternalTaskBackend] Failed to persist task state in Redis: {err}")

    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        """
        Dispatch task into internal queue (Redis queue if available, otherwise asyncio.Queue).
        """
        await self._ensure_initialized_async()

        task_id = f"task_{uuid.uuid4().hex}"
        task_data = {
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
        self._tasks[task_id] = task_data

        pushed_to_redis = False
        if self._active_queue_type == "redis" and self._redis_client and self._redis_available:
            try:
                payload = json.dumps({
                    "task_id": task_id,
                    "task_name": task_name,
                    "args": list(args),
                    "kwargs": kwargs
                })
                # Set initial state in Redis
                await self._persist_task_state(task_id, task_data)
                # Push to Redis queue
                await self._redis_client.rpush(self.redis_queue_key, payload)
                pushed_to_redis = True
            except Exception as e:
                logger.warning(f"[InternalTaskBackend] Redis push failed ({e}). Falling back to memory queue.")
                if self.queue_mode == "auto":
                    self._redis_available = False
                    self._active_queue_type = "memory"

        if not pushed_to_redis:
            if self._queue is None:
                self._queue = asyncio.Queue()
                self._start_workers()
            await self._queue.put((task_id, task_name, args, kwargs))

        return task_id

    async def get_status(self, task_id: str) -> str:
        task_data = self._tasks.get(task_id)
        if task_data:
            return task_data["status"]

        if self._redis_client and self._redis_available:
            try:
                status = await self._redis_client.hget(f"{self.redis_queue_key}:data:{task_id}", "status")
                if status:
                    return status
            except Exception:
                pass

        return TaskStatus.FAILED

    async def get_result(self, task_id: str) -> Any:
        task_data = self._tasks.get(task_id)
        if task_data:
            if task_data["status"] == TaskStatus.FAILED:
                return task_data.get("error")
            return task_data.get("result")

        if self._redis_client and self._redis_available:
            try:
                data = await self._redis_client.hgetall(f"{self.redis_queue_key}:data:{task_id}")
                if data:
                    if data.get("status") == TaskStatus.FAILED:
                        return data.get("error")
                    res_str = data.get("result")
                    if res_str:
                        try:
                            return json.loads(res_str)
                        except Exception:
                            return res_str
                    return None
            except Exception:
                pass

        return None

    async def cancel(self, task_id: str) -> bool:
        cancelled = False
        task_data = self._tasks.get(task_id)
        if task_data and task_data["status"] == TaskStatus.QUEUED:
            task_data["status"] = TaskStatus.CANCELLED
            task_data["finished_at"] = time.time()
            cancelled = True

        if self._redis_client and self._redis_available:
            try:
                status = await self._redis_client.hget(f"{self.redis_queue_key}:data:{task_id}", "status")
                if status == TaskStatus.QUEUED:
                    await self._redis_client.hset(
                        f"{self.redis_queue_key}:data:{task_id}",
                        mapping={"status": TaskStatus.CANCELLED, "finished_at": str(time.time())}
                    )
                    cancelled = True
            except Exception:
                pass

        return cancelled

    async def shutdown(self):
        """Shut down background workers and close connection pools."""
        self._running = False
        if self._queue:
            for _ in self._workers:
                try:
                    self._queue.put_nowait(None)
                except Exception:
                    pass
        for w in self._workers:
            w.cancel()
        self._workers.clear()

        if self._redis_client:
            try:
                await self._redis_client.aclose()
            except Exception:
                pass

    async def test_backend(self) -> dict:
        """Diagnostic health check reporting active queue mechanism, workers and Redis status."""
        start = time.perf_counter()
        try:
            await self._ensure_initialized_async()
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

            queued_count = 0
            if self._active_queue_type == "redis" and self._redis_client and self._redis_available:
                try:
                    queued_count = await self._redis_client.llen(self.redis_queue_key)
                except Exception:
                    queued_count = 0
            elif self._queue:
                queued_count = self._queue.qsize()

            if self._active_queue_type == "redis":
                msg = f"Moteur interne opérationnel avec file d'attente Redis ({self.redis_host}:{self.redis_port})."
            elif self.queue_mode == "auto" and not self._redis_available:
                msg = "Moteur interne opérationnel (Repli automatique sur asyncio.Queue RAM - Redis non disponible)."
            else:
                msg = "Moteur interne opérationnel avec file d'attente asyncio.Queue locale (Mémoire RAM)."

            return {
                "success": True,
                "message": msg,
                "ping_ms": elapsed_ms,
                "queue_mode": self.queue_mode,
                "active_queue_type": self._active_queue_type,
                "redis_available": self._redis_available,
                "active_workers": len(self._workers),
                "queued_count": queued_count,
                "redis_host": self.redis_host,
                "redis_port": self.redis_port,
                "redis_queue_key": self.redis_queue_key
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "message": f"Échec du moteur interne : {str(exc)}",
                "ping_ms": elapsed_ms,
                "queue_mode": self.queue_mode,
                "active_queue_type": self._active_queue_type,
                "redis_available": self._redis_available
            }
