import unittest
from unittest.mock import MagicMock, patch
import sys
import os

# Add project root to path first
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Now import storage
from core.file_management.storage import Storage, LocalStorage, S3Storage, GoogleCloudStorage, CustomModuleStorage

class TestStorageBackends(unittest.TestCase):

    def setUp(self):
        self.mock_app = MagicMock()
        self.mock_app.config = {
            'PATH_DIR_STORAGE': './test_storage',
            'STORAGE_TYPE': 'local'
        }
        self.mock_file = MagicMock()
        self.mock_file.filename = 'test.txt'
        self.mock_file.read.return_value = b'content'

    def test_local_storage_init(self):
        storage = Storage(self.mock_app)
        self.assertIsInstance(storage.backend, LocalStorage)

    @patch('core.file_management.aws_s3_storage.boto3')
    def test_s3_storage_init(self, mock_boto3):
        self.mock_app.config['TYPE_STORAGE'] = 's3'
        self.mock_app.config['AWS_ACCESS_KEY_ID'] = 'key'
        self.mock_app.config['AWS_SECRET_ACCESS_KEY'] = 'secret'
        self.mock_app.config['AWS_BUCKET_NAME'] = 'bucket'
        
        storage = Storage(self.mock_app)
        self.assertIsInstance(storage.backend, S3Storage)

    @patch('core.file_management.gc_storage.gcs')
    def test_gcs_storage_init(self, mock_gcs):
        self.mock_app.config['TYPE_STORAGE'] = 'gcs'
        self.mock_app.config['GCS_BUCKET_NAME'] = 'bucket'
        
        storage = Storage(self.mock_app)
        self.assertIsInstance(storage.backend, GoogleCloudStorage)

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

if __name__ == '__main__':
    unittest.main()
