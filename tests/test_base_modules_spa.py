import unittest
from unittest.mock import MagicMock, AsyncMock

from core.routing import Request, Response
from core.module.module_manager import ModuleManager
from base.controllers.api.modules import ModulesAPIController
from base.controllers.web.modules import ModulesWebController


class TestBaseModulesSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.module = MagicMock()
        self.module.app = self.app

    async def test_01_modules_api(self):
        """Vérifie l'endpoint /api/base/modules et l'extraction du namespace éditeur."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.type_request = "api"

        self.app.module_manager.list_modules = MagicMock(return_value=[
            {"name": "base", "is_active": True, "version": "1.0.0"},
            {"name": "melodi_invoicing", "is_active": True, "version": "1.0.0"},
            {"name": "byt3lab_suku", "is_active": True, "version": "2.0.0"},
        ])

        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

        data, status = await ModulesAPIController.admin_modules_api(req, res)
        self.assertEqual(status, 200)
        self.assertEqual(len(data["modules"]), 3)
        self.assertEqual(data["modules_len"], 3)

        by_name = {m["name"]: m for m in data["modules"]}
        self.assertEqual(by_name["base"]["publisher"], "melodi")
        self.assertEqual(by_name["base"]["short_name"], "base")
        self.assertFalse(by_name["base"]["is_namespaced"])

        self.assertEqual(by_name["melodi_invoicing"]["publisher"], "melodi")
        self.assertEqual(by_name["melodi_invoicing"]["short_name"], "invoicing")
        self.assertTrue(by_name["melodi_invoicing"]["is_namespaced"])

        self.assertEqual(by_name["byt3lab_suku"]["publisher"], "byt3lab")
        self.assertEqual(by_name["byt3lab_suku"]["short_name"], "suku")
        self.assertTrue(by_name["byt3lab_suku"]["is_namespaced"])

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
        self.assertIn('filterPublisher', html)
        self.assertIn('module-publisher-badge', html)
        self.assertIn('Gestion des Modules', html)

    def test_03_module_namespace_parsing_and_validation(self):
        """Vérifie le parsing et la validation stricte editeur_nom (sauf base)."""
        self.assertEqual(
            ModuleManager.parse_module_namespace("melodi_sale"),
            {"publisher": "melodi", "short_name": "sale", "is_namespaced": True},
        )
        self.assertEqual(
            ModuleManager.parse_module_namespace("byt3lab_suku"),
            {"publisher": "byt3lab", "short_name": "suku", "is_namespaced": True},
        )
        self.assertEqual(
            ModuleManager.parse_module_namespace("melodi_assets_management"),
            {"publisher": "melodi", "short_name": "assets_management", "is_namespaced": True},
        )
        self.assertEqual(
            ModuleManager.parse_module_namespace("base"),
            {"publisher": None, "short_name": "base", "is_namespaced": False},
        )

        mgr = ModuleManager.__new__(ModuleManager)
        self.assertTrue(mgr.is_valid_module_name("base"))
        self.assertTrue(mgr.is_valid_module_name("melodi_sale"))
        self.assertTrue(mgr.is_valid_module_name("byt3lab_suku"))
        self.assertTrue(mgr.is_valid_module_name("byt3lab_soko"))
        self.assertTrue(mgr.is_valid_module_name("melodi_assets_management"))
        self.assertFalse(mgr.is_valid_module_name("suku"))
        self.assertFalse(mgr.is_valid_module_name("soko"))
        self.assertFalse(mgr.is_valid_module_name("Melodi_Sale"))
        self.assertFalse(mgr.is_valid_module_name("byt3lab-suku"))


if __name__ == "__main__":
    unittest.main()
