import unittest
from unittest.mock import MagicMock, AsyncMock, patch
from core.page_builder import Component, Page
from core.utils.auth_manager import AuthManager
from core.routing import Request, Response
from base.controllers.web.auth import AuthWebController


class MockWidgetComp(Component):
    def __init__(self, text: str = "Mock Captcha"):
        super().__init__(module_name="base", name="mock_widget")
        self.text = text

    async def render(self, parent_context: dict | None = None) -> tuple[str, dict]:
        return f'<div class="mock-widget">{self.text}</div>', {}


class TestAuthOverlayAndFilters(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.auth_mgr = AuthManager(app=self.app)
        self.app.auth_manager = self.auth_mgr

        # Hook manager avec FilterManager réel
        from core.utils.hook_manager import HookManager
        self.app.hook_manager = HookManager()

        self.module = MagicMock()
        self.module.dirname = "base"
        self.module.app = self.app

        async def _exec_filter(hook_name, payload):
            return await self.app.hook_manager.filter.execute("base", hook_name, payload)

        self.module.execute_filter = _exec_filter

    async def test_01_auth_extension_slot_injection(self):
        """Vérifie l'injection d'un composant dans un slot (ex: before_submit) d'une page d'authentification."""
        self.auth_mgr.register_extension(
            id="recaptcha_v2",
            action="login",
            slot="before_submit",
            component=MockWidgetComp("reCAPTCHA v2 Box"),
            scripts=["https://www.google.com/recaptcha/api.js"],
            priority=10,
            label="Google reCAPTCHA",
            default_enabled=True,
            module_name="melodi_recaptcha"
        )

        comp = self.auth_mgr.get_auth_page("login")
        self.assertIsNotNone(comp)

        rendered_html, _ = await comp.render()
        self.assertIn('class="mock-widget">reCAPTCHA v2 Box</div>', rendered_html)
        js_paths = [a.path for a in comp.assets.get_sorted_js()]
        self.assertIn("https://www.google.com/recaptcha/api.js", js_paths)

    async def test_02_auth_extension_toggle_disable(self):
        """Vérifie que désactiver une extension empêche son injection dans le slot HTML."""
        self.auth_mgr.register_extension(
            id="recaptcha_v2",
            action="login",
            slot="before_submit",
            component=MockWidgetComp("reCAPTCHA v2 Box"),
            default_enabled=True
        )

        # Désactivation
        self.auth_mgr.disable_extension("recaptcha_v2")
        self.assertFalse(self.auth_mgr.is_extension_enabled("recaptcha_v2"))

        comp = self.auth_mgr.get_auth_page("login")
        rendered_html, _ = await comp.render()
        self.assertNotIn("reCAPTCHA v2 Box", rendered_html)

    async def test_03_auth_filter_before_login_blocking(self):
        """Vérifie qu'un filter hook 'auth.before_login' bloque une connexion sans validation captcha."""
        async def recaptcha_filter(payload: dict) -> dict:
            form = payload["request"].form or {}
            if not form.get("g-recaptcha-response"):
                payload["allowed"] = False
                payload["error"] = "Le test de validation anti-robot est obligatoire."
            return payload

        self.auth_mgr.register_filter(
            id="recaptcha_check",
            hook_name="auth.before_login",
            func=recaptcha_filter,
            label="Vérification Captcha",
            default_enabled=True,
            module_name="recaptcha_module"
        )

        req = MagicMock(spec=Request)
        req.method = "POST"
        req.form = {"username": "admin", "password": "password123"}
        req.query = {}
        req.app = self.app
        req.module = self.module

        resp = MagicMock(spec=Response)
        resp.session = {}
        resp.render_page = AsyncMock(return_value="RENDERED_PAGE_WITH_ERROR")

        result = await AuthWebController.login(req, resp)

        self.assertEqual(result, "RENDERED_PAGE_WITH_ERROR")
        call_args = resp.render_page.call_args[0]
        page = call_args[0]
        rendered_content = await page.render()
        self.assertIn("Le test de validation anti-robot est obligatoire.", rendered_content)

    async def test_04_auth_filter_before_login_passing(self):
        """Vérifie qu'un filter hook 'auth.before_login' autorise la connexion quand le token est valide."""
        async def recaptcha_filter(payload: dict) -> dict:
            form = payload["request"].form or {}
            if form.get("g-recaptcha-response") != "valid_token":
                payload["allowed"] = False
                payload["error"] = "Token invalide."
            return payload

        self.auth_mgr.register_filter(
            id="recaptcha_check",
            hook_name="auth.before_login",
            func=recaptcha_filter,
            default_enabled=True
        )

        req = MagicMock(spec=Request)
        req.method = "POST"
        req.form = {"username": "admin", "password": "password123", "g-recaptcha-response": "valid_token"}
        req.query = {}
        req.app = self.app
        req.module = self.module

        resp = MagicMock(spec=Response)
        resp.session = {}
        resp.set_session = MagicMock(return_value=True)
        resp.redirect = MagicMock(return_value="REDIRECTED_TO_DASHBOARD")

        with patch("base.controllers.web.auth.UserService") as mock_user_svc_cls:
            svc_inst = MagicMock()
            svc_inst.authenticate = AsyncMock(return_value={"user_id": "u1", "username": "admin"})
            mock_user_svc_cls.return_value = svc_inst

            result = await AuthWebController.login(req, resp)

        self.assertEqual(result, "REDIRECTED_TO_DASHBOARD")
        resp.redirect.assert_called_with("/admin/base")

    async def test_05_auth_filter_after_login_custom_redirect(self):
        """Vérifie qu'un filter hook 'auth.after_login' peut intercepter et modifier le redirect_url."""
        async def custom_redirect_filter(payload: dict) -> dict:
            payload["redirect_url"] = "/admin/pos"
            return payload

        self.auth_mgr.register_filter(
            id="pos_redirect",
            hook_name="auth.after_login",
            func=custom_redirect_filter,
            default_enabled=True
        )

        req = MagicMock(spec=Request)
        req.method = "POST"
        req.form = {"username": "cashier", "password": "secret"}
        req.query = {}
        req.app = self.app
        req.module = self.module

        resp = MagicMock(spec=Response)
        resp.session = {}
        resp.set_session = MagicMock(return_value=True)
        resp.redirect = MagicMock(return_value="REDIRECTED")

        with patch("base.controllers.web.auth.UserService") as mock_user_svc_cls:
            svc_inst = MagicMock()
            svc_inst.authenticate = AsyncMock(return_value={"user_id": "u2", "username": "cashier"})
            mock_user_svc_cls.return_value = svc_inst

            result = await AuthWebController.login(req, resp)

        self.assertEqual(result, "REDIRECTED")
        resp.redirect.assert_called_with("/admin/pos")

    async def test_06_auth_filter_toggle_disable(self):
        """Vérifie que la désactivation d'un filter hook annule son effet bloquant."""
        async def strict_filter(payload: dict) -> dict:
            payload["allowed"] = False
            payload["error"] = "Bloqué !"
            return payload

        self.auth_mgr.register_filter(
            id="strict_guard",
            hook_name="auth.before_login",
            func=strict_filter,
            default_enabled=True
        )

        # Désactiver le filtre
        self.auth_mgr.disable_filter("strict_guard")
        self.assertFalse(self.auth_mgr.is_filter_enabled("strict_guard"))

        req = MagicMock(spec=Request)
        req.method = "POST"
        req.form = {"username": "admin", "password": "password123"}
        req.query = {}
        req.app = self.app
        req.module = self.module

        resp = MagicMock(spec=Response)
        resp.session = {}
        resp.set_session = MagicMock(return_value=True)
        resp.redirect = MagicMock(return_value="REDIRECTED")

        with patch("base.controllers.web.auth.UserService") as mock_user_svc_cls:
            svc_inst = MagicMock()
            svc_inst.authenticate = AsyncMock(return_value={"user_id": "u1", "username": "admin"})
            mock_user_svc_cls.return_value = svc_inst

            result = await AuthWebController.login(req, resp)

        self.assertEqual(result, "REDIRECTED")

    async def test_07_auth_api_settings_endpoints(self):
        """Vérifie les endpoints API pour lister et basculer l'état des filtres et extensions."""
        from base.controllers.api.settings import SettingsAPIController

        self.auth_mgr.register_filter(
            id="test_filter",
            hook_name="auth.before_login",
            func=AsyncMock(),
            label="Test Filter"
        )
        self.auth_mgr.register_extension(
            id="test_ext",
            action="login",
            slot="before_submit",
            component=MockWidgetComp(),
            label="Test Ext"
        )

        # 1. GET /api/base/settings/auth-extensions
        req = MagicMock(spec=Request)
        req.app = self.app
        resp = MagicMock(spec=Response)
        resp.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        data, status = await SettingsAPIController.get_auth_extensions(req, resp)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]["filters"]), 1)
        self.assertEqual(data["data"]["filters"][0]["id"], "test_filter")
        self.assertEqual(len(data["data"]["extensions"]), 1)
        self.assertEqual(data["data"]["extensions"][0]["id"], "test_ext")

        # 2. POST /api/base/settings/auth-extensions/toggle (disable)
        toggle_req = MagicMock(spec=Request)
        toggle_req.app = self.app
        toggle_req.json = {"type": "filter", "id": "test_filter", "enabled": False}

        t_data, t_status = await SettingsAPIController.toggle_auth_extension(toggle_req, resp)
        self.assertEqual(t_status, 200)
        self.assertTrue(t_data["success"])
        self.assertFalse(self.auth_mgr.is_filter_enabled("test_filter"))
