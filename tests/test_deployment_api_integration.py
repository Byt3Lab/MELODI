import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from base.controllers.api.settings import SettingsAPIController
from core.cache.memory_cache import MemoryCache
from core.deployment.profiles import DeploymentProfileManager


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _make_response():
    resp = MagicMock()
    resp.send_json.side_effect = lambda data, status=200: (data, status)
    return resp


def _make_request(app, body=None, user=None):
    return SimpleNamespace(
        app=app,
        module=SimpleNamespace(app=app, name="base"),
        json=body or {},
        data_context={"user_payload": user or {"user_id": 1, "username": "admin", "is_sudo": True}},
        get_session=lambda key, default=None: None,
        headers={},
        query={},
    )


def _make_app(**cfg_overrides):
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
    )
    for k, v in cfg_overrides.items():
        setattr(cfg, k, v)

    app = SimpleNamespace(
        config=cfg,
        boot_id="boot-test-1",
        running_config={"workers": 1},
        db=SimpleNamespace(engine=None),
        cache=MemoryCache(),
        module_manager=SimpleNamespace(modules={}),
        deployment_manager=DeploymentProfileManager(),
        deployment_report=None,
        restart_coordinator=SimpleNamespace(start=AsyncMock(), stop=AsyncMock()),
        bump_config_version=AsyncMock(),
    )
    return app


