import time
import uuid
import logging
from typing import Any, Optional
from core.tasks.task_interface import TaskBackend
from core.tasks.status import TaskStatus

logger = logging.getLogger("core.tasks.taskiq")

class TaskiqTaskBackend(TaskBackend):
    """
    Taskiq Task Backend for MELODI ERP.
    Encapsulates Taskiq (with Redis broker & result backend) task dispatching and status querying.
    MELODI modules never import Taskiq directly.
    """

    def __init__(
        self,
        broker_url: Optional[str] = None,
        result_backend: Optional[str] = None,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        redis_password: Optional[str] = None,
    ):
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.redis_db = redis_db
        self.redis_password = redis_password

        # Build broker URL if not explicitly provided
        if not broker_url:
            auth = f":{redis_password}@" if redis_password else ""
            broker_url = f"redis://{auth}{redis_host}:{redis_port}/{redis_db}"

        if not result_backend:
            auth = f":{redis_password}@" if redis_password else ""
            result_backend = f"redis://{auth}{redis_host}:{redis_port}/{redis_db}"

        self.broker_url = broker_url
        self.result_backend = result_backend
        self._broker = None
        self._registered_tasks: dict[str, Any] = {}

    def _get_broker(self):
        if self._broker is None:
            try:
                from taskiq_redis import ListQueueBroker, RedisAsyncResultBackend
                result_backend = RedisAsyncResultBackend(redis_url=self.result_backend)
                self._broker = ListQueueBroker(url=self.broker_url).with_result_backend(result_backend)
            except ImportError as e:
                raise RuntimeError(
                    "Le package Taskiq ou taskiq-redis n'est pas installé. Veuillez installer 'pip install taskiq taskiq-redis'."
                ) from e
        return self._broker

    def _normalize_id(self, task_id: str) -> str:
        """Strip 'task_' prefix if present for raw Taskiq query."""
        if task_id.startswith("task_"):
            return task_id[5:]
        return task_id

    async def _ensure_broker_ready(self):
        broker = self._get_broker()
        if not getattr(broker, "is_ready", False):
            try:
                await broker.startup()
                setattr(broker, "is_ready", True)
            except Exception as e:
                logger.warning(f"[TaskiqTaskBackend] Broker startup warning: {e}")
        return broker

    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        broker = await self._ensure_broker_ready()
        
        # Register task definition dynamically on broker if not already done
        if task_name not in self._registered_tasks:
            dummy_func = lambda *a, **kw: None
            self._registered_tasks[task_name] = broker.register_task(dummy_func, task_name=task_name)
        
        task_def = self._registered_tasks[task_name]
        raw_id = str(uuid.uuid4())
        task_id = f"task_{raw_id}"
        
        kicker = task_def.kicker().with_task_id(raw_id)
        await kicker.kiq(*args, **kwargs)
        return task_id

    async def get_status(self, task_id: str) -> str:
        raw_id = self._normalize_id(task_id)
        broker = await self._ensure_broker_ready()
        res_backend = broker.result_backend
        if not res_backend:
            return TaskStatus.QUEUED

        try:
            is_ready = await res_backend.is_result_ready(raw_id)
            if not is_ready:
                return TaskStatus.RUNNING

            result = await res_backend.get_result(raw_id)
            if result.is_err:
                return TaskStatus.FAILED
            return TaskStatus.SUCCESS
        except Exception as e:
            logger.debug(f"[TaskiqTaskBackend] get_status failed for {task_id}: {e}")
            return TaskStatus.FAILED

    async def get_result(self, task_id: str) -> Any:
        raw_id = self._normalize_id(task_id)
        broker = await self._ensure_broker_ready()
        res_backend = broker.result_backend
        if not res_backend:
            return None

        try:
            is_ready = await res_backend.is_result_ready(raw_id)
            if not is_ready:
                return None

            result = await res_backend.get_result(raw_id)
            if result.is_err:
                return str(result.error or "Task failed")
            return result.return_value
        except Exception as e:
            return str(e)

    async def cancel(self, task_id: str) -> bool:
        # Taskiq Redis list broker uses FIFO queue; cancellation of enqueued item is not natively supported
        # without removing from queue. We return False if cannot cancel or True if best-effort.
        return False

    async def shutdown(self):
        if self._broker is not None and getattr(self._broker, "is_ready", False):
            try:
                await self._broker.shutdown()
                setattr(self._broker, "is_ready", False)
            except Exception as e:
                logger.debug(f"[TaskiqTaskBackend] shutdown error: {e}")

    async def test_backend(self) -> dict:
        start = time.perf_counter()
        try:
            import redis.asyncio as aioredis
            client = aioredis.from_url(self.broker_url, socket_connect_timeout=1.5)
            await client.ping()
            
            # Fetch basic redis info
            info = {}
            try:
                info = await client.info()
            except Exception:
                pass
            await client.aclose()
            
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            redis_version = info.get("redis_version", "unknown")
            connected_clients = info.get("connected_clients", 1)

            return {
                "success": True,
                "message": f"Broker Taskiq (Redis v{redis_version}) accessible et opérationnel ({connected_clients} client(s) connecté(s)).",
                "ping_ms": elapsed_ms,
                "redis_version": redis_version,
                "connected_clients": connected_clients
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "message": f"Échec de connexion Taskiq / Redis : {str(exc)}",
                "ping_ms": elapsed_ms
            }
