import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime
from modules.melodi_hub.models.models import HubReleaseModel, HubModuleModel
from modules.melodi_hub.controllers.web import HubWebController


class TestHubModule(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_hub_release_model(self):
        release = HubReleaseModel(
            release_id="rel-1",
            version="v1.0.0",
            download_url="http://example.com/file.tar.gz",
            is_published=True
        )
        self.assertEqual(release.release_id, "rel-1")
        self.assertEqual(release.version, "v1.0.0")
        self.assertTrue(release.is_published)

    def test_hub_module_model(self):
        module_model = HubModuleModel(
            module_id="mod-1",
            name="Treasury",
            slug="melodi_treasury",
            version="1.0.0",
            download_url="http://example.com/mod.zip",
            is_published=True
        )
        self.assertEqual(module_model.name, "Treasury")
        self.assertEqual(module_model.slug, "melodi_treasury")
        self.assertEqual(module_model.version, "1.0.0")


if __name__ == "__main__":
    unittest.main()
