import os
import pytest
from unittest.mock import MagicMock, AsyncMock
from core.routing import Request, Response
from modules.melodi_branches.controllers.api import BranchesAPIController
from base.controllers.api.users import UsersAPIController
from base.controllers.api.settings import SettingsAPIController


class DummyResponse(Response):
    def __init__(self):
        super().__init__()
        self.sent_json = None
        self.status_code = 200

    def send_json(self, data, status: int = 200):
        self.sent_json = data
        self.status_code = status
        return data


class TestBaseSPAExtended:
    """Tests d'intégration et unitaires pour les fonctionnalités avancées des 6 SPAs."""

    @pytest.mark.anyio
    async def test_01_components_files_exist(self):
        """Vérifie que les 4 composants réutilisables MelodiJS existent."""
        comp_dir = "base/static/components"
        expected = [
            "melodi-geo-cascade.js",
            "melodi-branch-select.js",
            "melodi-contact-select.js",
            "melodi-media-picker.js",
        ]
        for f in expected:
            path = os.path.join(comp_dir, f)
            assert os.path.exists(path), f"Composant manquant : {path}"
            with open(path, "r", encoding="utf-8") as fp:
                content = fp.read()
                assert "export" in content
                assert "delimiters" in content

    @pytest.mark.anyio
    async def test_02_switch_branch_api(self):
        """Vérifie le basculement d'agence active en session via l'API REST."""
        req = MagicMock(spec=Request)
        req.json = {"branch_id": "branch-douala"}
        req.get_session = MagicMock(return_value='{"user_id": "u1", "is_sudo": true, "branches": []}')
        res = DummyResponse()
        res.set_session = MagicMock()

        result = await BranchesAPIController.switch_branch(req, res)
        assert result.get("success") is True
        assert result.get("active_branch") == "branch-douala"
        res.set_session.assert_called_once()


    @pytest.mark.anyio
    async def test_03_regenerate_secret_api(self):
        """Vérifie la régénération de clé secrète via l'API REST."""
        req = MagicMock(spec=Request)
        req.app = MagicMock()
        req.app.config = MagicMock()
        req.app.cache = MagicMock()
        res = DummyResponse()

        result = await UsersAPIController.regenerate_secret(req, res)
        assert result.get("success") is True
        assert "Régénérée" in result.get("message", "") or "régénérée" in result.get("message", "")

    @pytest.mark.anyio
    async def test_04_settings_cache_clear_and_email_test(self):
        """Vérifie les endpoints de vidage de cache et test d'email."""
        req = MagicMock(spec=Request)
        req.app = MagicMock()
        req.app.cache = MagicMock()
        req.app.cache.clear = AsyncMock()
        req.json = {"email": "test@melodi.local"}
        res = DummyResponse()

        cache_res = await SettingsAPIController.clear_cache(req, res)
        assert cache_res.get("success") is True

        email_res = await SettingsAPIController.test_email(req, res)
        assert email_res.get("success") is True
        assert "test@melodi.local" in email_res.get("message", "")

    @pytest.mark.anyio
    async def test_05_shells_contain_skeletons(self):
        """Vérifie que les templates de shell SPA de base contiennent des skeletons anti-FOUC."""
        shells = [
            "base/templates/spa/users_shell.html",
            "base/templates/spa/settings_shell.html",
            "base/templates/spa/modules_shell.html",
            "base/templates/spa/appearance_shell.html",
        ]
        for s in shells:
            with open(s, "r", encoding="utf-8") as fp:
                html = fp.read()
                assert "ds-skeleton-line" in html, f"Le shell {s} doit contenir un squelette anti-FOUC"
                assert "type=\"module\"" in html, f"Le shell {s} doit charger un script module"

    @pytest.mark.anyio
    async def test_06_settings_advanced_endpoints(self):
        """Vérifie les endpoints avancés de settings (metrics, license, process-manager, websocket)."""
        req = MagicMock(spec=Request)
        req.module = MagicMock()
        req.module.app = MagicMock()
        req.app = req.module.app
        req.app.websocket_manager = MagicMock()
        req.app.websocket_manager.check_availability = AsyncMock()
        req.app.websocket_manager.is_available = True
        req.app.websocket_manager.status = None
        req.app.websocket_manager.ping = AsyncMock(return_value={"success": True, "latency_ms": 12})
        repo_mock = MagicMock()
        repo_mock.get_setting = AsyncMock(return_value="native")
        repo_mock.set_setting = AsyncMock()
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr("base.controllers.api.settings.SettingRepository", lambda m: repo_mock)
            res = DummyResponse()

            metrics_res = await SettingsAPIController.get_server_metrics(req, res)
            assert metrics_res.get("success") is True
            assert "cpu_count" in metrics_res["data"]
            assert "ram_total_gb" in metrics_res["data"]

            lic_res = await SettingsAPIController.get_license(req, res)
            assert lic_res.get("success") is True
            assert "license_status" in lic_res["data"]

            from modules.melodi_pm.controllers.api import ProcessManagerAPIController
            pm_res = await ProcessManagerAPIController.get_status(req, res)
            assert pm_res.get("success") is True

            from modules.melodi_ws.controllers.api import WebSocketAPIController
            ws_res = await WebSocketAPIController.get_status(req, res)
            assert ws_res.get("success") is True

            ping_res = await WebSocketAPIController.test_ping(req, res)
            assert "success" in ping_res

    @pytest.mark.anyio
    async def test_07_modules_hub_catalog_and_bulk_action(self):
        """Vérifie le catalogue Hub en ligne et les actions groupées."""
        from base.controllers.api.modules import ModulesAPIController
        req = MagicMock(spec=Request)
        req.app = MagicMock()
        req.app.module_manager = MagicMock()
        req.app.module_manager.isInstall = MagicMock(return_value=False)
        req.app.module_manager.on_module = AsyncMock()
        req.app.reload = MagicMock()
        req.query = {"category": "commerce"}
        res = DummyResponse()
        res.render_json = lambda d, status_code=200: d

        catalog_res = await ModulesAPIController.get_hub_catalog_api(req, res)
        assert catalog_res.get("success") is True
        assert len(catalog_res["data"]) > 0
        assert catalog_res["data"][0]["category"] == "commerce"

        req.json = {"action": "enable", "modules": ["melodi_invoicing"]}
        bulk_res = await ModulesAPIController.bulk_action_api(req, res)
        assert bulk_res.get("success") is True
        assert len(bulk_res["results"]) == 1
        assert bulk_res["results"][0]["status"] == "enabled"
