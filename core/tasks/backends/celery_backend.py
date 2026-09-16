import time
import asyncio
from typing import Any, Optional
from core.tasks.task_interface import TaskBackend
from core.tasks.status import TaskStatus

class CeleryTaskBackend(TaskBackend):
    """
    Celery Task Backend for MELODI ERP.
    Encapsulates Celery task dispatching and status querying.
    MELODI modules never import Celery directly.
    """

    CELERY_STATUS_MAP = {
        "PENDING": TaskStatus.QUEUED,
        "RECEIVED": TaskStatus.QUEUED,
        "STARTED": TaskStatus.RUNNING,
        "SUCCESS": TaskStatus.SUCCESS,
        "FAILURE": TaskStatus.FAILED,
        "REVOKED": TaskStatus.CANCELLED,
        "RETRY": TaskStatus.RETRY,
    }

    def __init__(
        self,
        broker_url: Optional[str] = None,
        result_backend: Optional[str] = None,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        redis_password: Optional[str] = None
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
        self._celery_app = None

    def _get_celery_app(self):
        if self._celery_app is None:
            try:
                from celery import Celery
                self._celery_app = Celery(
                    "melodi_tasks",
                    broker=self.broker_url,
                    backend=self.result_backend
                )
                self._celery_app.conf.update(
                    task_serializer="json",
                    result_serializer="json",
                    accept_content=["json"],
                    timezone="UTC",
                    enable_utc=True,
                )
            except ImportError as e:
                raise RuntimeError(
                    "Le package Celery n'est pas installé. Veuillez installer Celery via 'pip install celery redis'."
                ) from e
        return self._celery_app

    def _normalize_id(self, task_id: str) -> str:
        """Strip 'task_' prefix if added by MELODI wrapper for raw Celery query."""
        if task_id.startswith("task_"):
            return task_id[5:]
        return task_id

    async def dispatch(self, task_name: str, *args, **kwargs) -> str:
        def _send():
            app = self._get_celery_app()
            async_result = app.send_task(task_name, args=list(args), kwargs=kwargs)
            return f"task_{async_result.id}"

        return await asyncio.to_thread(_send)

    async def get_status(self, task_id: str) -> str:
        raw_id = self._normalize_id(task_id)

        def _query():
            app = self._get_celery_app()
            res = app.AsyncResult(raw_id)
            state = res.state
            return self.CELERY_STATUS_MAP.get(state, TaskStatus.FAILED)

        try:
            return await asyncio.to_thread(_query)
        except Exception:
            return TaskStatus.FAILED

    async def get_result(self, task_id: str) -> Any:
        raw_id = self._normalize_id(task_id)

        def _fetch():
            app = self._get_celery_app()
            res = app.AsyncResult(raw_id)
            if res.ready():
                if res.failed():
                    return str(res.result)
                return res.result
            return None

        try:
            return await asyncio.to_thread(_fetch)
        except Exception as e:
            return str(e)

    async def cancel(self, task_id: str) -> bool:
        raw_id = self._normalize_id(task_id)

        def _revoke():
            app = self._get_celery_app()
            res = app.AsyncResult(raw_id)
            res.revoke(terminate=True)
            return True

        try:
            return await asyncio.to_thread(_revoke)
        except Exception:
            return False

    async def test_backend(self) -> dict:
        start = time.perf_counter()
        try:
            app = self._get_celery_app()

            def _ping():
                insp = app.control.inspect(timeout=1.0)
                ping_res = insp.ping() if insp else None
                return ping_res

            ping_data = await asyncio.to_thread(_ping)
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

            if ping_data:
                workers_count = len(ping_data)
                return {
                    "success": True,
                    "message": f"Connexion Celery réussie. {workers_count} worker(s) actif(s).",
                    "ping_ms": elapsed_ms,
                    "workers": list(ping_data.keys())
                }
            else:
                return {
                    "success": True,
                    "message": "Broker Celery/Redis accessible (aucun worker actif détecté).",
                    "ping_ms": elapsed_ms,
                    "workers": []
                }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "message": f"Échec de connexion Celery/Redis : {str(exc)}",
                "ping_ms": elapsed_ms
            }
