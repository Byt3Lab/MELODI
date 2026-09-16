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

if __name__ == '__main__':
    unittest.main()
