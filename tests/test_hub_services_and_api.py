import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
from modules.melodi_hub.models.models import (
    HubToolModel, HubReleaseModel, HubModuleModel, HubModuleReleaseModel,
    HubLicenseModel, HubLanguagePackageModel, HubBugReportModel, HubTestimonialModel
)
from modules.melodi_hub.services.tool_service import HubToolService
from modules.melodi_hub.services.release_service import HubReleaseService
from modules.melodi_hub.services.module_service import HubModuleService
from modules.melodi_hub.services.license_service import HubLicenseService
from modules.melodi_hub.services.language_service import HubLanguageService
from modules.melodi_hub.services.bug_testimonial_service import HubBugTestimonialService
from modules.melodi_hub.controllers.api import HubAPIController


class TestHubServicesAndAPI(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_tool_service_to_dict(self):
        mock_app = MagicMock()
        service = HubToolService(mock_app)
        tool = HubToolModel(
            tool_id="erp",
            name="MELODI ERP",
            slug="erp",
            category="erp",
            platforms="linux,windows",
            is_published=True
        )
        d = service.to_dict(tool)
        self.assertEqual(d["tool_id"], "erp")
        self.assertEqual(d["slug"], "erp")
        self.assertTrue(d["is_published"])

    def test_release_service_to_dict(self):
        mock_app = MagicMock()
        service = HubReleaseService(mock_app)
        rel = HubReleaseModel(
            release_id="rel-123",
            version="1.0.0",
            category="erp",
            target_platform="linux",
            type_distribution="central",
            download_url="/melodi_hub/uploads/erp.tar.gz",
            is_published=True
        )
        d = service.to_dict(rel)
        self.assertEqual(d["release_id"], "rel-123")
        self.assertEqual(d["version"], "1.0.0")
        self.assertEqual(d["download_url"], "/melodi_hub/uploads/erp.tar.gz")

    def test_module_service_to_dict(self):
        mock_app = MagicMock()
        service = HubModuleService(mock_app)
        mod = HubModuleModel(
            module_id="mod-123",
            name="Facturation",
            slug="melodi_invoicing",
            category="standard",
            price=29.99,
            is_published=True
        )
        d = service.to_dict(mod)
        self.assertEqual(d["module_id"], "mod-123")
        self.assertEqual(d["slug"], "melodi_invoicing")
        self.assertEqual(d["price"], 29.99)

    def test_license_service_key_generation(self):
        key = HubLicenseService.generate_license_key()
        self.assertTrue(key.startswith("MELODI-LIC-"))
        parts = key.split("-")
        self.assertEqual(len(parts), 5)

    def test_language_service_to_dict(self):
        mock_app = MagicMock()
        service = HubLanguageService(mock_app)
        lang = HubLanguagePackageModel(
            language_id="lang-fr",
            code="fr",
            name="Français",
            module_slug="base",
            version="1.0.0",
            download_url="/melodi_hub/uploads/fr.zip",
            is_published=True
        )
        d = service.to_dict(lang)
        self.assertEqual(d["code"], "fr")
        self.assertEqual(d["module_slug"], "base")
        self.assertTrue(d["is_published"])

    def test_bug_and_testimonial_service_to_dict(self):
        mock_app = MagicMock()
        service = HubBugTestimonialService(mock_app)
        bug = HubBugReportModel(
            bug_id="b-1",
            title="Crash on invoice print",
            description="Null pointer exception",
            status="open"
        )
        b_dict = service.bug_to_dict(bug)
        self.assertEqual(b_dict["title"], "Crash on invoice print")
        self.assertEqual(b_dict["status"], "open")

        testi = HubTestimonialModel(
            testimonial_id="t-1",
            author_name="Jean Dupont",
            content="Super ERP !",
            rating=5,
            status="pending"
        )
        t_dict = service.testimonial_to_dict(testi)
        self.assertEqual(t_dict["author_name"], "Jean Dupont")
        self.assertEqual(t_dict["rating"], 5)

    def test_api_controller_dashboard_stats(self):
        async def run():
            mock_request = MagicMock()
            mock_response = MagicMock()
            rendered = None
            def fake_json(data, status_code=200):
                nonlocal rendered
                rendered = (data, status_code)
                return data
            mock_response.render_json = fake_json

            mock_session = MagicMock()
            mock_res_scalar = MagicMock()
            mock_res_scalar.scalar.return_value = 5
            mock_session.execute = AsyncMock(return_value=mock_res_scalar)

            mock_ctx = MagicMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_request.app.db.get_session.return_value = mock_ctx

            await HubAPIController.api_get_dashboard_stats(mock_request, mock_response)
            self.assertIsNotNone(rendered)
            data, status = rendered
            self.assertTrue(data["success"])
            self.assertEqual(data["data"]["tools_count"], 5)
            self.assertEqual(status, 200)

        self.loop.run_until_complete(run())


if __name__ == "__main__":
    unittest.main()
