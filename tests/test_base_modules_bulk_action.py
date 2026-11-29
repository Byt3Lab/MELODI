import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock

from base.controllers.api.modules import ModulesAPIController


class FakeResponse:
    def __init__(self):
        self.status_code = 200
        self.payload = None

    def render_json(self, data, status_code=200):
        self.payload = data
        self.status_code = status_code
        return self


class TestBaseModulesBulkAction(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def _make_request(self, action, modules):
        req = MagicMock()
        req.json = {"action": action, "modules": modules}
        req.app = MagicMock()
        req.app.config = MagicMock()
        req.app.config.SUPERVISION_MANAGED = False
        req.app.module_manager = MagicMock()
        req.app.module_manager.on_module = AsyncMock(return_value=True)
        req.app.module_manager.off_module = AsyncMock(return_value=True)
        req.app.module_manager.check_module_readiness = MagicMock(return_value={"blockers": ["Missing dependency"]})
        req.app.reload = MagicMock()
        req.module = MagicMock()
        return req

    def test_bulk_enable_triggers_reload_on_success(self):
        req = self._make_request("enable", ["mod_a", "mod_b"])
        res = FakeResponse()

        out = self.loop.run_until_complete(ModulesAPIController.bulk_action_api(req, res))

        self.assertEqual(out.status_code, 200)
        self.assertTrue(out.payload["success"])
        self.assertTrue(out.payload["restarting"])
        req.app.reload.assert_called_once()

    def test_bulk_enable_does_not_reload_when_all_fail(self):
        req = self._make_request("enable", ["mod_a", "mod_b"])
        req.app.module_manager.on_module = AsyncMock(return_value=False)
        res = FakeResponse()

        out = self.loop.run_until_complete(ModulesAPIController.bulk_action_api(req, res))

        self.assertEqual(out.status_code, 400)
        self.assertFalse(out.payload["success"])
        self.assertFalse(out.payload["restarting"])
        req.app.reload.assert_not_called()

    def test_bulk_disable_triggers_reload_on_success(self):
        req = self._make_request("disable", ["mod_a"])
        res = FakeResponse()

        out = self.loop.run_until_complete(ModulesAPIController.bulk_action_api(req, res))

        self.assertEqual(out.status_code, 200)
        self.assertTrue(out.payload["success"])
        self.assertTrue(out.payload["restarting"])
        req.app.reload.assert_called_once()


if __name__ == "__main__":
    unittest.main()
