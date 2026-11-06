import os
import pytest
from unittest.mock import MagicMock, AsyncMock
from core.routing import Request, Response
from base.controllers.api.branches import BranchesAPIController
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
                assert "export const " in content
                assert "delimiters: ['[[', ']]']" in content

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
        """Vérifie que les 6 templates de shell SPA contiennent des skeletons anti-FOUC."""
        shells = [
            "base/templates/spa/contacts_shell.html",
            "base/templates/spa/branches_shell.html",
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
