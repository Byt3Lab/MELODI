import asyncio
import json
import os
import stat
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from core.deployment.hosting import (
    ALL_LOCK_KEYS,
    DEFAULT_HOSTING_LOCKS,
    HostingConfigError,
    HostingPolicy,
    HostingPolicyManager,
    bind_hosting_policy,
    get_hosting_policy,
    is_hosting_locked,
    touch_restart_trigger_file,
    unbind_hosting_policy,
)


class _DummyResponse:
    def __init__(self):
        self.payload = None
        self.status_code = None

    def send_json(self, data, status=200):
        self.payload = data
        self.status_code = status
        return self

    def render_json(self, data, status_code=200):
        self.payload = data
        self.status_code = status_code
        return self


def _make_fake_app(policy: HostingPolicy, root_dir: str = "/tmp"):
    cfg = SimpleNamespace(
        PATH_DIR_RACINE=root_dir,
        DEPLOYMENT_PROFILE=policy.enforce.get("deployment_profile", "basic") if policy.enabled else "basic",
        DEPLOYMENT_PROFILE_SOURCE="hosting" if (policy.enabled and policy.enforce.get("deployment_profile")) else "default",
        RESTART_SYNC_MODE=policy.enforce.get("restart_sync_mode", "local") if policy.enabled else "local",
        HOSTING_POLICY=policy,
        PROCESS_MANAGER_ENABLED="true",
    )
    app = SimpleNamespace(
        config=cfg,
        running_config={"workers": 1},
        supervision_mode="standalone",
        module_manager=SimpleNamespace(modules={"base": MagicMock()}),
        schedule_restart=MagicMock(return_value={"status": "restarting"}),
        reload=MagicMock(return_value={"status": "restarting"}),
        stop=MagicMock(return_value=True),
        soft_reload=AsyncMock(),
        bump_config_version=AsyncMock(return_value="v1"),
    )
    bind_hosting_policy(app, policy)
    return app


def _make_fake_request(app, json_body=None, params=None, files=None, form=None):
    user = SimpleNamespace(
        id=1,
        username="admin",
        is_superuser=True,
        has_permission=lambda perm: True,
        role=SimpleNamespace(name="superadmin"),
    )
    return SimpleNamespace(
        app=app,
        json=json_body or {},
        params=params or {},
        files=files or {},
        form=form or {},
        query={},
        user=user,
        current_user=user,
        module=app.module_manager.modules["base"],
        headers={},
    )


