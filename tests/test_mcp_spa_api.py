import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from core.routing import Request, Response
from modules.melodi_mcp.controllers.api import MCPAPIController
from modules.melodi_mcp.services.tool_registry import ToolRegistry
from modules.melodi_mcp.contract.tool_definition import ToolDefinition


class TestMCPSpaAPI(unittest.TestCase):
    """Tests unitaires pour les endpoints d'API REST de la SPA melodi_mcp."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        ToolRegistry.reset_instance()

        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        self.mock_app.cache = MagicMock()
        self.mock_app.cache.get.return_value = {}
        self.mock_app.server = MagicMock()
        self.mock_app.server.app = MagicMock()
        self.mock_app.server.app.debug = False

        self.mock_hook_manager = MagicMock()
        self.mock_action_manager = MagicMock()
        self.mock_action_manager._actions = {}
        self.mock_action_manager.execute = AsyncMock()
        self.mock_hook_manager.action = self.mock_action_manager
        self.mock_hook_manager.event_listener = MagicMock()
        self.mock_hook_manager.event_listener.notify = AsyncMock()
        self.mock_app.hook_manager = self.mock_hook_manager

        self.mock_registry = MagicMock()
        self.mock_registry.zones = {"mcp_tools": {}}
        self.mock_app.registry = self.mock_registry

        self.mock_module_manager = MagicMock()
        self.mock_module_manager.isOn.return_value = True
        self.mock_app.module_manager = self.mock_module_manager

    def tearDown(self):
        ToolRegistry.reset_instance()
        self.loop.close()

    def _create_mock_request(self, method="GET", user_payload=None, query=None, body=None, params=None):
        req = MagicMock()
        req.method = method
        req.app = self.mock_app
        req.query = query or {}
        req.headers = {}
        req.params = params or {}
        req.data_context = {"user_payload": user_payload} if user_payload else {}
        req.get_session = MagicMock(return_value=None)
        req.get_json = MagicMock(return_value=body or {})
        req.json = body or {}
        return req

    def _create_mock_response(self):
        resp = MagicMock()
        resp.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))
        return resp

    def test_01_me_endpoint(self):
        """Vérifie le bon fonctionnement de l'endpoint GET /me."""
        async def run_test():
            user = {
                "user_id": "usr_test_123",
                "username": "SuperDev",
                "is_sudo": True,
                "permissions": ["contacts:read", "wallet:read"],
            }
            req = self._create_mock_request("GET", user_payload=user)
            resp = self._create_mock_response()

            data, status = await MCPAPIController.me(req, resp)
            self.assertEqual(status, 200)
            self.assertTrue(data["success"])
            self.assertEqual(data["data"]["user_id"], "usr_test_123")
            self.assertEqual(data["data"]["username"], "SuperDev")
            self.assertTrue(data["data"]["is_sudo"])
            self.assertIn("contacts:read", data["data"]["permissions"])

        self.loop.run_until_complete(run_test())

    def test_02_overview_endpoint(self):
        """Vérifie le bon fonctionnement de l'endpoint GET /overview."""
        async def run_test():
            registry = ToolRegistry.get_instance(app=self.mock_app)
            registry.register(ToolDefinition(
                name="test_tool",
                description="Test tool",
                module="base",
                handler="base:test",
                input_schema={"type": "object"},
            ))

            user = {"user_id": "usr_1", "username": "Admin", "is_sudo": True}
            req = self._create_mock_request("GET", user_payload=user)
            resp = self._create_mock_response()

            with patch("modules.melodi_mcp.controllers.api.MCPAuditor") as MockAuditorCls:
                mock_auditor = MockAuditorCls.return_value
                mock_auditor.list_recent_executions = AsyncMock(return_value=[{"id": 1, "tool_name": "test_tool"}])

                data, status = await MCPAPIController.overview(req, resp)
                self.assertEqual(status, 200)
                self.assertTrue(data["success"])
                self.assertGreaterEqual(data["data"]["total_tools_count"], 1)
                self.assertIn("catalog_revision", data["data"])
                self.assertEqual(len(data["data"]["recent_logs"]), 1)

        self.loop.run_until_complete(run_test())

    def test_03_server_status_and_ping(self):
        """Vérifie le ping en direct du serveur MCP."""
        async def run_test():
            user = {"user_id": "usr_1", "is_sudo": True}
            req = self._create_mock_request("GET", user_payload=user)
            resp = self._create_mock_response()

            mock_health = MagicMock()
            mock_health.status_code = 200
            mock_health.json.return_value = {
                "status": "HEALTHY",
                "tools_count": 13,
                "uptime": "2h 45m",
                "version": "1.0.0",
                "revision": "abc12345",
            }

            with patch("httpx.AsyncClient") as MockClient:
                mock_instance = AsyncMock()
                mock_instance.__aenter__.return_value.get = AsyncMock(return_value=mock_health)
                MockClient.return_value = mock_instance

                data, status = await MCPAPIController.server_status(req, resp)
                self.assertEqual(status, 200)
                self.assertTrue(data["success"])
                self.assertTrue(data["data"]["is_online"])
                self.assertEqual(data["data"]["server_status"], "HEALTHY")
                self.assertEqual(data["data"]["server_tools_count"], 13)

        self.loop.run_until_complete(run_test())

    def test_04_server_sync(self):
        """Vérifie l'action de synchronisation forcée sur le serveur MCP."""
        async def run_test():
            user = {"user_id": "usr_1", "is_sudo": True}
            req = self._create_mock_request("POST", user_payload=user)
            resp = self._create_mock_response()

            mock_sync = MagicMock()
            mock_sync.status_code = 200
            mock_sync.json.return_value = {"success": True, "tools_count": 14}

            with patch("httpx.AsyncClient") as MockClient:
                mock_instance = AsyncMock()
                mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_sync)
                MockClient.return_value = mock_instance

                data, status = await MCPAPIController.server_sync(req, resp)
                self.assertEqual(status, 200)
                self.assertTrue(data["success"])
                self.assertIn("14 outils", data["message"])

        self.loop.run_until_complete(run_test())

    def test_05_server_config_get_and_update(self):
        """Vérifie la consultation et mise à jour de la configuration serveur."""
        async def run_test():
            user = {"user_id": "usr_1", "is_sudo": True}
            req = self._create_mock_request("GET", user_payload=user)
            resp = self._create_mock_response()

            with patch("modules.melodi_mcp.controllers.api.MCPApiKeyService") as MockSvc:
                svc = MockSvc.return_value
                svc.get_internal_key.return_value = "secret_int_key"
                svc.get_jwt_secret.return_value = "jwt_secret_xyz"
                svc.get_server_url.return_value = "http://localhost:8765/mcp"
                svc.get_server_api_key.return_value = "server_key_123"
                svc.update_internal_key = AsyncMock()
                svc.update_jwt_secret = AsyncMock()

                # GET
                data, status = await MCPAPIController.get_server_config(req, resp)
                self.assertEqual(status, 200)
                self.assertTrue(data["success"])
                self.assertEqual(data["data"]["internal_key"], "secret_int_key")
                self.assertEqual(data["data"]["jwt_secret"], "jwt_secret_xyz")

                # POST UPDATE
                req_update = self._create_mock_request(
                    "POST",
                    user_payload=user,
                    body={"internal_key": "new_key_456", "jwt_secret": "new_jwt_secret"}
                )
                data_up, status_up = await MCPAPIController.update_server_config(req_update, resp)
                self.assertEqual(status_up, 200)
                self.assertTrue(data_up["success"])
                svc.update_internal_key.assert_called_with("new_key_456")
                svc.update_jwt_secret.assert_called_with("new_jwt_secret")

        self.loop.run_until_complete(run_test())

    def test_06_toggle_token_endpoint(self):
        """Vérifie la bascule d'activation/suspension de token personnel."""
        async def run_test():
            user = {"user_id": "usr_1", "is_sudo": False}
            req = self._create_mock_request(
                "POST",
                user_payload=user,
                params={"token_id": "42"}
            )
            resp = self._create_mock_response()

            with patch("modules.melodi_mcp.controllers.api.MCPApiKeyService") as MockSvc:
                svc = MockSvc.return_value
                svc.list_keys = AsyncMock(return_value=[{"id": 42, "name": "Mon Agent", "is_active": True}])
                svc.toggle_status = AsyncMock(return_value={"id": 42, "is_active": False})

                data, status = await MCPAPIController.toggle_token(req, resp)
                self.assertEqual(status, 200)
                self.assertTrue(data["success"])
                self.assertFalse(data["data"]["is_active"])
                self.assertIn("suspendu", data["message"])
                svc.toggle_status.assert_called_with(42)

        self.loop.run_until_complete(run_test())

    def test_07_audit_logs_with_available_tools(self):
        """Vérifie que l'endpoint d'audit retourne les logs et la liste des outils pour filtrage."""
        async def run_test():
            registry = ToolRegistry.get_instance(app=self.mock_app)
            registry.register(ToolDefinition(
                name="wallet_transfer",
                description="Transfert",
                module="melodi_wallet",
                handler="melodi_wallet:transfer",
                input_schema={"type": "object"},
            ))

            user = {"user_id": "usr_1", "is_sudo": True}
            req = self._create_mock_request("GET", user_payload=user, query={"limit": "20"})
            resp = self._create_mock_response()

            with patch("modules.melodi_mcp.controllers.api.MCPAuditor") as MockAuditor:
                auditor = MockAuditor.return_value
                auditor.list_recent_executions = AsyncMock(return_value=[
                    {"id": 1, "tool_name": "wallet_transfer", "status": "SUCCESS"}
                ])

                data, status = await MCPAPIController.audit_logs(req, resp)
                self.assertEqual(status, 200)
                self.assertTrue(data["success"])
                self.assertIn("wallet_transfer", data["meta"]["available_tools"])
                self.assertEqual(len(data["data"]), 1)

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
