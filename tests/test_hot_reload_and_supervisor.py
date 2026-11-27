import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from core.application import Application
from base.controllers.api.system import SystemAPIController
from scripts import start


class TestMiniSupervisor(unittest.TestCase):
    def test_generate_boot_identity_is_strictly_monotonic(self):
        ts1, id1 = start.generate_boot_identity(0)
        ts2, id2 = start.generate_boot_identity(ts1)
        self.assertGreater(ts2, ts1)
        self.assertNotEqual(id1, id2)
        self.assertTrue(id1.startswith(f"{ts1}-"))
        self.assertTrue(id2.startswith(f"{ts2}-"))
        self.assertGreater(id2, id1)

    def test_supervisor_restarts_on_exit_code_42_with_new_boot_id(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            seen_envs = []

            def fake_run(cmd, cwd=None, env=None):
                seen_envs.append(dict(env))
                if len(seen_envs) == 1:
                    return MagicMock(returncode=start.RESTART_EXIT_CODE)
                return MagicMock(returncode=0)

            with patch("core.PATH_DIR_RACINE", tmpdir), patch(
                "scripts.start.subprocess.run", side_effect=fake_run
            ):
                start.start_server("0.0.0.0", 3000, "dev", "linux", "melodi")

            self.assertEqual(len(seen_envs), 2)
            self.assertNotEqual(seen_envs[0]["MELODI_BOOT_ID"], seen_envs[1]["MELODI_BOOT_ID"])
            self.assertGreater(int(seen_envs[1]["MELODI_BOOT_TS"]), int(seen_envs[0]["MELODI_BOOT_TS"]))

    def test_supervisor_restarts_on_flag_file_and_cleans_it(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            flag_path = start.get_restart_flag_path(tmpdir)
            calls = []

            def fake_run(cmd, cwd=None, env=None):
                calls.append(env["MELODI_BOOT_ID"])
                if len(calls) == 1:
                    flag_path.parent.mkdir(parents=True, exist_ok=True)
                    flag_path.write_text("restart", encoding="utf-8")
                return MagicMock(returncode=0)

            with patch("core.PATH_DIR_RACINE", tmpdir), patch(
                "scripts.start.subprocess.run", side_effect=fake_run
            ):
                start.start_server("0.0.0.0", 3000, "prod", "linux", "melodi")

            self.assertEqual(len(calls), 2)
            self.assertFalse(flag_path.exists())
            self.assertNotEqual(calls[0], calls[1])

    def test_supervisor_stops_normally_on_zero_without_flag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("core.PATH_DIR_RACINE", tmpdir), patch(
                "scripts.start.subprocess.run", return_value=MagicMock(returncode=0)
            ) as mock_run:
                start.start_server("0.0.0.0", 3000, "dev", "windows", "melodi")

            mock_run.assert_called_once()

    def test_docker_platform_handles_sigterm_and_propagates_terminate(self):
        import signal
        import subprocess as sp

        with tempfile.TemporaryDirectory() as tmpdir:
            registered_handlers = {}
            seen_envs = []

            def fake_signal(sig, handler):
                prev = registered_handlers.get(sig, signal.SIG_DFL)
                registered_handlers[sig] = handler
                return prev

            class FakePopen:
                def __init__(self, cmd, cwd=None, env=None):
                    seen_envs.append(dict(env))
                    self.terminated = False
                    self.wait_calls = 0

                def poll(self):
                    return None if not self.terminated else -15

                def terminate(self):
                    self.terminated = True

                def kill(self):
                    self.terminated = True

                def wait(self, timeout=None):
                    self.wait_calls += 1
                    if self.wait_calls == 1:
                        # Simulate Docker sending SIGTERM to PID 1 while child is running
                        registered_handlers[signal.SIGTERM](signal.SIGTERM, None)
                        raise sp.TimeoutExpired(cmd="hypercorn", timeout=timeout)
                    return -15

            fake_procs = []

            def popen_factory(cmd, cwd=None, env=None):
                p = FakePopen(cmd, cwd=cwd, env=env)
                fake_procs.append(p)
                return p

            with patch("core.PATH_DIR_RACINE", tmpdir), patch(
                "scripts.start.signal.signal", side_effect=fake_signal
            ), patch("scripts.start.subprocess.Popen", side_effect=popen_factory):
                start.start_server("0.0.0.0", 5000, "prod", "docker", "melodi_app")

            self.assertEqual(len(fake_procs), 1)
            self.assertTrue(fake_procs[0].terminated)
            self.assertEqual(seen_envs[0]["MELODI_SUPERVISED_BY_STARTER"], "1")

    def test_install_service_auto_restart_only_when_supervised(self):
        from base.services.install_service import InstallService

        mod = MagicMock()
        mod.app = MagicMock()
        mod.app.schedule_restart = MagicMock()
        svc = InstallService(mod)

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MELODI_SUPERVISED_BY_STARTER", None)
            self.assertFalse(svc._schedule_auto_restart_if_supervised(delay=0.1))
            mod.app.schedule_restart.assert_not_called()

        with patch.dict(os.environ, {"MELODI_SUPERVISED_BY_STARTER": "1"}):
            self.assertTrue(svc._schedule_auto_restart_if_supervised(delay=0.1))
            mod.app.schedule_restart.assert_called_once_with(delay=0.1)


class TestApplicationHotReloadAndRestart(unittest.TestCase):
    def _make_bare_app(self, tmpdir: str) -> Application:
        app = Application.__new__(Application)
        app.boot_ts = 1700000000000
        app.boot_id = "1700000000000-abcd1234"
        app.booted_mode = "normal"
        app._local_config_version = "1"
        app._last_config_check = 0.0
        app._config_check_interval = 3.0
        app._soft_reload_lock = None
        app._restarting = False
        app.config = MagicMock()
        app.config.PATH_DIR_RACINE = tmpdir
        app.db = MagicMock()
        app.db.close_engine = AsyncMock()
        app.storage = MagicMock()
        app.storage.reload_backend = MagicMock()
        app.mail_service = MagicMock()
        app.mail_service.reload_providers = MagicMock()
        app.hook_manager = MagicMock()
        app.hook_manager.event = MagicMock()
        app.hook_manager.event.background_tasks = set()
        return app

    def test_init_reads_boot_id_and_ts_from_env(self):
        with patch.dict(
            os.environ,
            {"MELODI_BOOT_ID": "1799999999999-deadbeef", "MELODI_BOOT_TS": "1799999999999"},
        ), patch.object(Application, "_init_components", return_value=None):
            app = Application.__new__(Application)
            app.init()
            self.assertEqual(app.boot_id, "1799999999999-deadbeef")
            self.assertEqual(app.boot_ts, 1799999999999)

    def test_cleanup_closes_db_engine(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = self._make_bare_app(tmpdir)
            asyncio.run(app.cleanup())
            app.db.close_engine.assert_awaited_once()

    def test_soft_reload_refreshes_org_backends_and_rbac_without_broadcast(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = self._make_bare_app(tmpdir)
            app.inject_org_settings = AsyncMock()
            app.init_rbac_cache = AsyncMock()
            app.get_config_db = AsyncMock(return_value="42")

            res = asyncio.run(app.soft_reload())

            app.inject_org_settings.assert_awaited_once()
            app.storage.reload_backend.assert_called_once()
            app.mail_service.reload_providers.assert_called_once()
            app.init_rbac_cache.assert_awaited_once_with(broadcast=False)
            self.assertEqual(app._local_config_version, "42")
            self.assertEqual(res["status"], "reloaded")

    def test_before_request_skips_static_and_throttles_and_reloads_on_change(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = self._make_bare_app(tmpdir)
            app.get_config_db = AsyncMock(return_value="2")
            app.soft_reload = AsyncMock()

            async def _run():
                # 1. Static path should be ignored completely
                fake_req = MagicMock(path="/static/base/app.css")
                with patch("quart.request", fake_req):
                    await app._check_config_version_before_request()
                app.get_config_db.assert_not_awaited()
                app.soft_reload.assert_not_awaited()

                # 2. Normal path triggers DB check and soft_reload because "2" != "1"
                fake_req.path = "/api/admin/users"
                with patch("quart.request", fake_req):
                    await app._check_config_version_before_request()
                app.get_config_db.assert_awaited_once()
                app.soft_reload.assert_awaited_once()

                # 3. Immediate second request is throttled (no extra DB call)
                with patch("quart.request", fake_req):
                    await app._check_config_version_before_request()
                self.assertEqual(app.get_config_db.await_count, 1)

            asyncio.run(_run())

    def test_schedule_restart_creates_flag_and_invokes_restart_after_delay(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = self._make_bare_app(tmpdir)
            app._perform_process_restart = MagicMock()

            async def _run():
                res = app.schedule_restart(delay=0.01)
                self.assertEqual(res["status"], "restarting")
                self.assertEqual(res["boot_id"], app.boot_id)
                self.assertTrue((Path(tmpdir) / "storage" / ".restart_requested").exists())
                await asyncio.sleep(0.05)
                app._perform_process_restart.assert_called_once()

            asyncio.run(_run())

    def test_system_api_ping_and_restart_and_soft_reload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = self._make_bare_app(tmpdir)
            app.config.is_installed.return_value = True
            app.config.is_finish_install.return_value = False
            app.config.PROCESS_MANAGER_ENABLED = "true"
            app.schedule_restart = MagicMock(return_value={"status": "restarting", "boot_id": app.boot_id, "boot_ts": app.boot_ts})
            app.soft_reload = AsyncMock(return_value={"status": "reloaded", "config_version": "2"})
            app.bump_config_version = AsyncMock(return_value="2")

            req = MagicMock()
            req.app = app
            resp = MagicMock()
            resp.render_json = lambda data: data

            async def _run():
                ping_data, ping_code = await SystemAPIController.ping(req, resp)
                self.assertEqual(ping_code, 200)
                self.assertEqual(ping_data["boot_id"], app.boot_id)
                self.assertEqual(ping_data["boot_ts"], app.boot_ts)
                self.assertEqual(ping_data["config_version"], "1")

                restart_data, restart_code = await SystemAPIController.restart_server(req, resp)
                self.assertEqual(restart_code, 200)
                self.assertEqual(restart_data["status"], "restarting")
                app.schedule_restart.assert_called_once()

                soft_data, soft_code = await SystemAPIController.soft_reload_server(req, resp)
                self.assertEqual(soft_code, 200)
                self.assertEqual(soft_data["status"], "reloaded")
                self.assertEqual(soft_data["config_version"], "2")

                # Disabled process manager returns 400
                app.config.PROCESS_MANAGER_ENABLED = "false"
                err_data, err_code = await SystemAPIController.restart_server(req, resp)
                self.assertEqual(err_code, 400)
                self.assertEqual(err_data["status"], "error")

            asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