class TestHostingModeLoadingAndSecurity(unittest.TestCase):
    def setUp(self):
        self._orig_env = {
            k: os.environ.get(k)
            for k in ("MELODI_HOSTING_CONFIG", "MELODI_HOSTING_REQUIRED")
        }
        os.environ.pop("MELODI_HOSTING_CONFIG", None)
        os.environ.pop("MELODI_HOSTING_REQUIRED", None)

    def tearDown(self):
        for k, v in self._orig_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_disabled_when_no_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            policy = HostingPolicyManager.load(tmp)
            self.assertFalse(policy.enabled)
            self.assertEqual(policy.source, "none")
            for k in ALL_LOCK_KEYS:
                self.assertFalse(policy.is_locked(k))

    def test_minimal_root_hosting_json_activates_default_scaling_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "hosting.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"enabled": True}, f)

            policy = HostingPolicyManager.load(tmp)
            self.assertTrue(policy.enabled)
            self.assertEqual(policy.source, "root_json")
            self.assertEqual(policy.ui_mode, "readonly")
            # Default scaling locks = True
            for k in ("deployment_profile", "workers", "cache", "storage", "tasks", "database", "core_update"):
                self.assertTrue(policy.is_locked(k), f"Expected {k} to be locked by default")
            # Modularity & restart open by default
            for k in ("restart", "module_upload", "vendor_install", "backups"):
                self.assertFalse(policy.is_locked(k), f"Expected {k} to be open by default")

    def test_root_hosting_config_alias_and_env_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_alias = os.path.join(tmp, "hosting.config")
            with open(cfg_alias, "w", encoding="utf-8") as f:
                json.dump({"enabled": True, "provider": {"name": "AliasHost"}}, f)

            pol1 = HostingPolicyManager.load(tmp)
            self.assertEqual(pol1.source, "root_config")
            self.assertEqual(pol1.get_provider_name(), "AliasHost")

            ext_path = os.path.join(tmp, "external_policy.json")
            with open(ext_path, "w", encoding="utf-8") as f:
                json.dump({"enabled": True, "provider": {"name": "EnvHost"}, "ui_mode": "hidden"}, f)

            os.environ["MELODI_HOSTING_CONFIG"] = ext_path
            pol2 = HostingPolicyManager.load(tmp)
            self.assertEqual(pol2.source, "env_path")
            self.assertEqual(pol2.get_provider_name(), "EnvHost")
            self.assertEqual(pol2.ui_mode, "hidden")

    def test_fail_closed_on_invalid_json_or_empty_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "hosting.json")
            with open(p, "w", encoding="utf-8") as f:
                f.write("{invalid json!!")
            with self.assertRaises(HostingConfigError):
                HostingPolicyManager.load(tmp)

            with open(p, "w", encoding="utf-8") as f:
                f.write("   ")
            with self.assertRaises(HostingConfigError):
                HostingPolicyManager.load(tmp)

    def test_fail_closed_when_hosting_required_and_file_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["MELODI_HOSTING_REQUIRED"] = "1"
            with self.assertRaises(HostingConfigError):
                HostingPolicyManager.load(tmp)

            p = os.path.join(tmp, "hosting.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"enabled": False}, f)
            with self.assertRaises(HostingConfigError):
                HostingPolicyManager.load(tmp)

    def test_strict_fs_check_blocks_writable_files_and_allows_readonly(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "hosting.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"enabled": True, "strict_fs_check": True}, f)

            # Writable by current user -> must fail
            if os.geteuid() != 0:
                with self.assertRaises(HostingConfigError):
                    HostingPolicyManager.load(tmp)

                # Make hosting.json read-only (0444) -> must pass
                os.chmod(p, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
                try:
                    policy = HostingPolicyManager.load(tmp)
                    self.assertTrue(policy.enabled)
                    self.assertEqual(len(policy.fs_warnings), 0)
                finally:
                    os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)

    def test_security_malicious_in_memory_tampering_triggers_fail_closed(self):
        """Simule un module malveillant tentant de désactiver les verrous en mémoire."""
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "hosting.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({
                    "enabled": True,
                    "provider": {"name": "SecureHost"},
                    "locks": {"restart": False, "workers": True},
                }, f)

            policy = HostingPolicyManager.load(tmp)
            app = _make_fake_app(policy, root_dir=tmp)
            try:
                # 1. Mutation directe du mappingProxy -> TypeError
                with self.assertRaises(TypeError):
                    policy.locks["workers"] = False  # type: ignore[index]

                # 2. Mutation directe de l'attribut frozen -> FrozenInstanceError
                with self.assertRaises(Exception):
                    policy.enabled = False  # type: ignore[misc]

                # 3. Suppression à chaud du fichier hosting.json sur disque -> politique en mémoire intacte
                os.remove(p)
                self.assertTrue(is_hosting_locked(app, "workers"))
                self.assertFalse(is_hosting_locked(app, "restart"))

                # 4. Attaque par remplacement de app.hosting_policy = None -> détection + fail-closed!
                app.hosting_policy = None
                tampered = get_hosting_policy(app)
                self.assertEqual(tampered.source, "tamper_fail_closed")
                for k in ALL_LOCK_KEYS:
                    self.assertTrue(tampered.is_locked(k))

                # 5. Attaque par injection d'un faux objet HostingPolicy(enabled=False) -> fail-closed!
                app.hosting_policy = HostingPolicy(enabled=False)
                self.assertTrue(is_hosting_locked(app, "workers"))
                self.assertTrue(is_hosting_locked(app, "restart"))

                # 6. Attaque par object.__setattr__ sur le vrai objet -> sceau HMAC invalide -> fail-closed!
                app.hosting_policy = policy
                object.__setattr__(policy, "enabled", False)
                self.assertFalse(policy.verify_seal())
                tampered2 = get_hosting_policy(app)
                self.assertEqual(tampered2.source, "tamper_fail_closed")
                self.assertTrue(tampered2.is_locked("workers"))
            finally:
                unbind_hosting_policy(app)

    def test_restart_trigger_file_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, path_str = touch_restart_trigger_file(tmp, "tmp/restart.txt")
            self.assertTrue(ok)
            self.assertTrue(os.path.isfile(path_str))


