import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

from core.routing import Request, Response
from base.services.backup_service import BackupService
from base.services.server_status_service import ServerStatusService
from base.controllers.api.backups import BackupsAPIController
from base.controllers.api.system_status import SystemStatusAPIController
from base.controllers.web.system_status import SystemStatusWebController


class TestBackupAndServerStatus(unittest.IsolatedAsyncioTestCase):

    def _create_response(self):
        resp = MagicMock(spec=Response)
        resp.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))
        resp.render_page = AsyncMock(side_effect=lambda page: page)
        return resp

    async def test_01_module_backup_rollback_and_rollforward(self):
        """Vérifie création de sauvegarde, rollback v2 -> v1, puis roll-forward v1 -> v2 via snapshot de sécurité."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_dir = root / "modules" / "demo_mod"
            mod_dir.mkdir(parents=True)
            (mod_dir / "infos.json").write_text(json.dumps({"name": "demo_mod", "version": "1.0.0"}), encoding="utf-8")
            (mod_dir / "module.py").write_text("VERSION = '1.0.0'\n", encoding="utf-8")

            svc = BackupService(root_dir=root)
            b1 = await svc.create_module_backup("demo_mod", note="Stable v1", created_by="tester")
            self.assertEqual(b1["version"], "1.0.0")
            self.assertTrue(b1["sha256"])

            # Simulation d'une mise à jour vers v2.0.0
            (mod_dir / "infos.json").write_text(json.dumps({"name": "demo_mod", "version": "2.0.0"}), encoding="utf-8")
            (mod_dir / "module.py").write_text("VERSION = '2.0.0'\n", encoding="utf-8")

            # Rollback vers v1.0.0 (crée automatiquement une sauvegarde de sécurité de v2.0.0)
            res_rb = await svc.restore_backup(b1["backup_id"], create_safety_backup=True, created_by="tester")
            self.assertTrue(res_rb["success"])
            self.assertEqual(res_rb["restored_version"], "1.0.0")
            self.assertIsNotNone(res_rb["safety_backup_id"])
            self.assertIn("1.0.0", (mod_dir / "module.py").read_text(encoding="utf-8"))

            # Roll-forward vers v2.0.0 en restaurant la sauvegarde de sécurité
            res_rf = await svc.restore_backup(res_rb["safety_backup_id"], create_safety_backup=False, created_by="tester")
            self.assertTrue(res_rf["success"])
            self.assertEqual(res_rf["restored_version"], "2.0.0")
            self.assertIn("2.0.0", (mod_dir / "module.py").read_text(encoding="utf-8"))

            # Épinglage et protection contre suppression
            pinned = svc.toggle_pin(b1["backup_id"])
            self.assertTrue(pinned["pinned"])
            with self.assertRaises(PermissionError):
                svc.delete_backup(b1["backup_id"])

            svc.toggle_pin(b1["backup_id"])
            self.assertTrue(svc.delete_backup(b1["backup_id"]))

    async def test_02_database_backup_uses_pgpassword_env(self):
        """Vérifie que create_database_backup passe PGPASSWORD par env et compresse en .sql.gz."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_dir = root / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "core_db_conf.config").write_text(
                json.dumps({"db_host": "127.0.0.1", "db_port": "5432", "db_user": "melodi", "db_password": "secret", "db_name": "melodidb"}),
                encoding="utf-8",
            )

            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"-- SQL DUMP\nSELECT 1;\n", b""))

            with patch("shutil.which", return_value="/usr/bin/pg_dump"), \
                 patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)) as mock_exec:
                svc = BackupService(root_dir=root)
                manifest = await svc.create_database_backup(note="Dump test", created_by="admin")
                self.assertEqual(manifest["target_type"], "database")
                self.assertTrue(manifest["filename"].endswith(".sql.gz"))

                args, kwargs = mock_exec.call_args
                self.assertNotIn("secret", " ".join(str(a) for a in args))
                self.assertEqual(kwargs["env"].get("PGPASSWORD"), "secret")

    async def test_03_server_status_service_with_psutil(self):
        """Vérifie la collecte complète des métriques serveur via psutil."""
        svc = ServerStatusService(app=None)
        status = await svc.get_status()

        for key in ("cpu", "memory", "storage", "network", "uptime", "database", "runtime"):
            self.assertIn(key, status)

        self.assertGreaterEqual(status["cpu"]["cores_logical"], 1)
        self.assertGreater(status["memory"]["total_bytes"], 0)
        self.assertGreater(status["memory"]["process_rss_bytes"], 0)
        self.assertGreater(status["storage"]["total_bytes"], 0)
        self.assertIn("erp_total_bytes", status["storage"])
        self.assertIn("backups_bytes", status["storage"])
        self.assertTrue(status["runtime"]["python_version"])
        self.assertIsInstance(status["network"]["interfaces"], list)

    async def test_04_api_and_web_controllers(self):
        """Vérifie SystemStatusAPIController, SystemStatusWebController et BackupsAPIController."""
        req = MagicMock(spec=Request)
        req.app = MagicMock()
        req.app.db = None
        req.app.running_config = {"port": 3000, "env": "dev", "workers": 1}
        req.app.module_manager = MagicMock(modules={})
        req.query = {}
        req.json = {}
        req.user = MagicMock(username="gaetant")

        resp = self._create_response()
        data, code = await SystemStatusAPIController.get_status(req, resp)
        self.assertEqual(code, 200)
        self.assertTrue(data["success"])
        self.assertIn("cpu", data["data"])

        resp_web = self._create_response()
        page = await SystemStatusWebController.index(req, resp_web)
        self.assertIsNotNone(page)

        resp_b = self._create_response()
        b_data, b_code = await BackupsAPIController.list_backups(req, resp_b)
        self.assertEqual(b_code, 200)
        self.assertTrue(b_data["success"])
