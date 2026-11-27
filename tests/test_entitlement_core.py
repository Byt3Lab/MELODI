import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
from core.entitlement.provider import ModuleEntitlementProvider
from core.entitlement.manager import EntitlementManager
from core.routing.decorator import require_entitlement
from core.routing import Request, Response


class SampleModuleProvider(ModuleEntitlementProvider):
    def __init__(self, allowed_features: set[str]):
        self.allowed_features = allowed_features

    async def check_access(self, organization_id: str | None, feature: str, context: dict | None = None) -> bool:
        return feature in self.allowed_features

    async def get_subscription(self, organization_id: str | None) -> dict | None:
        return {"plan": "pro", "status": "active"}

    async def get_available_features(self, organization_id: str | None) -> list[str]:
        return list(self.allowed_features)


class TestEntitlementCore(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.mock_app = MagicMock()
        self.manager = EntitlementManager(app=self.mock_app)

    def tearDown(self):
        self.loop.close()

    def test_default_access_when_no_provider(self):
        """Si un module n'enregistre aucun provider, l'accès est libre par défaut (open ecosystem)."""
        async def run():
            access = await self.manager.check_access("melodi_invoicing", "org-1", "export_pdf")
            self.assertTrue(access)
            sub = await self.manager.get_subscription("melodi_invoicing", "org-1")
            self.assertIsNone(sub)
            features = await self.manager.get_available_features("melodi_invoicing", "org-1")
            self.assertEqual(features, [])
        self.loop.run_until_complete(run())

    def test_registered_provider_access_control(self):
        """Un module enregistrant un provider restreint ou accorde l'accès selon ses propres règles."""
        async def run():
            provider = SampleModuleProvider(allowed_features={"basic_reports"})
            self.manager.register_provider("school_mgmt", provider)

            # Feature accordée
            ok = await self.manager.check_access("school_mgmt", "org-1", "basic_reports")
            self.assertTrue(ok)

            # Feature refusée
            denied = await self.manager.check_access("school_mgmt", "org-1", "sms_campaign")
            self.assertFalse(denied)

            # Infos de souscription
            sub = await self.manager.get_subscription("school_mgmt", "org-1")
            self.assertEqual(sub["plan"], "pro")
        self.loop.run_until_complete(run())

    def test_decorator_require_entitlement_granted(self):
        """Le décorateur autorise la requête si l'entitlement est accordé."""
        async def run():
            provider = SampleModuleProvider(allowed_features={"analytics"})
            self.manager.register_provider("melodi_crm", provider)
            self.mock_app.entitlement_manager = self.manager

            req = MagicMock()
            req.app = self.mock_app
            req.module = MagicMock()
            req.module.name = "melodi_crm"
            req.headers = {}
            req.query = {}
            req.data_context = {}
            req.get_session.return_value = {"organization_id": "org-42", "is_sudo": False}
            req.type_request = "api"
            res = Response()

            @require_entitlement("analytics")
            async def endpoint(request, response):
                return response.send_json({"success": True, "data": "insights"})

            result = await endpoint(req, res)
            self.assertEqual(res.status, 200)
            self.assertIn('"success": true', result)
        self.loop.run_until_complete(run())

    def test_decorator_require_entitlement_denied_returns_402(self):
        """Le décorateur renvoie une HTTP 402 standardisée si l'entitlement est refusé."""
        async def run():
            provider = SampleModuleProvider(allowed_features=set())
            self.manager.register_provider("melodi_crm", provider)
            self.mock_app.entitlement_manager = self.manager

            req = MagicMock()
            req.app = self.mock_app
            req.module = MagicMock()
            req.module.name = "melodi_crm"
            req.headers = {}
            req.query = {}
            req.data_context = {}
            req.get_session.return_value = {"organization_id": "org-42", "is_sudo": False}
            req.type_request = "api"
            res = Response()

            @require_entitlement("premium_export")
            async def endpoint(request, response):
                return response.send_json({"success": True})

            result = await endpoint(req, res)
            self.assertEqual(res.status, 402)
            self.assertIn("ENTITLEMENT_REQUIRED", result)
        self.loop.run_until_complete(run())

    def test_decorator_bypass_for_sudo(self):
        """Les administrateurs en mode sudo contournent la vérification d'entitlement."""
        async def run():
            provider = SampleModuleProvider(allowed_features=set())
            self.manager.register_provider("melodi_crm", provider)
            self.mock_app.entitlement_manager = self.manager

            req = MagicMock(spec=Request)
            req.app = self.mock_app
            req.module = MagicMock()
            req.module.name = "melodi_crm"
            req.get_session.return_value = {"organization_id": "org-42", "is_sudo": True}
            req.type_request = "api"
            res = Response()

            @require_entitlement("restricted_tool")
            async def endpoint(request, response):
                return response.send_json({"success": True, "maintenance": True})

            result = await endpoint(req, res)
            self.assertEqual(res.status, 200)
            self.assertIn('"maintenance": true', result)
        self.loop.run_until_complete(run())


if __name__ == "__main__":
    unittest.main()
