import unittest
from unittest.mock import MagicMock
import sys
import os
import shutil
import tempfile

# Add project root to path first
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.file_management.storage import Storage, LocalStorage
from base.services.storage_service_registry import StorageServiceRegistry


class TestStorageBackends(unittest.TestCase):

    def setUp(self):
        StorageServiceRegistry._instance = None
        self.tmpdir = tempfile.mkdtemp(prefix="melodi_core_storage_test_")
        self.mock_app = MagicMock()
        self.mock_app.config = {
            'PATH_DIR_STORAGE': self.tmpdir,
            'STORAGE_TYPE': 'local'
        }

    def tearDown(self):
        StorageServiceRegistry._instance = None
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_local_storage_init(self):
        storage = Storage(self.mock_app)
        self.assertIsInstance(storage.backend, LocalStorage)

    def test_unregistered_backend_falls_back_to_local(self):
        self.mock_app.config['TYPE_STORAGE'] = 's3'
        storage = Storage(self.mock_app)
        self.assertIsInstance(storage.backend, LocalStorage)

    def test_registry_provider_selected_as_default_backend(self):
        mock_provider = MagicMock()
        for method in ("save", "get_public_url", "read", "get_metadata", "update", "delete"):
            setattr(mock_provider, method, MagicMock())

        registry = StorageServiceRegistry.get_instance(self.mock_app)
        registry.register_service({
            "id": "custom_s3",
            "name": "External S3 Module",
            "description": "Provided by third-party module",
            "icon": "cloud_upload",
            "config_url": "/admin/ext_s3/settings",
            "module": "ext_s3",
            "backend": mock_provider,
        })

        self.mock_app.config['DEFAULT_STORAGE_BACKEND'] = 'custom_s3'
        storage = Storage(self.mock_app)
        self.assertIs(storage.backend, mock_provider)

    def test_get_modules_providing_service(self):
        from core.module.module_manager import ModuleManager
        config_mock = MagicMock()
        config_mock.PATH_DIR_MODULES = "./modules"
        config_mock.PATH_DIR_CONFIG = "./config"
        self.mock_app.config = config_mock
        mgr = ModuleManager(self.mock_app)
        mgr.list_modules_installs = ['mod_a', 'mod_b']
        mgr.get_module_infos = lambda name: {'services': ['storage']} if name == 'mod_a' else {}

        storage_mods = mgr.get_modules_providing_service('storage')
        self.assertIn('mod_a', storage_mods)
        self.assertNotIn('mod_b', storage_mods)

    def test_storage_settings_can_write_rbac_helper(self):
        import asyncio
        import json
        from base.controllers.api.settings import SettingsAPIController

        req_sudo = MagicMock()
        req_sudo.get_session.return_value = json.dumps({"user_id": "u1", "is_sudo": True})
        self.assertTrue(asyncio.run(SettingsAPIController._user_can_write_settings(req_sudo)))

        req_write = MagicMock()
        req_write.get_session.return_value = json.dumps({"user_id": "u2", "is_sudo": False})
        req_write.app.cache.get.return_value = {"u2": ["base.settings:read", "base.settings:write"]}
        self.assertTrue(asyncio.run(SettingsAPIController._user_can_write_settings(req_write)))

        req_readonly = MagicMock()
        req_readonly.get_session.return_value = json.dumps({"user_id": "u3", "is_sudo": False})
        req_readonly.app.cache.get.return_value = {"u3": ["base.settings:read"]}
        self.assertFalse(asyncio.run(SettingsAPIController._user_can_write_settings(req_readonly)))


if __name__ == '__main__':
    unittest.main()
