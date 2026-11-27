import unittest
from unittest.mock import MagicMock, AsyncMock

from core.routing import Request, Response
from modules.melodi_branches.controllers.api import BranchesAPIController
from modules.melodi_branches.controllers.web import BranchesWebController


class TestBaseBranchesSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

        type_mock = MagicMock()
        type_mock.slug = "hq"
        type_mock.name = "Siège Social"
        type_mock.description = "Direction générale"
        self.app.get_branch_types = MagicMock(return_value=[type_mock])

    def test_01_serialize_branch(self):
        """Vérifie la sérialisation REST d'une succursale."""
        cat_mock = MagicMock()
        cat_mock.slug = "hq"
        cat_mock.name = "Siège Social"

        mock_branch = MagicMock()
        mock_branch.branch_id = "b-1"
        mock_branch.code = "HQ-PARIS"
        mock_branch.name = "Siège Paris"
        mock_branch.description = "Bureau principal"
        mock_branch.parent_branch_id = None
        mock_branch.manager_contact_id = "c-1"
        mock_branch.email = "hq@melodi.local"
        mock_branch.phone = "+33100000000"
        mock_branch.country = "France"
        mock_branch.state = "Île-de-France"
        mock_branch.city = "Paris"
        mock_branch.city_id = None
        mock_branch.zone_id = None
        mock_branch.zip_code = "75001"
        mock_branch.street = "1 rue de la Paix"
        mock_branch.street2 = None
        mock_branch.currency_code = "EUR"
        mock_branch.timezone = "Europe/Paris"
        mock_branch.is_active = True
        mock_branch.categories = [cat_mock]
        mock_branch.created_at = None
        mock_branch.updated_at = None

        data = BranchesAPIController._serialize_branch(mock_branch, full=True)
        self.assertEqual(data["branch_id"], "b-1")
        self.assertEqual(data["code"], "HQ-PARIS")
        self.assertEqual(data["name"], "Siège Paris")
        self.assertEqual(data["currency_code"], "EUR")
        self.assertTrue(data["is_active"])
        self.assertEqual(len(data["categories"]), 1)
        self.assertEqual(data["types_list"], ["hq"])

    async def test_02_get_types_api(self):
        """Vérifie l'endpoint /api/base/branches/types."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.type_request = "api"

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        data, status = await BranchesAPIController.get_types(req, res)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 1)
        self.assertEqual(data["data"][0]["slug"], "hq")

    async def test_03_web_controller_serves_spa_shell(self):
        """Vérifie que BranchesWebController.admin_branches sert la coquille SPA sans requêtes SQL directes."""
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

        html = await BranchesWebController.admin_branches(req, res)
        self.assertIn('id="branches-app"', html)
        self.assertIn('/static/base/spa/branches/app.js', html)
        self.assertIn('id="tpl-branches-list"', html)
        self.assertIn('id="tpl-branch-form"', html)
        self.assertIn('id="tpl-branch-detail"', html)
        self.assertIn('id="tpl-branch-geo"', html)
        self.assertIn('Gestion des Agences', html)


if __name__ == "__main__":
    unittest.main()
