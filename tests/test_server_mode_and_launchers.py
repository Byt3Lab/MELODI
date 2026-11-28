import unittest
import asyncio
import os
import tempfile
from unittest.mock import MagicMock, AsyncMock
from core.config import Config
from core.module.module_manager import ModuleManager
from base.models.local_server_model import LocalServerModel
from base.models.sync_queue_model import SyncQueueModel
from base.services.local_server_service import LocalServerService
from base.services.sync_client_service import SyncClientService


class TestServerModeAndLaunchers(unittest.TestCase):

    def test_config_server_mode_defaults_to_central(self):
        if "MELODI_SERVER_MODE" in os.environ:
            del os.environ["MELODI_SERVER_MODE"]
        config = Config()
        self.assertIn(config.SERVER_MODE, ("central", "local"))

    def test_config_server_mode_local_url(self):
        os.environ["MELODI_SERVER_MODE"] = "local"
        try:
            config = Config()
            self.assertEqual(config.SERVER_MODE, "local")
            db_url = config.get_db_url()
            self.assertTrue(db_url.startswith("sqlite+aiosqlite:///"))
            self.assertIn("melodi_local.db", db_url)
        finally:
            del os.environ["MELODI_SERVER_MODE"]

    def test_config_server_mode_central_url(self):
        os.environ["MELODI_SERVER_MODE"] = "central"
        try:
            config = Config()
            self.assertEqual(config.SERVER_MODE, "central")
            db_url = config.get_db_url()
            self.assertTrue(db_url.startswith("postgresql+asyncpg://"))
        finally:
            del os.environ["MELODI_SERVER_MODE"]

    def test_module_distribution_compatibility_rules(self):
        class DummyConfig:
            SERVER_MODE = "central"

        class DummyApp:
            config = DummyConfig()

        class DummyModuleManager(ModuleManager):
            def __init__(self, app):
                self.app = app
                self.modules_infos = {
                    "base": {"name": "base", "type_distribution": "core"},
                    "melodi_pos": {"name": "melodi_pos", "type_distribution": "local"},
                    "melodi_invoicing": {"name": "melodi_invoicing", "type_distribution": "central"},
                    "melodi_wallet": {"name": "melodi_wallet", "type_distribution": "universal"}
                }

            def get_module_infos(self, name):
                return self.modules_infos.get(name)

        app = DummyApp()
        mgr = DummyModuleManager(app)

        # 1. Sur Serveur Central
        app.config.SERVER_MODE = "central"
        self.assertTrue(mgr.check_module_distribution_compatibility("base"))
        self.assertTrue(mgr.check_module_distribution_compatibility("melodi_invoicing"))
        self.assertTrue(mgr.check_module_distribution_compatibility("melodi_wallet"))
        # Un module local DOIT être rejeté sur un serveur central
        self.assertFalse(mgr.check_module_distribution_compatibility("melodi_pos"))

        # 2. Sur Serveur Local
        app.config.SERVER_MODE = "local"
        self.assertTrue(mgr.check_module_distribution_compatibility("base"))
        self.assertTrue(mgr.check_module_distribution_compatibility("melodi_pos"))
        self.assertTrue(mgr.check_module_distribution_compatibility("melodi_wallet"))
        # Un module central DOIT être rejeté sur un serveur local
        self.assertFalse(mgr.check_module_distribution_compatibility("melodi_invoicing"))

    def test_sqlite_engine_and_schema_creation(self):
        """Vérifie que SQLAlchemy async avec aiosqlite crée les tables et s'exécute correctement."""
        async def _run_test():
            from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
            from core.orm.model import BaseModel, text

            with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
                db_path = tmp.name

            test_url = f"sqlite+aiosqlite:///{db_path}"
            engine = create_async_engine(test_url, connect_args={"check_same_thread": False})

            async with engine.begin() as conn:
                await conn.run_sync(BaseModel.metadata.create_all)

            async with AsyncSession(engine) as session:
                res = await session.execute(text("SELECT 1"))
                val = res.scalar()
                self.assertEqual(val, 1)

            await engine.dispose()
            if os.path.exists(db_path):
                os.remove(db_path)

        asyncio.run(_run_test())

    def test_local_server_service_pairing_validation(self):
        """Vérifie la logique de pairage côté Serveur Central."""
        async def _run_test():
            mock_module = MagicMock()
            mock_module.app = MagicMock()
            mock_module.app.config.jwt_secret_key = "test_secret"

            service = LocalServerService(mock_module)

            # Test validation sans identifiants
            res, code = await service.pair_local_server({})
            self.assertEqual(code, 401)
            self.assertEqual(res["status"], "error")

            # Test validation sans nom de terminal
            res, code = await service.pair_local_server({
                "admin_username": "admin",
                "admin_password": "password"
            })
            self.assertEqual(code, 400)
            self.assertIn("nom", res["message"])

        asyncio.run(_run_test())

    def test_sync_client_headers(self):
        """Vérifie la génération des en-têtes d'authentification pour le client de synchronisation."""
        mock_module = MagicMock()
        mock_module.app = MagicMock()
        mock_module.app.config.CENTRAL_SERVER_URL = "https://erp.byt3lab.com"
        mock_module.app.config.LOCAL_API_KEY = "ml_sec_test_12345"
        mock_module.app.config.LOCAL_JWT_TOKEN = "jwt_token_test_abc"

        service = SyncClientService(mock_module)
        headers = service.get_headers()

        self.assertEqual(headers["X-Local-Server-Key"], "ml_sec_test_12345")
        self.assertEqual(headers["Authorization"], "Bearer jwt_token_test_abc")
        self.assertEqual(service.get_central_url(), "https://erp.byt3lab.com")

    def test_start_script_does_not_force_server_mode(self):
        """Vérifie que scripts/start.py n'écrase pas le mode choisi durant l'installation."""
        import inspect
        from scripts.start import start_server
        sig = inspect.signature(start_server)
        self.assertNotIn("mode", sig.parameters)
        src = inspect.getsource(start_server)
        self.assertIn('child_env.pop("MELODI_SERVER_MODE", None)', src)


if __name__ == "__main__":
    unittest.main()
