import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from core.utils.jwt import JwtUtils, get_secret_key
from base.middlewares import jwt_auth_middleware
from base.controllers.api.auth import AuthAPIController


class TestJwtAuthentication(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_jwt_encode_decode(self):
        payload = {"user_id": "usr_123", "username": "alice", "is_sudo": False}
        token = JwtUtils.encode(payload, expires_in_hours=2)
        self.assertIsInstance(token, str)

        decoded = JwtUtils.decode(token)
        self.assertIsNotNone(decoded)
        self.assertEqual(decoded["user_id"], "usr_123")
        self.assertEqual(decoded["username"], "alice")
        self.assertIn("exp", decoded)

    def test_jwt_tampered_token_rejected(self):
        payload = {"user_id": "usr_123"}
        token = JwtUtils.encode(payload)
        tampered_token = token[:-5] + "XXXXX"
        self.assertIsNone(JwtUtils.decode(tampered_token))

    def test_jwt_expired_token_rejected(self):
        payload = {"user_id": "usr_123"}
        expired_token = JwtUtils.encode(payload, expires_in_hours=-1)
        self.assertIsNone(JwtUtils.decode(expired_token))

    def test_jwt_login_api_success(self):
        async def run_test():
            request = MagicMock()
            request.method = "POST"
            request.json = {"username": "admin", "password": "securepassword"}
            request.module = MagicMock()

            response = MagicMock()
            response.render_json.side_effect = lambda data, status_code=200: (data, status_code)

            mock_user = {
                "user_id": "usr_admin",
                "username": "admin",
                "is_sudo": True
            }

            with patch("base.controllers.api.auth.UserService") as mock_user_service_cls:
                mock_service = mock_user_service_cls.return_value
                mock_service.authenticate = AsyncMock(return_value=mock_user)

                res, status = await AuthAPIController.jwt_login_api(request, response)
                self.assertEqual(status, 200)
                self.assertIn("token", res)
                self.assertEqual(res["message"], "Login successful")

                decoded = JwtUtils.decode(res["token"])
                self.assertIsNotNone(decoded)
                self.assertEqual(decoded["user_id"], "usr_admin")
                self.assertEqual(decoded["username"], "admin")

        self.loop.run_until_complete(run_test())

    def test_jwt_login_api_failure(self):
        async def run_test():
            request = MagicMock()
            request.method = "POST"
            request.json = {"username": "wrong_user", "password": "wrong_password"}
            request.module = MagicMock()

            response = MagicMock()
            response.render_json.side_effect = lambda data, status_code=401: (data, status_code)

            with patch("base.controllers.api.auth.UserService") as mock_user_service_cls:
                mock_service = mock_user_service_cls.return_value
                mock_service.authenticate = AsyncMock(return_value=None)

                res, status = await AuthAPIController.jwt_login_api(request, response)
                self.assertEqual(status, 401)
                self.assertIn("error", res)

        self.loop.run_until_complete(run_test())

    def test_jwt_auth_middleware_valid_token(self):
        async def run_test():
            token = JwtUtils.encode({"user_id": "usr_42", "username": "bob"})

            request = MagicMock()
            request.headers = {"Authorization": f"Bearer {token}"}
            request.data_context = {}
            request.module = MagicMock()
            request.app.cache.get.return_value = {"usr_42": ["wallet:read"]}

            response = MagicMock()

            mock_user = MagicMock()
            mock_user.user_id = "usr_42"
            mock_user.username = "bob"
            mock_user.is_sudo = False
            mock_user.is_active = True

            with patch("base.repositories.user_repository.UserRepository.get_user_by_id", new=AsyncMock(return_value=mock_user)):
                result = await jwt_auth_middleware(request, response)
                self.assertIsNone(result)  # None means request proceeds
                self.assertIn("user_payload", request.data_context)
                self.assertEqual(request.data_context["user_payload"]["user_id"], "usr_42")
                self.assertEqual(request.data_context["user_payload"]["username"], "bob")
                self.assertEqual(request.data_context["user_payload"]["permissions"], ["wallet:read"])

        self.loop.run_until_complete(run_test())

    def test_jwt_auth_middleware_missing_header(self):
        async def run_test():
            request = MagicMock()
            request.headers = {}
            request.get_session.return_value = None

            response = MagicMock()
            response.render_json.side_effect = lambda data, status_code=401: (data, status_code)

            res, status = await jwt_auth_middleware(request, response)
            self.assertEqual(status, 401)
            self.assertIn("Authentification requise", res["error"])

        self.loop.run_until_complete(run_test())

    def test_jwt_auth_middleware_invalid_token(self):
        async def run_test():
            request = MagicMock()
            request.headers = {"Authorization": "Bearer invalid.fake.token"}

            response = MagicMock()
            response.render_json.side_effect = lambda data, status_code=401: (data, status_code)

            res, status = await jwt_auth_middleware(request, response)
            self.assertEqual(status, 401)
            self.assertIn("invalide ou expiré", res["error"])

        self.loop.run_until_complete(run_test())

    def test_jwt_auth_middleware_inactive_user(self):
        async def run_test():
            token = JwtUtils.encode({"user_id": "usr_inactive"})

            request = MagicMock()
            request.headers = {"Authorization": f"Bearer {token}"}
            request.data_context = {}
            request.module = MagicMock()

            response = MagicMock()
            response.render_json.side_effect = lambda data, status_code=401: (data, status_code)

            mock_user = MagicMock()
            mock_user.user_id = "usr_inactive"
            mock_user.is_active = False

            with patch("base.repositories.user_repository.UserRepository.get_user_by_id", new=AsyncMock(return_value=mock_user)):
                res, status = await jwt_auth_middleware(request, response)
                self.assertEqual(status, 401)
                self.assertIn("Utilisateur introuvable ou inactif", res["error"])

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
