import unittest
import asyncio
import json
from unittest.mock import MagicMock, AsyncMock, patch
from base.controllers.api.local_servers import LocalServersAPIController
from base.controllers.api.sync import SyncAPIController
from base.models.local_server_model import LocalServerModel


class TestLocalServerAPIIntegration(unittest.TestCase):

    def test_extract_api_key_from_headers(self):
        req = MagicMock()
        req.headers = {"X-Local-Server-Key": "ml_sec_custom_header_key"}
        req.query = {}
        req.params = {}
        self.assertEqual(LocalServersAPIController._extract_api_key(req), "ml_sec_custom_header_key")

        # Via Bearer
        req.headers = {"Authorization": "Bearer ml_sec_bearer_token"}
        self.assertEqual(LocalServersAPIController._extract_api_key(req), "ml_sec_bearer_token")

        # Via Query param
        req.headers = {}
        req.query = {"api_key": "ml_sec_query_key"}
        self.assertEqual(LocalServersAPIController._extract_api_key(req), "ml_sec_query_key")

    def test_heartbeat_unauthorized(self):
        async def _test():
            req = MagicMock()
            req.headers = {}
            req.query = {}
            req.params = {}
            req.module = MagicMock()

            resp = MagicMock()
            resp.render_json = MagicMock(return_value=({"status": "error"}, 401))

            with patch("base.controllers.api.local_servers.LocalServerService") as MockService:
                inst = MockService.return_value
                inst.authenticate_local_server = AsyncMock(return_value=None)
                result = await LocalServersAPIController.heartbeat_api(req, resp)
                resp.render_json.assert_called_once()
                args, kwargs = resp.render_json.call_args
                self.assertEqual(kwargs.get("status_code"), 401)

        asyncio.run(_test())

    def test_heartbeat_authorized_success(self):
        async def _test():
            req = MagicMock()
            req.headers = {"X-Local-Server-Key": "ml_sec_valid_key"}
            req.query = {}
            req.params = {}
            req.module = MagicMock()

            resp = MagicMock()
            resp.render_json = MagicMock(return_value=({"status": "ok"}, 200))

            mock_server = MagicMock()
            mock_server.id = "srv_loc_123"
            mock_server.name = "Caisse 1"

            with patch("base.controllers.api.local_servers.LocalServerService") as MockService:
                inst = MockService.return_value
                inst.authenticate_local_server = AsyncMock(return_value=mock_server)
                result = await LocalServersAPIController.heartbeat_api(req, resp)
                resp.render_json.assert_called_once()
                args, kwargs = resp.render_json.call_args
                self.assertEqual(args[0]["status"], "ok")
                self.assertEqual(args[0]["server_id"], "srv_loc_123")

        asyncio.run(_test())

    def test_sync_status_api(self):
        async def _test():
            req = MagicMock()
            req.app.config.SERVER_MODE = "local"
            req.app.config.LOCAL_NODE_NAME = "Terminal Caisse A"
            req.app.config.LOCAL_NODE_ID = "srv_loc_test"
            req.module = MagicMock()

            resp = MagicMock()
            resp.render_json = MagicMock(return_value=({"status": "ok"}, 200))

            with patch("base.controllers.api.sync.SyncClientService") as MockService:
                inst = MockService.return_value
                inst.check_central_connection = AsyncMock(return_value={"online": True})
                inst.queue_repo.count_pending = AsyncMock(return_value=3)
                inst.get_central_url = MagicMock(return_value="https://erp.central.com")

                await SyncAPIController.status_api(req, resp)
                resp.render_json.assert_called_once()
                payload = resp.render_json.call_args[0][0]
                self.assertEqual(payload["server_mode"], "local")
                self.assertTrue(payload["online"])
                self.assertEqual(payload["pending_count"], 3)
                self.assertEqual(payload["central_url"], "https://erp.central.com")

        asyncio.run(_test())


if __name__ == "__main__":
    unittest.main()
