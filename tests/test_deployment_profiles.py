import os
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from core.deployment.profiles import (
    DeploymentProfile,
    DeploymentProfileManager,
    RestartSyncMode,
    normalize_profile,
    normalize_restart_sync_mode,
)
from core.deployment.restart_coordinator import RestartCoordinator
from core.db.database import DataBase
from core.utils import jwt as jwt_utils


def _make_fake_app(**cfg_overrides):
    cfg = SimpleNamespace(
        ENV="prod",
        SERVER_MODE="central",
        DB_PROVIDER="postgresql",
        MODE_CACHE="local_memory",
        REDIS_HOST="localhost",
        REDIS_PORT="6379",
        REDIS_PASSWORD="",
        REDIS_DB="0",
        TYPE_STORAGE="local",
        TASK_BACKEND="internal",
        PROCESS_MANAGER_MODE="native",
        DEPLOYMENT_PROFILE="basic",
        DEPLOYMENT_PROFILE_SOURCE="default",
        RESTART_SYNC_MODE="local",
        SECRET_KEY_FROM_ENV=False,
        JWT_SECRET_KEY_FROM_ENV=False,
        is_installed=lambda: True,
        is_finish_install=lambda: False,
    )
    for k, v in cfg_overrides.items():
        setattr(cfg, k, v)

    app = SimpleNamespace(
        config=cfg,
        boot_id="boot-node-a",
        boot_ts=123456,
        booted_mode="normal",
        running_config={"workers": 1},
        db=SimpleNamespace(engine=None),
        module_manager=SimpleNamespace(modules={}),
        deployment_manager=DeploymentProfileManager(),
        deployment_report=None,
        schedule_restart=MagicMock(),
        bump_config_version=AsyncMock(),
    )
    app.restart_coordinator = RestartCoordinator(app)
    return app