class TestHostingModeAPIGuards(unittest.TestCase):
    def _run(self, coro):
        return asyncio.run(coro)

    def test_api_blocks_locked_scaling_and_allows_normal_settings(self):
        from base.controllers.api.settings import SettingsAPIController
        from base.controllers.api.modules import ModulesAPIController
        from base.controllers.api.hub import BaseHubAPIController
        from base.controllers.api.system import SystemAPIController
        from base.controllers.api.backups import BackupsAPIController

        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "hosting.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({
                    "enabled": True,
                    "provider": {"name": "TestHoster", "support_url": "https://support.example.com"},
                    "enforce": {"deployment_profile": "basic", "max_workers": 1},
                    "locks": {
                        "deployment_profile": True,
                        "workers": True,
                        "cache": True,
                        "storage": True,
                        "tasks": True,
                        "database": True,
                        "core_update": True,
                        "restart": False,
                        "module_upload": True,
                        "vendor_install": True,
                        "backups": True,
                    },
                }, f)

            policy = HostingPolicyManager.load(tmp)
            app = _make_fake_app(policy, root_dir=tmp)
            try:
                # 1. save_deployment_profile -> 403 HOSTING_LOCKED
                resp = _DummyResponse()
                req = _make_fake_request(app, json_body={"profile": "basic_plus"})
                with patch("base.controllers.api.settings.require_permission", lambda *a, **k: (lambda fn: fn)):
                    self._run(SettingsAPIController.save_deployment_profile.__wrapped__(req, resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["code"], "HOSTING_LOCKED")
                self.assertEqual(resp.payload["lock_key"], "deployment_profile")

                # 2. save_server_workers -> 403 HOSTING_LOCKED
                resp = _DummyResponse()
                req = _make_fake_request(app, json_body={"num_workers": 4})
                self._run(SettingsAPIController.save_server_workers.__wrapped__(req, resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["code"], "HOSTING_LOCKED")
                self.assertEqual(resp.payload["lock_key"], "workers")

                # 3. save_settings with cache / storage / tasks / database -> 403 HOSTING_LOCKED
                for payload, expected_lock in [
                    ({"mode_cache": "redis", "redis_host": "10.0.0.2"}, "cache"),
                    ({"mode_storage": "s3", "aws_bucket_name": "evil"}, "storage"),
                    ({"task_backend": "taskiq"}, "tasks"),
                    ({"db_pool_size": 50}, "database"),
                    ({"num_workers": 8}, "workers"),
                ]:
                    resp = _DummyResponse()
                    req = _make_fake_request(app, json_body=payload)
                    with patch("base.controllers.api.settings.SettingRepository"):
                        self._run(SettingsAPIController.save_settings.__wrapped__(req, resp))
                    self.assertEqual(resp.status_code, 403, f"Expected 403 for {payload}")
                    self.assertEqual(resp.payload["code"], "HOSTING_LOCKED")
                    self.assertEqual(resp.payload["lock_key"], expected_lock)

                # 4. save_settings with normal business key (org_name) -> ALLOWED (200)
                resp = _DummyResponse()
                req = _make_fake_request(app, json_body={"org_name": "Ma PME"})
                mock_repo = MagicMock()
                mock_repo.set_setting = AsyncMock()
                with patch("base.controllers.api.settings.SettingRepository", return_value=mock_repo):
                    self._run(SettingsAPIController.save_settings.__wrapped__(req, resp))
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(resp.payload["success"])

                # 5. Core update (upload & remote Hub) -> 403 HOSTING_LOCKED
                resp = _DummyResponse()
                req = _make_fake_request(app)
                self._run(ModulesAPIController.upload_core_to_update(req, resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["code"], "HOSTING_LOCKED")

                resp = _DummyResponse()
                req = _make_fake_request(app, json_body={"download_url": "https://example.com/core.zip"})
                self._run(BaseHubAPIController.update_remote_core_api(req, resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["code"], "HOSTING_LOCKED")

                # 6. Optional locks (module_upload, vendor_install, backups) -> 403 HOSTING_LOCKED
                resp = _DummyResponse()
                self._run(ModulesAPIController.upload_module_to_install(_make_fake_request(app), resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["lock_key"], "module_upload")

                resp = _DummyResponse()
                self._run(ModulesAPIController.vendor_install_api(_make_fake_request(app, json_body={"package_spec": "requests"}), resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["lock_key"], "vendor_install")

                resp = _DummyResponse()
                self._run(BackupsAPIController.create_backup.__wrapped__(_make_fake_request(app, json_body={"target_type": "core"}), resp))
                self.assertEqual(resp.status_code, 403)
                self.assertEqual(resp.payload["lock_key"], "backups")

                # 7. Restart is NOT locked (restart=False) -> allowed (200)
                resp = _DummyResponse()
                res = self._run(SystemAPIController.restart_server(_make_fake_request(app), resp))
                self.assertEqual(res[1], 200)

                # 8. get_hosting_policy_api returns public dict
                resp = _DummyResponse()
                self._run(SettingsAPIController.get_hosting_policy_api.__wrapped__(_make_fake_request(app), resp))
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(resp.payload["data"]["enabled"])
                self.assertEqual(resp.payload["data"]["provider"]["name"], "TestHoster")
            finally:
                unbind_hosting_policy(app)


if __name__ == "__main__":
    unittest.main()