class TestDeploymentAPIIntegration(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._env_backup = os.environ.copy()
        for k in [
            "MELODI_DEPLOYMENT_PROFILE",
            "MELODI_RESTART_SYNC_MODE",
            "MELODI_WORKERS",
            "MELODI_SECRET_KEY",
            "MELODI_JWT_SECRET_KEY",
        ]:
            os.environ.pop(k, None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env_backup)

    async def test_get_deployment_profile_returns_4_ordered_specs(self):
        app = _make_app(DEPLOYMENT_PROFILE="basic")
        req = _make_request(app)
        resp = _make_response()

        data, status = await SettingsAPIController.get_deployment_profile(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        payload = data["data"]
        self.assertEqual(payload["active_profile"], "basic")
        self.assertFalse(payload["locked_by_env"])
        self.assertEqual([p["id"] for p in payload["profiles"]], ["basic", "basic_plus", "advanced", "ultimate"])
        self.assertTrue(payload["validation"]["is_valid"])

    async def test_validate_deployment_profile_simulates_without_mutating_state(self):
        app = _make_app(DEPLOYMENT_PROFILE="basic", TYPE_STORAGE="local")
        req = _make_request(app, body={"profile": "advanced", "check_live": False})
        resp = _make_response()

        data, status = await SettingsAPIController.validate_deployment_profile(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertFalse(data["data"]["is_valid"])
        self.assertEqual(app.config.DEPLOYMENT_PROFILE, "basic")

    async def test_save_deployment_profile_rejects_422_when_non_compliant(self):
        app = _make_app(DEPLOYMENT_PROFILE="basic", TYPE_STORAGE="local", MODE_CACHE="local_memory")
        req = _make_request(app, body={"profile": "advanced", "check_live": False})
        resp = _make_response()

        data, status = await SettingsAPIController.save_deployment_profile(req, resp)
        self.assertEqual(status, 422)
        self.assertFalse(data["success"])
        self.assertIn("validation", data)
        self.assertEqual(app.config.DEPLOYMENT_PROFILE, "basic")

    async def test_save_deployment_profile_rejects_409_when_locked_by_env(self):
        app = _make_app(DEPLOYMENT_PROFILE="advanced", DEPLOYMENT_PROFILE_SOURCE="env")
        req = _make_request(app, body={"profile": "basic"})
        resp = _make_response()

        data, status = await SettingsAPIController.save_deployment_profile(req, resp)
        self.assertEqual(status, 409)
        self.assertFalse(data["success"])
        self.assertIn("MELODI_DEPLOYMENT_PROFILE", data["error"])

    async def test_save_deployment_profile_succeeds_and_starts_restart_coordinator(self):
        app = _make_app(
            DEPLOYMENT_PROFILE="basic",
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="custom_module",
            SECRET_KEY_FROM_ENV=True,
            JWT_SECRET_KEY_FROM_ENV=True,
        )
        app.running_config["workers"] = 2
        req = _make_request(
            app,
            body={"profile": "advanced", "restart_sync_mode": "redis_pubsub", "check_live": False},
        )
        resp = _make_response()

        fake_repo = SimpleNamespace(set_setting=AsyncMock())
        with patch("base.controllers.api.settings.SettingRepository", return_value=fake_repo), \
             patch("core.utils.save_config"):
            data, status = await SettingsAPIController.save_deployment_profile(req, resp)

        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(app.config.DEPLOYMENT_PROFILE, "advanced")
        self.assertEqual(app.config.RESTART_SYNC_MODE, "redis_pubsub")
        app.restart_coordinator.start.assert_awaited_once()
        app.bump_config_version.assert_awaited_once()

    async def test_save_server_workers_refuses_1_worker_in_basic_plus(self):
        app = _make_app(
            DEPLOYMENT_PROFILE="basic_plus",
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
        )
        app.running_config["workers"] = 2
        req = _make_request(app, body={"num_workers": 1})
        resp = _make_response()

        fake_repo = SimpleNamespace(set_setting=AsyncMock())
        with patch("base.controllers.api.settings.SettingRepository", return_value=fake_repo):
            data, status = await SettingsAPIController.save_server_workers(req, resp)

        self.assertEqual(status, 422)
        self.assertFalse(data["success"])

    async def test_save_settings_refuses_local_storage_in_advanced_and_internal_tasks_in_ultimate(self):
        # 1. Refusal of local storage in advanced
        app_adv = _make_app(
            DEPLOYMENT_PROFILE="advanced",
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="custom_module",
            SECRET_KEY_FROM_ENV=True,
            JWT_SECRET_KEY_FROM_ENV=True,
            RESTART_SYNC_MODE="redis_pubsub",
        )
        app_adv.running_config["workers"] = 2
        req_adv = _make_request(app_adv, body={"mode_storage": "local"})
        resp = _make_response()
        fake_repo = SimpleNamespace(set_setting=AsyncMock())
        with patch("base.controllers.api.settings.SettingRepository", return_value=fake_repo):
            data, status = await SettingsAPIController.save_settings(req_adv, resp)
        self.assertEqual(status, 422)
        self.assertFalse(data["success"])

        # 2. Refusal of internal tasks in ultimate
        app_ult = _make_app(
            DEPLOYMENT_PROFILE="ultimate",
            DB_PROVIDER="postgresql",
            MODE_CACHE="redis",
            TYPE_STORAGE="custom_module",
            SECRET_KEY_FROM_ENV=True,
            JWT_SECRET_KEY_FROM_ENV=True,
            TASK_BACKEND="taskiq",
        )
        app_ult.running_config["workers"] = 2
        req_ult = _make_request(app_ult, body={"task_backend": "internal"})
        with patch("base.controllers.api.settings.SettingRepository", return_value=fake_repo):
            data_u, status_u = await SettingsAPIController.save_settings(req_ult, resp)
        self.assertEqual(status_u, 422)
        self.assertFalse(data_u["success"])

    async def test_clear_cache_handles_sync_cache_without_typeerror(self):
        app = _make_app()
        app.cache.set("k1", "v1")
        req = _make_request(app)
        resp = _make_response()

        data, status = await SettingsAPIController.clear_cache(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertIsNone(app.cache.get("k1"))

    def test_frontend_spa_and_i18n_parity(self):
        shell_html = (PROJECT_ROOT / "base/templates/spa/settings_shell.html").read_text(encoding="utf-8")
        self.assertIn('id="tpl-settings-deployment-profile"', shell_html)

        compiled_js = PROJECT_ROOT / "base/static/spa/settings/views/DeploymentProfileView.js"
        self.assertTrue(compiled_js.is_file(), "DeploymentProfileView.js doit être compilé via npm run build:check")

        fr_json = json.loads((PROJECT_ROOT / "base/langs/fr/admin_settings.json").read_text(encoding="utf-8"))
        en_json = json.loads((PROJECT_ROOT / "base/langs/en/admin_settings.json").read_text(encoding="utf-8"))

        required_keys = [
            "settings.deployment_title",
            "settings.deployment_subtitle",
            "settings.deployment_recheck",
            "settings.deployment_env_locked_title",
            "settings.deployment_checklist_title",
            "settings.deployment_apply_btn",
        ]
        for key in required_keys:
            self.assertIn(key, fr_json, f"Clé i18n FR manquante: {key}")
            self.assertIn(key, en_json, f"Clé i18n EN manquante: {key}")


if __name__ == "__main__":
    unittest.main()
