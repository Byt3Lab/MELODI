import os
import sys
import unittest
from unittest.mock import MagicMock, AsyncMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.file_management.storage import Storage, LocalStorage
from base.services.storage_service_registry import (
    StorageServiceRegistry,
    StorageServiceDescriptor,
    resolve_storage_icon,
)


class TestMultiStorageService(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        StorageServiceRegistry._instance = None
        self.mock_app = MagicMock()
        del self.mock_app.app
        self.mock_app.config = {
            'PATH_DIR_STORAGE': './test_storage',
            'STORAGE_TYPE': 'local',
        }

    def test_repository_handles_none_and_app(self):
        from core.db import Repository
        from base.repositories.setting_repository import SettingRepository

        # 1. module is None should not crash with 'NoneType' object has no attribute 'app'
        repo_none = Repository(None)
        self.assertIsNone(repo_none.db)

        # 2. passing app directly
        repo_app = Repository(self.mock_app)
        self.assertEqual(repo_app.db, self.mock_app.db)

        # 3. SettingRepository with app directly
        setting_repo_app = SettingRepository(self.mock_app)
        self.assertEqual(setting_repo_app.db, self.mock_app.db)

    def test_icon_resolution(self):
        # 1. System icon name
        sys_url = resolve_storage_icon('folder')
        self.assertEqual(sys_url, '/static_base_icons?name=folder')

        # 2. Local static path
        local_url = resolve_storage_icon('/static/my_module/icon.png')
        self.assertEqual(local_url, '/static/my_module/icon.png')

        # 3. Remote URL
        remote_url = resolve_storage_icon('https://example.com/logo.svg')
        self.assertEqual(remote_url, 'https://example.com/logo.svg')

        # 4. Fallback for empty
        empty_url = resolve_storage_icon(None)
        self.assertIn('/static_base_icons?name=extension', empty_url)

    async def test_storage_service_registry_registration_and_activation(self):
        registry = StorageServiceRegistry(self.mock_app)

        # Register services dynamically in code (no infos.json needed)
        registry.register_service(StorageServiceDescriptor(
            id='local',
            name='Stockage Local',
            description='Fichiers sur disque',
            icon='folder',
            config_url='/admin/base/settings/storage/local',
            module='base'
        ))

        registry.register_service({
            'id': 'custom_cdn',
            'name': 'CDN Personnalisé',
            'description': 'Stockage via module CDN',
            'icon': '/static/cdn/logo.svg',
            'config_url': '/admin/cdn/settings',
            'module': 'melodi_cdn'
        })

        # Check registered services (includes default local, s3, gcstorage + custom_cdn)
        all_services = registry.list_services()
        self.assertEqual(len(all_services), 4)
        service_ids = [s.id for s in all_services]
        self.assertIn('local', service_ids)
        self.assertIn('s3', service_ids)
        self.assertIn('gcstorage', service_ids)
        self.assertIn('custom_cdn', service_ids)

        # Mock repository for active and default services
        mock_repo = MagicMock()
        mock_repo.get_setting = AsyncMock()
        def get_setting_mock(key):
            if key == 'active_storage_services':
                return '["local", "custom_cdn"]'
            if key == 'default_storage_backend':
                return 'custom_cdn'
            return None
        mock_repo.get_setting.side_effect = get_setting_mock

        active_ids = await registry.get_active_service_ids(mock_repo)
        self.assertEqual(active_ids, ['local', 'custom_cdn'])

        default_id = await registry.get_default_service_id(mock_repo)
        self.assertEqual(default_id, 'custom_cdn')

        enriched = await registry.list_services_enriched(mock_repo)
        local_desc = next(s for s in enriched if s.id == 'local')
        self.assertTrue(local_desc.enabled)
        self.assertFalse(local_desc.is_default)
        self.assertEqual(local_desc.resolved_icon, '/static_base_icons?name=folder')

        cdn_desc = next(s for s in enriched if s.id == 'custom_cdn')
        self.assertTrue(cdn_desc.enabled)
        self.assertTrue(cdn_desc.is_default)
        self.assertEqual(cdn_desc.resolved_icon, '/static/cdn/logo.svg')

    async def test_storage_multi_backend_dispatch(self):
        storage = Storage(self.mock_app)

        # Local backend should exist
        local_backend = storage.get_backend('local')
        self.assertIsInstance(local_backend, LocalStorage)

        # Register custom backend directly
        mock_custom_backend = MagicMock()
        mock_custom_backend.save = AsyncMock(return_value='custom_uploaded.jpg')
        mock_custom_backend.get_public_url = MagicMock(return_value='https://cdn.example.com/custom_uploaded.jpg')
        mock_custom_backend.delete = MagicMock(return_value=True)

        storage.register_backend('custom_backend', mock_custom_backend)
        self.assertEqual(storage.get_backend('custom_backend'), mock_custom_backend)

        # Save with target backend
        mock_file = MagicMock()
        mock_file.filename = 'pic.jpg'
        saved_name = await storage.save(mock_file, backend='custom_backend')
        self.assertEqual(saved_name, 'custom_uploaded.jpg')
        mock_custom_backend.save.assert_called_once()

        # URL with target backend
        url = storage.get_public_url('custom_uploaded.jpg', backend='custom_backend')
        self.assertEqual(url, 'https://cdn.example.com/custom_uploaded.jpg')
        mock_custom_backend.get_public_url.assert_called_once_with('custom_uploaded.jpg', '')

        # Delete with target backend
        storage.delete('custom_uploaded.jpg', backend='custom_backend')
        mock_custom_backend.delete.assert_called_once_with('custom_uploaded.jpg', '')

    async def test_media_service_multi_storage_upload_and_resolve(self):
        from modules.melodi_media.services.media_service import MediaService

        # Setup mock DB and storage
        storage = Storage(self.mock_app)
        mock_s3 = MagicMock()
        mock_storage_file = MagicMock()
        mock_storage_file.filename = 's3_uploaded.png'
        mock_storage_file.path_dir = 'media/2026/10'
        mock_storage_file.file_size = 1024
        mock_storage_file.mime_type = 'image/png'
        mock_storage_file.width = 100
        mock_storage_file.height = 100
        mock_storage_file.storage_backend = 's3'

        mock_s3.save = AsyncMock(return_value=mock_storage_file)
        mock_s3.get_public_url = MagicMock(return_value='https://s3.amazonaws.com/mybucket/s3_uploaded.png')
        storage.register_backend('s3', mock_s3)

        # Mock DB session context manager
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        class MockSessionContext:
            async def __aenter__(self):
                return mock_session
            async def __aexit__(self, exc_type, exc_val, exc_tb):
                return None

        self.mock_app.db.get_session = MagicMock(return_value=MockSessionContext())

        media_service = MediaService(self.mock_app)
        media_service.storage = storage

        # Registry with s3 active
        registry = StorageServiceRegistry.get_instance(self.mock_app)
        registry.register_service({
            'id': 's3',
            'name': 'Amazon S3',
            'description': 'AWS S3',
            'icon': 'cloud_queue',
            'config_url': '/admin/base/settings/storage/s3',
            'module': 'base'
        })

        with patch('base.repositories.setting_repository.SettingRepository.get_setting') as mock_get_setting:
            mock_get_setting.return_value = '["local", "s3"]'

            file_mock = MagicMock()
            file_mock.filename = 'document.png'
            file_mock.read = AsyncMock(return_value=b'test-bytes')
            file_mock.seek = AsyncMock()

            # Upload explicitly targeting 's3'
            res = await media_service.upload_media(
                file=file_mock,
                storage_backend='s3'
            )

            mock_s3.save.assert_called_once()
            self.assertEqual(res['storage_backend'], 's3')
            self.assertEqual(res['url'], 'https://s3.amazonaws.com/mybucket/s3_uploaded.png')

            # Verify public URL resolution with storage_backend
            url = media_service.get_public_url('s3_uploaded.png', path_dir='media/2026/10', storage_backend='s3')
            self.assertEqual(url, 'https://s3.amazonaws.com/mybucket/s3_uploaded.png')

    async def test_action_register_storage_service_auto_wire(self):
        from base.module import Base
        from core.file_management.custom_module_storage import CustomModuleStorage

        storage = Storage(self.mock_app)
        self.mock_app.storage = storage

        base_instance = Base(name="base", router_name="base")
        base_instance.app = self.mock_app

        # 1. Enregistrement avec backend explicite
        mock_ftp_backend = MagicMock()
        mock_ftp_backend.get_public_url.return_value = 'https://ftp.example.com/file.png'

        await base_instance.action_register_storage_service({
            'id': 'custom_ftp',
            'name': 'FTP Server',
            'description': 'Serveur FTP direct',
            'icon': 'folder',
            'config_url': '/admin/ftp/settings',
            'backend': mock_ftp_backend,
            'module': 'melodi_ftp'
        })

        retrieved_backend = storage.get_backend('custom_ftp')
        self.assertEqual(retrieved_backend, mock_ftp_backend)

        # 2. Enregistrement 100% découplé sans objet Python backend direct (module tiers)
        await base_instance.action_register_storage_service({
            'id': 'sftp_cloud',
            'name': 'SFTP Cloud',
            'description': 'SFTP managé par module tiers',
            'icon': 'cloud_circle',
            'config_url': '/admin/sftp/settings',
            'module': 'melodi_sftp'
        })

        sftp_backend = storage.get_backend('sftp_cloud')
        self.assertIsInstance(sftp_backend, CustomModuleStorage)
        self.assertEqual(sftp_backend.target_module, 'melodi_sftp')

        # 3. Test de rejet d'un backend non conforme à StorageInterface
        class IncompleteStorageBackend:
            def get_public_url(self, filename, path_dir=""):
                return "/test.png"

        bad_backend = IncompleteStorageBackend()
        bad_res = await base_instance.action_register_storage_service({
            'id': 'bad_storage',
            'name': 'Broken Storage',
            'description': 'Backend incomplet sans save/read/delete',
            'icon': 'folder',
            'config_url': '/admin/bad/settings',
            'backend': bad_backend,
            'module': 'melodi_broken'
        })

        self.assertFalse(bad_res['success'])
        self.assertIn('pas conforme', bad_res['error'])
        self.assertIn('save', bad_res['error'])
        self.assertNotIn('bad_storage', storage._backends)

        registry = StorageServiceRegistry.get_instance(self.mock_app)
        desc = registry.get_service('bad_storage')
        self.assertIsNotNone(desc)
        self.assertIn('validation_error', desc.extra)
        self.assertFalse(desc.enabled)

        # 4. Test de désenregistrement
        unreg_res = await base_instance.action_unregister_storage_service({'id': 'custom_ftp'})
        self.assertTrue(unreg_res['success'])
        self.assertIsNone(registry.get_service('custom_ftp'))
        self.assertNotIn('custom_ftp', storage._backends)

    async def test_list_storage_services_api(self):
        from modules.melodi_media.controllers.api import MediaAPIController
        from core.routing import Request, Response

        req = MagicMock()
        req.app = self.mock_app
        res = MagicMock()
        res.send_json = MagicMock(side_effect=lambda payload: payload)

        output = await MediaAPIController.list_storage_services_api(req, res)
        self.assertTrue(output.get('success'))
        self.assertIn('data', output)
        self.assertIn('all', output)
        self.assertTrue(any(s['id'] == 'local' for s in output['data']))
        self.assertTrue(any(s['id'] == 'local' for s in output['all']))
        self.assertTrue(any(s['id'] == 's3' for s in output['all']))


if __name__ == '__main__':
    unittest.main()
