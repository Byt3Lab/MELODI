import unittest
from unittest.mock import MagicMock, AsyncMock

from core.routing import Request, Response
from base.controllers.api.modules import ModulesAPIController
from base.controllers.web.modules import ModulesWebController


class TestBaseModulesSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.module = MagicMock()
        self.module.app = self.app

    async def test_01_modules_api(self):
        """Vérifie l'endpoint /api/base/modules."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.type_request = "api"

        self.app.module_manager.list_modules = MagicMock(return_value=[
            {"name": "base", "is_active": True, "version": "1.0.0"},
            {"name": "melodi_invoicing", "is_active": True, "version": "1.0.0"}
        ])

        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

        data, status = await ModulesAPIController.admin_modules_api(req, res)
        self.assertEqual(status, 200)
        self.assertEqual(len(data["modules"]), 2)
        self.assertEqual(data["modules_len"], 2)

    async def test_02_web_controller_serves_spa_shell(self):
        """Vérifie que ModulesWebController.admin_modules sert la coquille SPA sans requêtes SQL directes."""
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

        html = await ModulesWebController.admin_modules(req, res)
        self.assertIn('id="modules-app"', html)
        self.assertIn('/static/base/spa/modules/app.js', html)
        self.assertIn('/static/base/spa/modules/modules.css', html)
        self.assertIn('id="tpl-modules-installed"', html)
        self.assertIn('id="tpl-modules-marketplace"', html)
        self.assertIn('id="tpl-modules-updates"', html)
        self.assertIn('id="tpl-modules-relations"', html)
        self.assertIn('modules-view-switcher', html)
        self.assertIn('modules-toast-container', html)
        self.assertIn('Gestion des Modules', html)


if __name__ == "__main__":
    unittest.main()
