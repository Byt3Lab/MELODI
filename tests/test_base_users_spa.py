import unittest
from unittest.mock import MagicMock, AsyncMock

from core.routing import Request, Response
from base.controllers.api.users import UsersAPIController
from base.controllers.web.admin import AdminWebController


class TestBaseUsersSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

    def test_01_serialize_user(self):
        """Vérifie la sérialisation propre d'un compte utilisateur pour l'API REST."""
        mock_user = MagicMock()
        mock_user.user_id = "u-1"
        mock_user.username = "johndoe"
        mock_user.is_active = True
        mock_user.is_sudo = False
        mock_user.is_person = True
        mock_user.created_at = None
        mock_user.first_name = "John"
        mock_user.last_name = "Doe"
        mock_user.email = "john@example.com"
        mock_user.phone = "+33611223344"
        mock_user.contact = None

        data = UsersAPIController._serialize_user(mock_user, role_names=["Vendeur"])
        self.assertEqual(data["user_id"], "u-1")
        self.assertEqual(data["username"], "johndoe")
        self.assertEqual(data["display_name"], "John Doe")
        self.assertEqual(data["email"], "john@example.com")
        self.assertEqual(data["phone"], "+33611223344")
        self.assertEqual(data["roles"], ["Vendeur"])
        self.assertTrue(data["is_active"])

    async def test_02_create_user_api(self):
        """Vérifie la création d'un utilisateur 100% autonome sans contact ni agence."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.type_request = "api"
        req.json = {
            "username": "newuser",
            "password": "Password123!",
            "first_name": "Alice",
            "last_name": "Smith",
            "email": "alice@example.com",
            "phone": "+237600000000",
            "role_ids": ["r-admin"],
            "is_active": True,
            "is_person": True,
        }

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        user_repo_mock = MagicMock()
        user_repo_mock.get_user_by_username = AsyncMock(return_value=None)
        user_repo_mock.create_user = AsyncMock(return_value=MagicMock(user_id="u-new", username="newuser"))

        role_repo_mock = MagicMock()
        role_repo_mock.set_user_roles = AsyncMock()

        with unittest.mock.patch("base.controllers.api.users.UserRepository", return_value=user_repo_mock), \
             unittest.mock.patch("base.controllers.api.users.RoleRepository", return_value=role_repo_mock):
            data, status = await UsersAPIController.create_user(req, res)
            self.assertEqual(status, 201)
            self.assertTrue(data["success"])
            user_repo_mock.create_user.assert_awaited_once()
            role_repo_mock.set_user_roles.assert_awaited_once()

    async def test_03_get_sessions_api(self):
        """Vérifie l'endpoint /api/base/sessions."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.client_ip = "127.0.0.1"
        req.headers = {"User-Agent": "Mozilla/5.0"}
        req.type_request = "api"

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        data, status = await UsersAPIController.get_sessions(req, res)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 1)
        self.assertEqual(data["data"][0]["user"], "admin")

    async def test_04_web_controller_serves_spa_shell(self):
        """Vérifie que AdminWebController.admin_users sert la coquille SPA sans requêtes SQL directes."""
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

        html = await AdminWebController.admin_users(req, res)
        self.assertIn('id="users-app"', html)
        self.assertIn('/static/base/spa/users/app.js', html)
        self.assertIn('id="tpl-users-list"', html)
        self.assertIn('id="tpl-user-form"', html)
        self.assertIn('id="tpl-roles-list"', html)
        self.assertIn('id="tpl-sessions-list"', html)
        self.assertIn('id="tpl-activity-logs"', html)
        self.assertIn('Gestion des Utilisateurs', html)


if __name__ == "__main__":
    unittest.main()
