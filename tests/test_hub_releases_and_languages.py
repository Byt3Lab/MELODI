import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
from modules.melodi_hub.models.models import (
    HubReleaseModel,
    HubLanguagePackageModel,
    HubModuleModel
)
from modules.melodi_hub.controllers.api import HubAPIController


class TestHubReleasesAndLanguages(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_websocket_and_process_manager_release_models(self):
        # WebSocket server release
        ws_rel = HubReleaseModel(
            release_id="ws-rel-1",
            version="1.0.0",
            slug="1.0.0-websocket",
            category="websocket",
            target_platform="linux",
            type_distribution="central",
            download_url="/melodi_hub/uploads/websocket_v1.tar.gz"
        )
        self.assertEqual(ws_rel.category, "websocket")
        self.assertEqual(ws_rel.slug, "1.0.0-websocket")

        # Process Manager supervisor release
        pm_rel = HubReleaseModel(
            release_id="pm-rel-1",
            version="2.1.0",
            slug="2.1.0-process-manager",
            category="process_manager",
            target_platform="windows",
            type_distribution="central",
            download_url="/melodi_hub/uploads/process_manager_v2.1.zip"
        )
        self.assertEqual(pm_rel.category, "process_manager")
        self.assertEqual(pm_rel.slug, "2.1.0-process-manager")

    def test_hub_language_package_model(self):
        lang = HubLanguagePackageModel(
            language_id="lang-fr-base-1",
            code="fr",
            name="Français",
            native_name="Français",
            flag="🇫🇷",
            module_slug="base",
            version="1.0.0",
            min_module_version="1.0.0",
            max_module_version="2.0.0",
            description="Traductions françaises officielles pour le Core",
            download_url="/melodi_hub/uploads/lang_fr_base.zip",
            signature_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            is_published=True
        )
        self.assertEqual(lang.code, "fr")
        self.assertEqual(lang.name, "Français")
        self.assertEqual(lang.module_slug, "base")
        self.assertEqual(lang.version, "1.0.0")
        self.assertTrue(lang.is_published)

    def test_language_store_api_endpoint(self):
        async def run_test():
            # Mock request and response
            mock_request = MagicMock()
            mock_request.query = {"module": "base", "lang": "fr"}
            mock_request.params = {}

            mock_response = MagicMock()
            rendered_json = {}

            def fake_render_json(data, status_code=200):
                rendered_json.update(data)
                rendered_json["status_code"] = status_code
                return rendered_json

            mock_response.render_json = fake_render_json

            fake_lang = HubLanguagePackageModel(
                language_id="lang-fr-1",
                code="fr",
                name="Français",
                native_name="Français",
                flag="🇫🇷",
                module_slug="base",
                version="1.0.0",
                min_module_version="1.0.0",
                max_module_version=None,
                description="Français Core",
                download_url="/melodi_hub/uploads/fr.zip",
                signature_hash="abc123hash",
                is_published=True
            )

            # Mock DB session execution
            mock_session = MagicMock()
            mock_result = MagicMock()
            mock_result.scalars.return_value.all.return_value = [fake_lang]
            mock_session.execute = AsyncMock(return_value=mock_result)

            mock_session_ctx = MagicMock()
            mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_request.app.db.get_session.return_value = mock_session_ctx

            await HubAPIController.list_store_languages(mock_request, mock_response)

            self.assertEqual(rendered_json.get("status"), "success")
            self.assertEqual(rendered_json.get("count"), 1)
            langs = rendered_json.get("languages", [])
            self.assertEqual(len(langs), 1)
            self.assertEqual(langs[0]["code"], "fr")
            self.assertEqual(langs[0]["module_slug"], "base")

        self.loop.run_until_complete(run_test())

    def test_category_stats_computation(self):
        releases = [
            HubReleaseModel(release_id="1", version="1.0", category="erp"),
            HubReleaseModel(release_id="2", version="1.0", category="installer"),
            HubReleaseModel(release_id="3", version="1.0", category="websocket"),
            HubReleaseModel(release_id="4", version="1.0", category="websocket"),
            HubReleaseModel(release_id="5", version="1.0", category="process_manager"),
        ]

        stats = {
            "total": len(releases),
            "erp": sum(1 for r in releases if (getattr(r, "category", "erp") or "erp") == "erp"),
            "installer": sum(1 for r in releases if (getattr(r, "category", "erp") or "erp") == "installer"),
            "websocket": sum(1 for r in releases if (getattr(r, "category", "erp") or "erp") == "websocket"),
            "process_manager": sum(1 for r in releases if (getattr(r, "category", "erp") or "erp") == "process_manager"),
        }

        self.assertEqual(stats["total"], 5)
        self.assertEqual(stats["erp"], 1)
        self.assertEqual(stats["installer"], 1)
        self.assertEqual(stats["websocket"], 2)
        self.assertEqual(stats["process_manager"], 1)

    def test_language_package_external_download_url(self):
        # Package with direct HTTP/HTTPS URL
        external_url = "https://github.com/my-org/melodi-lang/releases/download/v1.0.0/fr.zip"
        lang = HubLanguagePackageModel(
            language_id="lang-fr-ext",
            code="fr",
            name="Français",
            module_slug="melodi_accounting",
            version="1.0.0",
            download_url=external_url,
            signature_hash="sha256hash123",
            is_published=True
        )
        self.assertEqual(lang.download_url, external_url)
        self.assertTrue(lang.download_url.startswith("https://"))

    def test_license_key_format_standard(self):
        import secrets
        rand_segment = secrets.token_hex(6).upper()
        formatted_key = f"MELODI-LIC-{rand_segment[:4]}-{rand_segment[4:8]}-{rand_segment[8:]}"
        self.assertTrue(formatted_key.startswith("MELODI-LIC-"))
        self.assertNotIn("PREMIUM", formatted_key)
        self.assertNotIn("VIP", formatted_key)
        self.assertEqual(len(formatted_key.split("-")), 5)

    def test_admin_download_language_redirect(self):
        from modules.melodi_hub.controllers.web import HubWebController
        async def run_test():
            mock_request = MagicMock()
            mock_request.query = {"id": "lang-test-1"}
            mock_response = MagicMock()

            redirect_target = None
            def fake_redirect(url):
                nonlocal redirect_target
                redirect_target = url
                return url
            mock_response.redirect = fake_redirect

            fake_lang = HubLanguagePackageModel(
                language_id="lang-test-1",
                code="es",
                name="Español",
                module_slug="base",
                version="1.0.0",
                download_url="https://cdn.example.com/langs/es.zip",
                is_published=True
            )

            mock_session = MagicMock()
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = fake_lang
            mock_session.execute = AsyncMock(return_value=mock_result)

            mock_session_ctx = MagicMock()
            mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_request.module.app.db.get_session.return_value = mock_session_ctx

            await HubWebController.admin_download_language(mock_request, mock_response)
            self.assertEqual(redirect_target, "https://cdn.example.com/langs/es.zip")

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
