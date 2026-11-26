import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from core.routing import Request, Response
from core.module.module_manager import ModuleManager
from base.controllers.api.hub import BaseHubAPIController
from base.controllers.api.modules import ModulesAPIController
from base.controllers.web.modules import ModulesWebController
from base.services.hub_client_service import DEFAULT_HUB_URL


def _make_zip_bytes(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return buf.getvalue()


class _DummyUploadFile:
    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self._data = data

    async def save(self, dest_path: str):
        with open(dest_path, "wb") as f:
            f.write(self._data)


class TestBaseUpdatesAndHubConfig(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.running_config = {"plateform": "linux"}
        self.module = MagicMock()
        self.module.app = self.app
        self.module.t = MagicMock(side_effect=lambda key, default=None, **kwargs: default or key)

    async def test_01_core_update_page_mobile_first_and_hub_config(self):
        """Vérifie que /admin/base/update sert l'app MelodiJS Mobile-First avec config Hub et sans lien mort."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.data_context = {}
        req.type_request = "web"

        base_mock = MagicMock()
        base_mock.inject_user_context = AsyncMock(return_value={})
        base_mock.t = MagicMock(side_effect=lambda key, default=None, **kwargs: default or key)
        self.app.module_manager.modules = {"base": base_mock}
        self.app.module_manager.get_module_infos = MagicMock(return_value={"version": "2.1.0"})

        res = Response()
        res.set_module(self.module)
        res.global_template_context = {
            "user_is_authenticated": True,
            "current_user": {"username": "admin", "is_sudo": True},
        }

        with patch("base.controllers.web.modules.HubClientService.get_hub_url", AsyncMock(return_value="https://hub.example.com")):
            html = await ModulesWebController.update(req, res)

        self.assertIn('id="core-update-app"', html)
        self.assertIn('id="tpl-core-update"', html)
        self.assertIn("core_update/app.js", html)
        self.assertIn("core_update/core_update.css", html)
        self.assertIn("/admin/base/settings/hub", html)
        self.assertIn('id="coreUpdateFileInput"', html)
        self.assertNotIn('id="coreHubUrlInput"', html)

    async def test_02_modules_updates_view_has_zip_upload_and_no_core_check(self):
        """Vérifie que /admin/base/modules#/updates n'affiche plus le Core et propose l'upload .ZIP + config Hub."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.data_context = {}
        req.type_request = "web"

        base_mock = MagicMock()
        base_mock.inject_user_context = AsyncMock(return_value={})
        base_mock.t = MagicMock(side_effect=lambda key, default=None, **kwargs: default or key)
        self.app.module_manager.modules = {"base": base_mock}

        res = Response()
        res.set_module(self.module)
        res.global_template_context = {
            "user_is_authenticated": True,
            "current_user": {"username": "admin", "is_sudo": True},
        }

        html = await ModulesWebController.admin_modules(req, res)
        start = html.index('id="tpl-modules-updates"')
        end = html.index('id="tpl-modules-vendor"')
        updates_tpl = html[start:end]

        self.assertNotIn("MELODI ERP Core Platform", updates_tpl)
        self.assertNotIn("runCoreUpdate", updates_tpl)
        self.assertIn('id="moduleUpdateZipInput"', updates_tpl)
        self.assertIn('id="moduleTargetSelect"', updates_tpl)
        self.assertIn("submitManualModuleUpdate", updates_tpl)
        self.assertIn("/admin/base/settings/hub", updates_tpl)
        self.assertNotIn('id="modulesHubUrlInput"', updates_tpl)

    async def test_03_hub_config_api_get_and_save(self):
        """Vérifie GET et POST /api/admin/base/hub/config (validation + sauvegarde + test connexion)."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.json = {}
        req.form = {}

        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

        with patch("base.controllers.api.hub.HubClientService.get_hub_url", AsyncMock(return_value=DEFAULT_HUB_URL)):
            data, status = await BaseHubAPIController.get_hub_config_api(req, res)
            self.assertEqual(status, 200)
            self.assertTrue(data["success"])
            self.assertEqual(data["hub_url"], DEFAULT_HUB_URL)
            self.assertEqual(data["default_hub_url"], DEFAULT_HUB_URL)

        # Invalid URL rejected
        req.json = {"hub_url": "ftp://invalid"}
        data, status = await BaseHubAPIController.save_hub_config_api(req, res)
        self.assertEqual(status, 400)
        self.assertFalse(data["success"])

        # Valid URL saved & connected
        req.json = {"hub_url": "https://custom.hub.local/"}
        with patch("base.controllers.api.hub.HubClientService.set_hub_url", AsyncMock(return_value="https://custom.hub.local")), \
             patch("base.controllers.api.hub.HubClientService.check_updates", AsyncMock(return_value={"status": "success"})):
            data, status = await BaseHubAPIController.save_hub_config_api(req, res)
            self.assertEqual(status, 200)
            self.assertTrue(data["success"])
            self.assertTrue(data["connected"])
            self.assertEqual(data["hub_url"], "https://custom.hub.local")

    async def test_04_upload_module_to_update_auto_detect_and_validation(self):
        """Vérifie l'upload ZIP de mise à jour module avec auto-détection et erreurs HTTP 400 propres."""
        with tempfile.TemporaryDirectory() as tmp:
            racine = Path(tmp)
            modules_dir = racine / "modules"
            storage_temp = racine / "storage" / "temp"
            storage_backups = racine / "storage" / "backups"
            for d in (modules_dir, storage_temp, storage_backups):
                d.mkdir(parents=True, exist_ok=True)

            # Créer un module déjà installé en v1.0.0
            existing_mod = modules_dir / "melodi_demo"
            existing_mod.mkdir(parents=True, exist_ok=True)
            (existing_mod / "infos.json").write_text(json.dumps({"name": "melodi_demo", "version": "1.0.0"}), encoding="utf-8")
            (existing_mod / "module.py").write_text("# v1\n", encoding="utf-8")

            mm = ModuleManager.__new__(ModuleManager)
            mm.list_modules_installs = ["base", "melodi_demo"]
            mm.isInstall = lambda name: (modules_dir / name).exists() if name else False
            mm.get_module_infos = lambda name: json.loads((modules_dir / name / "infos.json").read_text(encoding="utf-8")) if (modules_dir / name / "infos.json").exists() else None

            app = MagicMock()
            app.config = SimpleNamespace(
                PATH_DIR_RACINE=str(racine),
                PATH_DIR_MODULES=str(modules_dir),
                PATH_DIR_STORAGE_TEMP=str(storage_temp),
                PATH_DIR_STORAGE_BACKUPS=str(storage_backups),
            )
            app.module_manager = mm
            app.migration = MagicMock()
            app.migration._run_migrations_for_module = AsyncMock()
            app.vendor_manager = None
            app.reload = MagicMock()

            mod = MagicMock()
            mod.app = app

            res = MagicMock(spec=Response)
            res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

            # 1. Fichier manquant -> HTTP 400 propre
            req_empty = MagicMock(spec=Request)
            req_empty.app = app
            req_empty.module = mod
            req_empty.form = {}
            req_empty.files = {}
            data, status = await ModulesAPIController.upload_module_to_update(req_empty, res)
            self.assertEqual(status, 400)
            self.assertFalse(data["success"])

            # 2. Archive d'un module non installé sans module_name -> rejeté (require_existing=True)
            unknown_zip = _make_zip_bytes({
                "melodi_unknown/infos.json": json.dumps({"name": "melodi_unknown", "version": "1.0.0"}),
                "melodi_unknown/module.py": "# unknown\n",
            })
            req_unknown = MagicMock(spec=Request)
            req_unknown.app = app
            req_unknown.module = mod
            req_unknown.form = {"allow_backup": "false", "allow_upgrade": "false"}
            req_unknown.files = {"file": _DummyUploadFile("melodi_unknown.zip", unknown_zip)}
            data, status = await ModulesAPIController.upload_module_to_update(req_unknown, res)
            self.assertEqual(status, 400)
            self.assertFalse(data["success"])
            self.assertIn("n'est pas installé", data["error"])

            # 3. Archive v1.1.0 du module installé sans module_name -> auto-détection + mise à jour réussie
            update_zip = _make_zip_bytes({
                "melodi_demo/infos.json": json.dumps({"name": "melodi_demo", "version": "1.1.0"}),
                "melodi_demo/module.py": "# v1.1\n",
            })
            req_ok = MagicMock(spec=Request)
            req_ok.app = app
            req_ok.module = mod
            req_ok.form = {"allow_backup": "false", "allow_upgrade": "false"}
            req_ok.files = {"file": _DummyUploadFile("melodi_demo_v1.1.0.zip", update_zip)}
            data, status = await ModulesAPIController.upload_module_to_update(req_ok, res)
            self.assertEqual(status, 200, f"Unexpected error: {data}")
            self.assertTrue(data["success"])
            updated_infos = json.loads((existing_mod / "infos.json").read_text(encoding="utf-8"))
            self.assertEqual(updated_infos["version"], "1.1.0")
            app.reload.assert_called_once()


if __name__ == "__main__":
    unittest.main()
