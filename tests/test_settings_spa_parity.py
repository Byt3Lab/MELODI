import json
import unittest
from unittest.mock import MagicMock, AsyncMock, patch
from core.routing import Request, Response
from base.controllers.api.settings import SettingsAPIController


class TestSettingsSPAParity(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.config = MagicMock()
        self.app.config.CURRENCY = "XAF"
        self.app.config.PATH_DIR_CONFIG = "./config"
        self.app.module_manager = MagicMock()

        self.module = MagicMock()
        self.module.dirname = "base"
        self.module.app = self.app
        self.app.module_manager.modules = {"base": self.module}
        self.app.module_manager.get_module = MagicMock(return_value=self.module)

    def _create_response(self):
        resp = MagicMock(spec=Response)
        resp.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))
        return resp

    @patch("base.controllers.api.settings.SettingRepository")
    async def test_01_get_settings_extended_fields(self, mock_repo_cls):
        """Vérifie que get_settings retourne les champs étendus d'organisation et légaux."""
        mock_repo = AsyncMock()
        mock_repo.get_all_settings.return_value = {
            "org_name": "Acme Corp",
            "org_legal_name": "Acme Corporation SARL",
            "org_tax_number": "M0123456789A",
            "org_rccm": "RC/DLA/2026/B/1234",
            "org_capital": "50 000 000 XAF",
            "org_country": "CM",
            "org_currency": "XAF",
            "timezone": "Africa/Douala",
        }
        mock_repo_cls.return_value = mock_repo

        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module

        resp = self._create_response()
        data, status = await SettingsAPIController.get_settings(req, resp)

        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["org_name"], "Acme Corp")
        self.assertEqual(data["data"]["org_legal_name"], "Acme Corporation SARL")
        self.assertEqual(data["data"]["org_tax_number"], "M0123456789A")
        self.assertEqual(data["data"]["org_rccm"], "RC/DLA/2026/B/1234")
        self.assertEqual(data["data"]["org_country"], "CM")

    async def test_02_websites_management_endpoints(self):
        """Vérifie le listing et l'activation des sites web via WebSiteManager."""
        mock_ws_mgr = MagicMock()
        mock_ws_mgr.site_active = "base"
        mock_ws_mgr.get_sites.return_value = {
            "base": {"infos": {"name": "MELODI Portal", "domain": "*", "theme": "default", "version": "1.0.0"}},
            "ecommerce": {"infos": {"name": "E-Commerce Shop", "domain": "shop.melodi.local", "theme": "store", "version": "2.1.0"}}
        }
        mock_ws_mgr.set_site_active_async = AsyncMock()
        mock_ws_mgr.clear = MagicMock()
        self.app.website_manager = mock_ws_mgr

        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module

        # 1. Listing des sites
        resp = self._create_response()
        data, status = await SettingsAPIController.get_web_sites(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["active_site"], "base")
        self.assertEqual(len(data["data"]["sites"]), 2)
        self.assertTrue(data["data"]["sites"][0]["is_active"])

        # 2. Activation d'un site
        req.json = {"module_name": "ecommerce"}
        resp = self._create_response()
        data, status = await SettingsAPIController.set_active_web_site(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_ws_mgr.set_site_active_async.assert_awaited_once_with("ecommerce")

        # 3. Réinitialisation
        resp = self._create_response()
        data, status = await SettingsAPIController.clear_active_web_site(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_ws_mgr.clear.assert_called_once()

    async def test_03_currency_api(self):
        """Vérifie l'API de gestion des devises dans melodi_currency."""
        from modules.melodi_currency.controllers.api import CurrencyAPIController

        session_mock = AsyncMock()
        exec_res = MagicMock()
        exec_res.scalar_one_or_none.return_value = None
        session_mock.execute.return_value = exec_res

        session_ctx = AsyncMock()
        session_ctx.__aenter__.return_value = session_mock
        session_ctx.__aexit__.return_value = None

        self.app.db.get_session.return_value = session_ctx

        req = MagicMock(spec=Request)
        req.module = self.module
        req.module.app = self.app
        req.json = AsyncMock(return_value={"code": "EUR", "name": "Euro", "symbol": "€"})

        resp = self._create_response()
        data, status = await CurrencyAPIController.save_currency(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])

    @patch("base.controllers.api.settings.SettingRepository")
    async def test_04_storage_settings(self, mock_repo_cls):
        """Vérifie la consultation des paramètres de stockage."""
        mock_repo = AsyncMock()
        mock_repo.get_all_settings.return_value = {"storage_backend": "local"}
        mock_repo_cls.return_value = mock_repo

        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module

        resp = self._create_response()
        data, status = await SettingsAPIController.get_storage_settings(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])

    @patch("base.repositories.smtp_repository.SmtpRepository")
    async def test_05_smtp_accounts_crud(self, mock_smtp_repo_cls):
        """Vérifie les endpoints de gestion des comptes multi-SMTP."""
        mock_repo = AsyncMock()
        mock_acc = MagicMock()
        mock_acc.smtp_id = "smtp_main"
        mock_acc.name = "Serveur Principal"
        mock_acc.host = "smtp.mailgun.org"
        mock_acc.port = 587
        mock_acc.username = "postmaster"
        mock_acc.encryption = "tls"
        mock_acc.from_email = "notifications@melodi.local"
        mock_acc.is_active = True
        mock_acc.max_per_month = 5000
        mock_acc.sent_this_month = 120
        mock_acc.created_at = None

        mock_repo.get_all_accounts.return_value = [mock_acc]
        mock_repo.get_account_by_id.return_value = None
        mock_repo.create_account.return_value = mock_acc
        mock_repo.delete_account.return_value = True
        mock_smtp_repo_cls.return_value = mock_repo

        req = MagicMock(spec=Request)
        req.app = self.app

        # 1. Get Accounts
        resp = self._create_response()
        data, status = await SettingsAPIController.get_smtp_accounts(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 1)
        self.assertEqual(data["data"][0]["smtp_id"], "smtp_main")

        # 2. Save Account
        req.json = {
            "name": "Nouveau Serveur",
            "host": "smtp.sendgrid.net",
            "port": 587,
            "from_email": "hello@melodi.local",
            "encryption": "tls"
        }
        resp = self._create_response()
        data, status = await SettingsAPIController.save_smtp_account(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_repo.create_account.assert_awaited_once()

        # 3. Delete Account
        req.params = {"id": "smtp_main"}
        req.query = {}
        req.json = {}
        resp = self._create_response()
        data, status = await SettingsAPIController.delete_smtp_account(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_repo.delete_account.assert_awaited_once_with("smtp_main")

    @patch("base.controllers.api.settings.SettingRepository")
    @patch("base.services.storage_service_registry.StorageServiceRegistry")
    async def test_06_storage_settings_endpoints(self, mock_registry_cls, mock_repo_cls):
        """Vérifie la configuration multi-backend du stockage."""
        mock_repo = AsyncMock()
        mock_repo.get_all_settings.return_value = {
            "default_storage_backend": "s3",
            "storage_s3_bucket": "mon-bucket",
            "storage_local_path": "./storage"
        }
        mock_repo_cls.return_value = mock_repo

        mock_service = MagicMock()
        mock_service.to_dict.return_value = {"id": "s3", "name": "Amazon S3"}
        mock_registry = MagicMock()
        mock_registry.list_active_services = AsyncMock(return_value=[mock_service])
        mock_registry.list_services_enriched = AsyncMock(return_value=[mock_service])
        mock_registry_cls.get_instance.return_value = mock_registry

        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module

        # 1. Get Storage Settings
        resp = self._create_response()
        data, status = await SettingsAPIController.get_storage_settings(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["default_backend"], "s3")
        self.assertEqual(data["data"]["s3_bucket"], "mon-bucket")

        # 2. Save Storage Settings
        req.json = {
            "default_backend": "local",
            "local_path": "/var/data/melodi"
        }
        resp = self._create_response()
        data, status = await SettingsAPIController.save_storage_settings(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_repo.set_setting.assert_any_await("default_storage_backend", "local")
        mock_repo.set_setting.assert_any_await("storage_local_path", "/var/data/melodi")

    async def test_07_cache_realtime_stats(self):
        """Vérifie l'endpoint de métriques temps-réel du cache."""
        req = MagicMock(spec=Request)
        req.app = self.app

        resp = self._create_response()
        data, status = await SettingsAPIController.get_cache_stats(req, resp)

        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertIn("keys_count", data["data"])
        self.assertIn("hit_ratio", data["data"])
        self.assertIn("memory_usage_mb", data["data"])

    @patch("base.controllers.api.settings.SettingRepository")
    @patch("core.utils.save_config_db", new_callable=AsyncMock)
    async def test_08_save_server_workers(self, mock_save_db, mock_repo_cls):
        """Vérifie l'enregistrement du nombre de workers Hypercorn."""
        mock_repo = AsyncMock()
        mock_repo_cls.return_value = mock_repo

        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module
        req.json = {"num_workers": 4}

        resp = self._create_response()
        data, status = await SettingsAPIController.save_server_workers(req, resp)

        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["num_workers"], 4)
        mock_save_db.assert_awaited_once_with("num_workers", 4, app=self.app)
        mock_repo.set_setting.assert_awaited_once_with("num_workers", "4")

    async def test_09_test_connection_process_manager_disabled(self):
        """Vérifie le test de connexion avec le Process Manager désactivé."""
        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module
        req.json = {"type": "process_manager", "process_manager_mode": "disabled"}

        resp = self._create_response()
        data, status = await SettingsAPIController.test_connection(req, resp)

        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertIn("désactivé", data["message"])

    async def test_10_test_connection_websocket_disabled(self):
        """Vérifie le test de connexion WebSocket désactivé."""
        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module
        req.json = {"type": "websocket", "websocket_mode": "disabled"}

        resp = self._create_response()
        data, status = await SettingsAPIController.test_connection(req, resp)

        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertIn("désactivé", data["message"])

    @patch("modules.melodi_geo.repositories.geo_repository.GeoRepository")
    async def test_11_geo_crud_api(self, mock_geo_repo_cls):
        """Vérifie les opérations CRUD de base de la géographie."""
        from modules.melodi_geo.controllers.api import GeoAPIController
        mock_repo = AsyncMock()
        mock_repo.get_country_by_id.return_value = None
        mock_repo.create_country.return_value = MagicMock()
        mock_repo.delete_country.return_value = True
        mock_geo_repo_cls.return_value = mock_repo

        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module

        # 1. Save country
        req.json = {"code_iso": "CMR", "name": "Cameroun", "phone_prefix": "+237", "default_currency_code": "XAF"}
        resp = self._create_response()
        data, status = await GeoAPIController.save_country(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_repo.create_country.assert_awaited_once()

        # 2. Delete country
        req.params = {"country_id": "CMR"}
        req.query = {}
        req.json = {}
        resp = self._create_response()
        data, status = await GeoAPIController.delete_country(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        mock_repo.delete_country.assert_awaited_once_with("CMR")

    async def test_12_websites_web_controller_legacy_redirects(self):
        """Vérifie la rétrocompatibilité des routes web /admin/base/settings/web_sites/on et /web_sites_clear."""
        from base.controllers.web.settings import SettingsWebController
        mock_ws_mgr = MagicMock()
        mock_ws_mgr.list_sites = {"base": {}, "portal": {}}
        mock_ws_mgr.set_site_active = MagicMock()
        mock_ws_mgr.clear = MagicMock()
        self.app.website_manager = mock_ws_mgr

        # 1. Activation via GET
        req = MagicMock(spec=Request)
        req.app = self.app
        req.query = {"web_site": "portal"}
        resp = MagicMock(spec=Response)
        resp.redirect = MagicMock(return_value="REDIRECT_CALLED")

        result = await SettingsWebController.settings_web_site_on(req, resp)
        self.assertEqual(result, "REDIRECT_CALLED")
        mock_ws_mgr.set_site_active.assert_called_once_with("portal")
        resp.redirect.assert_called_once_with("/admin/base/settings#/websites")

        # 2. Reset via GET
        req.query = {}
        resp.redirect.reset_mock()
        result = await SettingsWebController.settings_web_sites_clear(req, resp)
        self.assertEqual(result, "REDIRECT_CALLED")
        mock_ws_mgr.clear.assert_called_once()
        resp.redirect.assert_called_once_with("/admin/base/settings#/websites")


if __name__ == "__main__":
    unittest.main()
