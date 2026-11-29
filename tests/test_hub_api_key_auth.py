import asyncio
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from modules.melodi_hub.controllers.api import HubAPIController, HubApiKeyManager, HubJwtManager
from modules.melodi_hub.models.models import HubApiKeyModel
from base.services.hub_client_service import HubClientService


class FakeResponse:
    def __init__(self):
        self.status_code = 200
        self.payload = None

    def render_json(self, data, status_code=200):
        self.payload = data
        self.status_code = status_code
        return self


class TestHubApiKeyAuth(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def _make_request(self, json_body=None, headers=None, query=None):
        req = MagicMock()
        req.json = json_body or {}
        req.form = {}
        req.headers = headers or {}
        req.query = query or {}
        req.app = MagicMock()
        req.module = MagicMock()
        req.module.app = req.app
        req.get_session = MagicMock(return_value=None)
        req.data_context = {}
        return req

    def test_generate_auth_token_rejects_fake_api_key(self):
        req = self._make_request(json_body={"api_key": "fake_key_12345678"})
        res = FakeResponse()

        with patch.object(HubApiKeyManager, "verify_api_key", new=AsyncMock(return_value=(False, None))):
            out = self.loop.run_until_complete(HubAPIController.generate_auth_token(req, res))

        self.assertEqual(out.status_code, 401)
        self.assertEqual(out.payload["status"], "error")
        self.assertNotIn("token", out.payload)

    def test_generate_auth_token_accepts_valid_api_key(self):
        req = self._make_request(json_body={"api_key": "hub_api_sec_valid_12345678"})
        res = FakeResponse()
        record = HubApiKeyModel(
            key_id="key-1",
            user_id="user-42",
            key_hash=HubApiKeyManager.hash_key("hub_api_sec_valid_12345678"),
            key_prefix="hub_api_sec_valid",
            is_active=True,
        )

        with patch.object(HubApiKeyManager, "verify_api_key", new=AsyncMock(return_value=(True, record))):
            out = self.loop.run_until_complete(HubAPIController.generate_auth_token(req, res))

        self.assertEqual(out.status_code, 200)
        self.assertEqual(out.payload["status"], "success")
        token = out.payload["token"]
        valid, payload = self.loop.run_until_complete(HubJwtManager.verify_token(req.app, token))
        self.assertTrue(valid)
        self.assertEqual(payload["sub"], "user-42")
        self.assertEqual(payload["key_id"], "key-1")
        self.assertNotIn("api_key", payload)

    def test_authenticate_request_rejects_fake_x_api_key(self):
        req = self._make_request(headers={"X-API-Key": "fake_key_12345678"})
        with patch.object(HubApiKeyManager, "verify_api_key", new=AsyncMock(return_value=(False, None))):
            ok, err = self.loop.run_until_complete(HubAPIController._authenticate_request(req))
        self.assertFalse(ok)
        self.assertIn("invalide", err.lower())

    def test_authenticate_request_accepts_valid_x_api_key(self):
        req = self._make_request(headers={"X-API-Key": "hub_api_sec_valid_12345678"})
        record = HubApiKeyModel(
            key_id="key-1",
            user_id="user-42",
            key_hash="abc",
            key_prefix="hub_api_sec_valid",
            is_active=True,
        )
        with patch.object(HubApiKeyManager, "verify_api_key", new=AsyncMock(return_value=(True, record))):
            ok, err = self.loop.run_until_complete(HubAPIController._authenticate_request(req))
        self.assertTrue(ok)
        self.assertIsNone(err)

    def test_client_generate_jwt_token_does_not_fallback_on_401(self):
        module = MagicMock()
        service = HubClientService(module)
        service.get_hub_url = AsyncMock(return_value="http://hub.local")
        service.set_api_key_and_token = AsyncMock()

        mock_res = MagicMock()
        mock_res.status_code = 401
        mock_res.json.return_value = {"status": "error", "error": "Clé API invalide ou révoquée."}

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_res)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = self.loop.run_until_complete(service.generate_jwt_token("fake_key_12345678"))

        self.assertEqual(result["status"], "error")
        self.assertIn("invalide", result["error"].lower())
        service.set_api_key_and_token.assert_not_called()

    def test_client_generate_jwt_token_does_not_fallback_on_network_error(self):
        module = MagicMock()
        service = HubClientService(module)
        service.get_hub_url = AsyncMock(return_value="http://hub.local")
        service.set_api_key_and_token = AsyncMock()

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=RuntimeError("Connection refused"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = self.loop.run_until_complete(service.generate_jwt_token("fake_key_12345678"))

        self.assertEqual(result["status"], "error")
        self.assertIn("impossible de contacter", result["error"].lower())
        service.set_api_key_and_token.assert_not_called()


if __name__ == "__main__":
    unittest.main()
