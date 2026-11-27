import unittest
from unittest.mock import MagicMock, AsyncMock

from core.routing import Request, Response
from base.controllers.api.themes import ThemesAPIController
from base.controllers.web.themes import ThemesWebController


class TestBaseAppearanceSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.module = MagicMock()
        self.module.app = self.app

    async def test_01_themes_api(self):
        """Vérifie l'endpoint /api/base/themes."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.type_request = "api"

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        theme_service_mock = MagicMock()
        theme_service_mock.get_all_themes = AsyncMock(return_value={
            "melodi": {"title": "Melodi Pro", "is_dark": False, "is_system": True, "tokens": {}},
            "dark": {"title": "Melodi Dark", "is_dark": True, "is_system": True, "tokens": {}}
        })
        theme_service_mock.get_org_theme = AsyncMock(return_value="melodi")
        theme_service_mock.get_disabled_themes = AsyncMock(return_value=set())

        with unittest.mock.patch("base.controllers.api.themes.ThemeService", return_value=theme_service_mock):
            data, status = await ThemesAPIController.get_themes(req, res)
            self.assertEqual(status, 200)
            self.assertTrue(data["success"])
            self.assertEqual(len(data["data"]), 2)
            self.assertEqual(data["org_theme"], "melodi")

    async def test_02_web_controller_serves_spa_shell(self):
        """Vérifie que ThemesWebController.admin_appearance sert la coquille SPA sans requêtes SQL directes."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.data_context = {}
        req.type_request = "web"

        base_mock = MagicMock()
        base_mock.inject_user_context = AsyncMock(return_value={})
        base_mock.t = MagicMock(return_value=None)
        self.app.module_manager.modules = {"base": base_mock}

        res = Response()
        res.set_module(self.module)
        res.global_template_context = {
            "user_is_authenticated": True,
            "current_user": {"username": "admin", "is_sudo": True}
        }

        html = await ThemesWebController.admin_appearance(req, res)
        self.assertIn('id="appearance-app"', html)
        self.assertIn('/static/base/spa/appearance/app.js', html)
        self.assertIn('id="tpl-appearance-themes"', html)
        self.assertIn('id="tpl-appearance-customize"', html)
        self.assertIn('id="tpl-appearance-languages"', html)
        self.assertIn('Apparence, Thèmes & Langues', html)


if __name__ == "__main__":
    unittest.main()
