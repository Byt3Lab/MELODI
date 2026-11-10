import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from base.services.cache_service_registry import CacheServiceRegistry, CacheServiceDescriptor
from base.services.websocket_service_registry import WebSocketServiceRegistry, WebSocketServiceDescriptor
from base.services.process_manager_service_registry import ProcessManagerServiceRegistry, ProcessManagerServiceDescriptor
from base.services.task_service_registry import TaskServiceRegistry, TaskServiceDescriptor


class DummySettingRepo:
    """Mock SettingRepository pour tests unitaires rapides et isolés."""
    def __init__(self, initial=None):
        self._store = initial or {}

    async def get_setting(self, key):
        return self._store.get(key)

    async def set_setting(self, key, value):
        self._store[key] = str(value)

    async def get_all_settings(self):
        return dict(self._store)


class DummyApp:
    def __init__(self):
        self.config = MagicMock()
        self.cache = MagicMock()
        self.cache.reload_backend = MagicMock()
        self.cache.clear = MagicMock()
        self.task_manager = MagicMock()
        self.task_manager.set_active_backend = MagicMock()
        self.task_manager.reload_backend = MagicMock()


class TestSingleBackendServices(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        CacheServiceRegistry._instance = None
        WebSocketServiceRegistry._instance = None
        ProcessManagerServiceRegistry._instance = None
        TaskServiceRegistry._instance = None
        self.mock_app = DummyApp()
        self.repo = DummySettingRepo()

    async def test_cache_service_registry_single_active_exclusivity(self):
        """Vérifie que CacheServiceRegistry n'autorise qu'un SEUL backend actif à la fois."""
        registry = CacheServiceRegistry(self.mock_app)

        registry.register_service(
            id="local_memory",
            name="Mémoire Locale",
            description="RAM interne",
            icon="memory",
            config_url="/admin/base/settings/cache/memory"
        )
        registry.register_service(
            id="redis",
            name="Serveur Redis",
            description="Cache distribué",
            icon="tune",
            config_url="/admin/base/settings/cache/redis"
        )
        registry.register_service(
            id="file",
            name="Système de Fichiers",
            description="Cache disque",
            icon="folder_open",
            config_url="/admin/base/settings/cache/file"
        )

        # Par défaut, local_memory est actif
        active_id = await registry.get_active_service_id(self.repo)
        self.assertEqual(active_id, "local_memory")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "local_memory")

        # Activation de Redis -> doit désactiver local_memory
        ok = await registry.set_active_service(self.repo, "redis")
        self.assertTrue(ok)
        self.assertEqual(await self.repo.get_setting("active_cache_backend"), "redis")
        self.assertEqual(await self.repo.get_setting("mode_cache"), "redis")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "redis")
        self.assertFalse(next(s for s in enriched if s.id == "local_memory").enabled)
        self.assertFalse(next(s for s in enriched if s.id == "file").enabled)

        # Activation de File -> doit désactiver Redis
        ok = await registry.set_active_service(self.repo, "file")
        self.assertTrue(ok)
        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "file")
        self.assertFalse(next(s for s in enriched if s.id == "redis").enabled)

    async def test_websocket_service_registry_single_active_exclusivity(self):
        """Vérifie que WebSocketServiceRegistry n'autorise qu'un SEUL serveur actif à la fois."""
        registry = WebSocketServiceRegistry(self.mock_app)

        registry.register_service(
            id="native",
            name="Serveur Natif",
            description="WebSocket interne",
            icon="lan",
            config_url="/admin/base/settings/websocket/native"
        )
        registry.register_service(
            id="custom_pusher",
            name="Pusher Relay",
            description="Module externe",
            icon="cloud",
            config_url="/admin/pusher/settings",
            module="pusher_module"
        )

        # Par défaut, native est actif
        active_id = await registry.get_active_service_id(self.repo)
        self.assertEqual(active_id, "native")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "native")

        # Bascule sur custom_pusher
        ok = await registry.set_active_service(self.repo, "custom_pusher")
        self.assertTrue(ok)
        self.assertEqual(await self.repo.get_setting("active_websocket_backend"), "custom_pusher")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "custom_pusher")
        self.assertFalse(next(s for s in enriched if s.id == "native").enabled)

    async def test_process_manager_service_registry_single_active_exclusivity(self):
        """Vérifie que ProcessManagerServiceRegistry n'autorise qu'un SEUL superviseur actif à la fois."""
        registry = ProcessManagerServiceRegistry(self.mock_app)

        registry.register_service(
            id="native",
            name="Superviseur Natif",
            description="Process manager interne",
            icon="developer_board",
            config_url="/admin/base/settings/process-manager/native"
        )
        registry.register_service(
            id="custom_supervisor",
            name="Superviseur Externe",
            description="Module externe de supervision",
            icon="settings_system_daydream",
            config_url="/admin/custom_pm/settings",
            module="supervisor_module"
        )

        # Par défaut, native est actif
        active_id = await registry.get_active_service_id(self.repo)
        self.assertEqual(active_id, "native")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "native")

        # Bascule sur custom_supervisor
        ok = await registry.set_active_service(self.repo, "custom_supervisor")
        self.assertTrue(ok)
        self.assertEqual(await self.repo.get_setting("active_process_manager_backend"), "custom_supervisor")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "custom_supervisor")
        self.assertFalse(next(s for s in enriched if s.id == "native").enabled)

    async def test_task_service_registry_single_active_exclusivity(self):
        """Vérifie que TaskServiceRegistry n'autorise qu'un SEUL backend actif à la fois."""
        registry = TaskServiceRegistry(self.mock_app)

        registry.register_service(
            id="internal",
            name="Moteur Interne",
            description="asyncio Queue",
            icon="memory",
            config_url="/admin/base/settings/tasks/internal"
        )
        registry.register_service(
            id="taskiq",
            name="Taskiq & Redis",
            description="Distributed task engine",
            icon="tune",
            config_url="/admin/base/settings/tasks/taskiq"
        )
        registry.register_service(
            id="custom_rq",
            name="Redis Queue (RQ)",
            description="External RQ runner",
            icon="extension",
            config_url="/admin/custom_rq/settings",
            module="rq_module"
        )

        # Par défaut, internal est actif
        active_id = await registry.get_active_service_id(self.repo)
        self.assertEqual(active_id, "internal")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "internal")

        # Activation de Taskiq
        ok = await registry.set_active_service(self.repo, "taskiq")
        self.assertTrue(ok)
        self.assertEqual(await self.repo.get_setting("active_task_backend"), "taskiq")
        self.assertEqual(await self.repo.get_setting("task_backend"), "taskiq")
        self.mock_app.task_manager.set_active_backend.assert_called_with("taskiq")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "taskiq")
        self.assertFalse(next(s for s in enriched if s.id == "internal").enabled)
        self.assertFalse(next(s for s in enriched if s.id == "custom_rq").enabled)

        # Bascule sur custom_rq
        ok = await registry.set_active_service(self.repo, "custom_rq")
        self.assertTrue(ok)
        self.assertEqual(await self.repo.get_setting("active_task_backend"), "custom_rq")

        enriched = await registry.list_services_enriched(self.repo)
        active_services = [s for s in enriched if s.enabled]
        self.assertEqual(len(active_services), 1)
        self.assertEqual(active_services[0].id, "custom_rq")
        self.assertFalse(next(s for s in enriched if s.id == "taskiq").enabled)

    async def test_action_hooks_and_generic_register_service(self):
        """Vérifie le routage des actions hooks et l'enregistrement générique via register_service."""
        from base.module import Base

        mock_base = MagicMock()
        mock_base.app = self.mock_app
        mock_base.action_register_cache_service = Base.action_register_cache_service.__get__(mock_base, Base)
        mock_base.action_register_websocket_service = Base.action_register_websocket_service.__get__(mock_base, Base)
        mock_base.action_register_process_manager_service = Base.action_register_process_manager_service.__get__(mock_base, Base)
        mock_base.action_register_task_service = Base.action_register_task_service.__get__(mock_base, Base)

        # 1. Enregistrement Cache via action générique
        cache_payload = {
            "type": "cache",
            "id": "my_memcached",
            "name": "Memcached Custom",
            "description": "Cache memcached distribué",
            "module": "custom_memcache"
        }
        res_cache = await Base.action_register_service(mock_base, cache_payload)
        self.assertTrue(res_cache.get("success"))
        self.assertEqual(res_cache.get("id"), "my_memcached")

        # 2. Enregistrement WebSocket via action générique
        ws_payload = {
            "type": "websocket",
            "id": "centrifuge",
            "name": "Centrifuge Broker",
            "description": "Serveur centrifuge haute échelle",
            "module": "centrifuge_mod"
        }
        res_ws = await Base.action_register_service(mock_base, ws_payload)
        self.assertTrue(res_ws.get("success"))
        self.assertEqual(res_ws.get("id"), "centrifuge")

        # 3. Enregistrement Process Manager via action générique
        pm_payload = {
            "type": "process_manager",
            "id": "systemd_pm",
            "name": "Systemd PM",
            "description": "Superviseur géré par systemd",
            "module": "systemd_mod"
        }
        res_pm = await Base.action_register_service(mock_base, pm_payload)
        self.assertTrue(res_pm.get("success"))
        self.assertEqual(res_pm.get("id"), "systemd_pm")

        # 4. Enregistrement Task Engine via action générique
        task_payload = {
            "type": "tasks",
            "id": "temporal_tasks",
            "name": "Temporal Orchestrator",
            "description": "Workflow engine distribué",
            "module": "temporal_mod"
        }
        res_task = await Base.action_register_service(mock_base, task_payload)
        self.assertTrue(res_task.get("success"))
        self.assertEqual(res_task.get("id"), "temporal_tasks")

    async def test_internal_task_backend_memory_mode(self):
        """Vérifie le fonctionnement du moteur interne en mode mémoire pure (asyncio.Queue)."""
        import asyncio
        from core.tasks.backends.internal_backend import InternalTaskBackend
        from core.tasks.status import TaskStatus
        from core.tasks.registry import TaskRegistry, task

        registry = TaskRegistry.get_instance()
        @task("test_calc_add")
        def calc_add(a, b):
            return a + b

        backend = InternalTaskBackend(num_workers=1, queue_mode="memory")
        diag = await backend.test_backend()
        self.assertTrue(diag["success"])
        self.assertEqual(diag["active_queue_type"], "memory")
        self.assertFalse(diag["redis_available"])

        task_id = await backend.dispatch("test_calc_add", 10, 20)
        self.assertTrue(task_id.startswith("task_"))

        # Laisser le worker traiter la tâche
        await asyncio.sleep(0.1)
        status = await backend.get_status(task_id)
        self.assertEqual(status, TaskStatus.SUCCESS)
        result = await backend.get_result(task_id)
        self.assertEqual(result, 30)

        await backend.shutdown()

    async def test_internal_task_backend_auto_mode_fallback_without_redis(self):
        """Vérifie le repli automatique et silencieux sur la RAM si Redis est injoignable."""
        import asyncio
        from core.tasks.backends.internal_backend import InternalTaskBackend
        from core.tasks.status import TaskStatus
        from core.tasks.registry import TaskRegistry, task

        registry = TaskRegistry.get_instance()
        @task("test_calc_mul")
        async def calc_mul(a, b):
            return a * b

        # Port injoignable pour simuler l'absence de Redis
        backend = InternalTaskBackend(num_workers=1, queue_mode="auto", redis_port=59999)
        diag = await backend.test_backend()
        self.assertTrue(diag["success"])
        self.assertFalse(diag["redis_available"])
        self.assertEqual(diag["active_queue_type"], "memory")

        task_id = await backend.dispatch("test_calc_mul", 6, 7)
        await asyncio.sleep(0.1)

        status = await backend.get_status(task_id)
        self.assertEqual(status, TaskStatus.SUCCESS)
        result = await backend.get_result(task_id)
        self.assertEqual(result, 42)

        await backend.shutdown()

    async def test_internal_task_backend_redis_mode_with_mock(self):
        """Vérifie l'empilement dans Redis (RPUSH/BLPOP) lorsque Redis est disponible."""
        from unittest.mock import AsyncMock
        from core.tasks.backends.internal_backend import InternalTaskBackend

        mock_redis = AsyncMock()
        mock_redis.ping.return_value = True
        mock_redis.llen.return_value = 0
        mock_redis.rpush.return_value = 1
        mock_redis.hset.return_value = 1
        mock_redis.expire.return_value = True

        backend = InternalTaskBackend(
            num_workers=1,
            queue_mode="redis",
            redis_client=mock_redis
        )
        diag = await backend.test_backend()
        self.assertTrue(diag["success"])
        self.assertTrue(diag["redis_available"])
        self.assertEqual(diag["active_queue_type"], "redis")

        task_id = await backend.dispatch("test_non_registered", 1, 2)
        mock_redis.rpush.assert_called_once()
        self.assertEqual(mock_redis.rpush.call_args[0][0], "melodi:tasks:internal_queue")

        await backend.shutdown()

    async def test_task_manager_reload_internal_backend(self):
        """Vérifie le rechargement à chaud des paramètres du moteur interne."""
        from core.tasks.task_manager import TaskManager
        from core.tasks.backends.internal_backend import InternalTaskBackend

        tm = TaskManager(active_backend_name="internal")
        initial_backend = tm.get_backend("internal")
        self.assertIsInstance(initial_backend, InternalTaskBackend)

        tm.reload_backend(
            name="internal",
            num_workers=4,
            queue_mode="memory",
            redis_host="10.0.0.1",
            redis_port=6380
        )
        reloaded = tm.get_backend("internal")
        self.assertIsInstance(reloaded, InternalTaskBackend)
        self.assertEqual(reloaded.num_workers, 4)
        self.assertEqual(reloaded.queue_mode, "memory")
        self.assertEqual(reloaded.redis_host, "10.0.0.1")
        self.assertEqual(reloaded.redis_port, 6380)

        await reloaded.shutdown()



