import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

from core.utils import is_docker
from base.controllers.api.modules import ModulesAPIController
from base.controllers.api.hub import BaseHubAPIController
from base.services.module_service import ModuleService
from base.services.hub_client_service import HubClientService


class TestDockerCoreUpdateBlock(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_is_docker_detection_with_running_config(self):
        app_docker = MagicMock()
        app_docker.running_config = {"plateform": "docker"}
        self.assertTrue(is_docker(app_docker))

        app_linux = MagicMock()
        app_linux.running_config = {"plateform": "linux"}
        with patch("core.utils.get_config", return_value="linux"):
            self.assertFalse(is_docker(app_linux))

    def test_is_docker_detection_with_get_config(self):
        app_no_cfg = MagicMock()
        app_no_cfg.running_config = None
        with patch("core.utils.get_config", return_value="docker"):
            self.assertTrue(is_docker(app_no_cfg))

        with patch("core.utils.get_config", return_value="linux"):
            self.assertFalse(is_docker(app_no_cfg))

    def test_upload_core_to_update_blocked_under_docker(self):
        async def run_test():
            request = MagicMock()
            request.app = MagicMock()
            request.app.running_config = {"plateform": "docker"}
            request.module = MagicMock()
            request.module.t = MagicMock(return_value="La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker.")

            response = MagicMock()
            response.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

            res_data, status_code = await ModulesAPIController.upload_core_to_update(request, response)
            self.assertEqual(status_code, 403)
            self.assertIn("error", res_data)
            self.assertIn("MELODI Launcher", res_data["error"])

        self.loop.run_until_complete(run_test())

    def test_update_remote_core_api_blocked_under_docker(self):
        async def run_test():
            request = MagicMock()
            request.app = MagicMock()
            request.app.running_config = {"plateform": "docker"}
            request.module = MagicMock()
            request.module.t = MagicMock(return_value="La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker.")

            response = MagicMock()
            response.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

            res_data, status_code = await BaseHubAPIController.update_remote_core_api(request, response)
            self.assertEqual(status_code, 403)
            self.assertIn("error", res_data)
            self.assertIn("MELODI Launcher", res_data["error"])

        self.loop.run_until_complete(run_test())

    def test_module_service_extract_and_update_core_zip_blocked_under_docker(self):
        async def run_test():
            module_mock = MagicMock()
            module_mock.t = MagicMock(return_value="La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker.")
            app_mock = MagicMock()
            app_mock.running_config = {"plateform": "docker"}
            module_mock.app = app_mock

            service = ModuleService(module_mock)
            file_storage_mock = MagicMock()
            file_storage_mock.filename = "melodi_core.zip"

            success, message = await service.extract_and_update_core_zip(file_storage_mock)
            self.assertFalse(success)
            self.assertIn("MELODI Launcher", message)

        self.loop.run_until_complete(run_test())

    def test_hub_client_service_download_and_update_core_blocked_under_docker(self):
        async def run_test():
            module_mock = MagicMock()
            module_mock.t = MagicMock(return_value="La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker.")
            app_mock = MagicMock()
            app_mock.running_config = {"plateform": "docker"}
            module_mock.app = app_mock

            service = HubClientService(module_mock)
            success, message = await service.download_and_update_core("https://hub.melodi.com/core.zip")
            self.assertFalse(success)
            self.assertIn("MELODI Launcher", message)

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
