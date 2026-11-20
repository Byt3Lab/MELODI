import unittest
from unittest.mock import MagicMock, AsyncMock

from core.routing import Request, Response
from base.controllers.api.settings import SettingsAPIController
from base.controllers.web.settings import SettingsWebController


class TestBaseSettingsSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.module = MagicMock()
        self.module.app = self.app
        self.module.t = MagicMock(return_value=None)

    async def test_01_get_settings_api(self):
        """Vérifie l'endpoint /api/base/settings."""
        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module
        req.type_request = "api"
        req.get_session = MagicMock(return_value={"is_sudo": True})
        req.data_context = {}

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        setting_repo_mock = MagicMock()
        setting_repo_mock.get_all_settings = AsyncMock(return_value={"org_name": "Test ERP", "org_currency": "EUR"})
        
        with unittest.mock.patch("base.controllers.api.settings.SettingRepository", return_value=setting_repo_mock):
            data, status = await SettingsAPIController.get_settings(req, res)
            self.assertEqual(status, 200)
            self.assertTrue(data["success"])
            self.assertEqual(data["data"]["org_name"], "Test ERP")
            self.assertEqual(data["data"]["org_currency"], "EUR")

    async def test_02_get_services_status_api(self):
        """Vérifie l'endpoint /api/base/settings/services."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.type_request = "api"

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        setting_repo_mock = MagicMock()
        setting_repo_mock.get_all_settings = AsyncMock(return_value={})

        with unittest.mock.patch("base.controllers.api.settings.SettingRepository", return_value=setting_repo_mock):
            data, status = await SettingsAPIController.get_services_status(req, res)
            self.assertEqual(status, 200)
            self.assertTrue(data["success"])
            self.assertGreaterEqual(len(data["data"]), 2)

    async def test_03_web_controller_serves_spa_shell(self):
        """Vérifie que SettingsWebController.admin_settings sert la coquille SPA sans requêtes SQL directes."""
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
            "current_user": {"username": "admin", "is_sudo": True}
        }

        html = await SettingsWebController.admin_settings(req, res)
        self.assertIn('id="settings-app"', html)
        self.assertIn('/static/base/spa/settings/app.js', html)
        self.assertIn('id="tpl-settings-general"', html)
        self.assertIn('id="tpl-settings-services"', html)
        self.assertIn('id="tpl-settings-cache"', html)
        self.assertNotIn('id="tpl-settings-storage"', html)
        self.assertNotIn('id="tpl-settings-hub"', html)
        self.assertNotIn('id="tpl-settings-email"', html)
        self.assertNotIn('id="tpl-settings-org"', html)
        self.assertIn('Paramètres Système', html)


if __name__ == "__main__":
    unittest.main()