class TestDeploymentProfiles(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._env_backup = os.environ.copy()
        for k in [
            "MELODI_DEPLOYMENT_PROFILE",
            "MELODI_RESTART_SYNC_MODE",
            "MELODI_WORKERS",
            "MELODI_SECRET_KEY",
            "MELODI_JWT_SECRET_KEY",
            "MELODI_SKIP_PROFILE_CHECK",
            "MELODI_REDIS_HOST",
            "MELODI_REDIS_PORT",
        ]:
            os.environ.pop(k, None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env_backup)
        jwt_utils.invalidate_secret_cache()

    def test_normalize_profiles_and_aliases(self):
        self.assertEqual(normalize_profile("basic"), DeploymentProfile.BASIC)
        self.assertEqual(normalize_profile("basique"), DeploymentProfile.BASIC)
        self.assertEqual(normalize_profile("basique_plus"), DeploymentProfile.BASIC_PLUS)
        self.assertEqual(normalize_profile("basic+"), DeploymentProfile.BASIC_PLUS)
        self.assertEqual(normalize_profile("avancé"), DeploymentProfile.ADVANCED)
        self.assertEqual(normalize_profile("cluster"), DeploymentProfile.ULTIMATE)
        self.assertEqual(normalize_profile(None), DeploymentProfile.BASIC)
        self.assertEqual(normalize_restart_sync_mode(None, DeploymentProfile.ULTIMATE), RestartSyncMode.CLUSTER)
        self.assertEqual(normalize_restart_sync_mode(None, DeploymentProfile.ADVANCED), RestartSyncMode.REDIS_PUBSUB)

    async def test_basic_profile_allows_sqlite_memory_local(self):
        app = _make_fake_app(DB_PROVIDER="sqlite", MODE_CACHE="local_memory", TYPE_STORAGE="local")
        report = await DeploymentProfileManager.validate(app, target_profile="basic", check_live=False)
        self.assertTrue(report.is_valid)
        self.assertEqual(len(report.errors), 0)

    async def test_basic_plus_requires_workers_postgres_and_distributed_cache(self):
        app = _make_fake_app(DB_PROVIDER="sqlite", MODE_CACHE="local_memory", TYPE_STORAGE="local")
        report = await DeploymentProfileManager.validate(app, target_profile="basic_plus", check_live=False)
        self.assertFalse(report.is_valid)
        error_codes = {e.code for e in report.errors}
        self.assertIn("workers_count", error_codes)
        self.assertIn("database_provider", error_codes)
        self.assertIn("distributed_cache", error_codes)
        # Local storage is still allowed in basic_plus
        self.assertNotIn("remote_storage", error_codes)

        # Now provide valid basic_plus settings with local storage
        app_ok = _make_fake_app(DB_PROVIDER="postgresql", MODE_CACHE="redis", TYPE_STORAGE="local")
        app_ok.running_config["workers"] = 2
        with patch.object(DeploymentProfileManager, "_ping_redis_async", new=AsyncMock(return_value=(True, "PONG"))):
            report_ok = await DeploymentProfileManager.validate(app_ok, target_profile="basic_plus", check_live=True)
        self.assertTrue(report_ok.is_valid)

    async def test_advanced_forbids_local_storage_requires_env_secrets_and_restart_sync(self):
        app = _make_fake_app(
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="local",
            SECRET_KEY_FROM_ENV=False,
            JWT_SECRET_KEY_FROM_ENV=False,
            RESTART_SYNC_MODE="local",
        )
        app.running_config["workers"] = 2
        with patch.object(DeploymentProfileManager, "_ping_redis_async", new=AsyncMock(return_value=(True, "PONG"))):
            report = await DeploymentProfileManager.validate(app, target_profile="advanced", check_live=True)
        self.assertFalse(report.is_valid)
        error_codes = {e.code for e in report.errors}
        self.assertIn("remote_storage", error_codes)
        self.assertIn("env_secrets", error_codes)
        self.assertIn("restart_sync", error_codes)

        # Valid advanced with external storage module + ENV secrets + redis_pubsub
        app_ok = _make_fake_app(
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="custom_module",
            SECRET_KEY_FROM_ENV=True,
            JWT_SECRET_KEY_FROM_ENV=True,
            RESTART_SYNC_MODE="redis_pubsub",
        )
        app_ok.running_config["workers"] = 4
        with patch.object(DeploymentProfileManager, "_ping_redis_async", new=AsyncMock(return_value=(True, "PONG"))):
            report_ok = await DeploymentProfileManager.validate(app_ok, target_profile="advanced", check_live=True)
        self.assertTrue(report_ok.is_valid)

        # Valid advanced with external supervisor
        app_sup = _make_fake_app(
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="melodi_remote_storage",
            SECRET_KEY_FROM_ENV=True,
            JWT_SECRET_KEY_FROM_ENV=True,
            RESTART_SYNC_MODE="supervisor",
            PROCESS_MANAGER_MODE="melodi_supervisor",
        )
        app_sup.running_config["workers"] = 2
        with patch.object(DeploymentProfileManager, "_ping_redis_async", new=AsyncMock(return_value=(True, "PONG"))):
            report_sup = await DeploymentProfileManager.validate(app_sup, target_profile="advanced", check_live=True)
        self.assertTrue(report_sup.is_valid)

    async def test_ultimate_requires_external_task_backend(self):
        app = _make_fake_app(
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="custom_module",
            SECRET_KEY_FROM_ENV=True,
            JWT_SECRET_KEY_FROM_ENV=True,
            TASK_BACKEND="internal",
        )
        app.running_config["workers"] = 2
        with patch.object(DeploymentProfileManager, "_ping_redis_async", new=AsyncMock(return_value=(True, "PONG"))):
            report = await DeploymentProfileManager.validate(app, target_profile="ultimate", check_live=True)
        self.assertFalse(report.is_valid)
        self.assertEqual({e.code for e in report.errors}, {"external_tasks"})

        app.config.TASK_BACKEND = "taskiq"
        with patch.object(DeploymentProfileManager, "_ping_redis_async", new=AsyncMock(return_value=(True, "PONG"))):
            report_ok = await DeploymentProfileManager.validate(app, target_profile="ultimate", check_live=True)
        self.assertTrue(report_ok.is_valid)

    async def test_startup_gate_blocks_prod_and_allows_skip_flag(self):
        from core.application import Application

        app = _make_fake_app(ENV="prod", DEPLOYMENT_PROFILE="advanced", TYPE_STORAGE="local")
        with self.assertRaises(RuntimeError):
            await Application._enforce_deployment_profile_at_boot(app)

        os.environ["MELODI_SKIP_PROFILE_CHECK"] = "1"
        await Application._enforce_deployment_profile_at_boot(app)
        self.assertFalse(app.deployment_report.is_valid)

        os.environ.pop("MELODI_SKIP_PROFILE_CHECK", None)
        app.config.ENV = "dev"
        await Application._enforce_deployment_profile_at_boot(app)

    async def test_restart_coordinator_ignores_self_and_schedules_peer(self):
        app = _make_fake_app(DEPLOYMENT_PROFILE="advanced", RESTART_SYNC_MODE="redis_pubsub")
        coord = RestartCoordinator(app)

        # Self message must be ignored
        handled_self = await coord.handle_message(json.dumps({"restart_id": "1", "origin_boot_id": "boot-node-a", "delay": 0.5}))
        self.assertFalse(handled_self)
        app.schedule_restart.assert_not_called()

        # Peer message must trigger staggered local restart with broadcast=False
        handled_peer = await coord.handle_message(json.dumps({"restart_id": "2", "origin_boot_id": "boot-node-b", "delay": 0.5}))
        self.assertTrue(handled_peer)
        app.schedule_restart.assert_called_once()
        _, kwargs = app.schedule_restart.call_args
        self.assertFalse(kwargs["broadcast"])
        self.assertGreaterEqual(kwargs["delay"], 1.0)

    async def test_database_create_all_deduplicates_shared_metadata(self):
        shared_meta = MagicMock()
        m1 = SimpleNamespace(metadata=shared_meta)
        m2 = SimpleNamespace(metadata=shared_meta)
        m3 = SimpleNamespace(metadata=shared_meta)

        conn = MagicMock()
        conn.run_sync = AsyncMock()
        conn.execute = AsyncMock()

        begin_cm = MagicMock()
        begin_cm.__aenter__ = AsyncMock(return_value=conn)
        begin_cm.__aexit__ = AsyncMock(return_value=False)

        db = DataBase(app=MagicMock())
        db.engine = MagicMock(url="sqlite+aiosqlite:///test.db")
        db.engine.begin.return_value = begin_cm

        await db.create_all([m1, m2, m3])
        self.assertEqual(conn.run_sync.await_count, 1)

    def test_jwt_secret_env_override_and_ram_cache(self):
        os.environ["MELODI_JWT_SECRET_KEY"] = "super-env-secret-key"
        self.assertEqual(jwt_utils.get_secret_key(), "super-env-secret-key")
        token = jwt_utils.JwtUtils.encode({"sub": "u1"})
        decoded = jwt_utils.JwtUtils.decode(token)
        self.assertEqual(decoded["sub"], "u1")

    async def test_ultimate_blocks_module_service_mutations(self):
        from base.services.module_service import ModuleService

        app = _make_fake_app(DEPLOYMENT_PROFILE="ultimate")
        svc = ModuleService.__new__(ModuleService)
        svc.app = app
        ok_rm, msg_rm = await svc.remove_module("some_mod")
        self.assertFalse(ok_rm)
        self.assertIn("ultimate", msg_rm)

        ok_zip, msg_zip = await svc.extract_and_install_zip(SimpleNamespace(filename="x.zip"))
        self.assertFalse(ok_zip)
        self.assertIn("ultimate", msg_zip)

    async def test_healthz_and_readyz_probes(self):
        from base.controllers.api.system import SystemAPIController

        app = _make_fake_app(DEPLOYMENT_PROFILE="basic")
        req = SimpleNamespace(app=app)
        resp = MagicMock()
        resp.render_json.side_effect = lambda data: data

        body, status = await SystemAPIController.healthz(req, resp)
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

        # DB engine not initialized -> 503
        body_r, status_r = await SystemAPIController.readyz(req, resp)
        self.assertEqual(status_r, 503)
        self.assertEqual(body_r["status"], "not_ready")

        # DB engine OK -> 200
        sess = MagicMock()
        sess.execute = AsyncMock(return_value=1)
        cm = MagicMock()
        cm.__aenter__ = AsyncMock(return_value=sess)
        cm.__aexit__ = AsyncMock(return_value=False)
        app.db = SimpleNamespace(engine=object(), get_session=lambda: cm)

        body_ok, status_ok = await SystemAPIController.readyz(req, resp)
        self.assertEqual(status_ok, 200)
        self.assertEqual(body_ok["status"], "ready")


if __name__ == "__main__":
    unittest.main()
