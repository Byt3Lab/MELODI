import os
import unittest
from types import SimpleNamespace
from quart import Quart


class TestMaintenanceMode(unittest.IsolatedAsyncioTestCase):
    """Vérifie la suppression du mode debug et le comportement du mode maintenance."""

    def test_debug_mode_removed_from_ui_and_ts(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        shell_path = os.path.join(root, "base", "templates", "spa", "settings_shell.html")
        ts_path = os.path.join(root, "base", "static", "spa", "settings", "views", "GeneralSettingsView.ts")

        with open(shell_path, "r", encoding="utf-8") as f:
            shell_html = f.read()
        with open(ts_path, "r", encoding="utf-8") as f:
            ts_src = f.read()

        self.assertNotIn("debugModeSwitch", shell_html)
        self.assertNotIn("debug_mode", shell_html)
        self.assertNotIn("debug_mode", ts_src)
        self.assertIn("maintenanceSwitch", shell_html)
        self.assertIn("maintenance_mode", ts_src)

    def test_maintenance_exempt_paths(self):
        from base.module import module as base_module

        # Routes administratives et essentielles exemptées
        self.assertTrue(base_module._is_maintenance_exempt_path("/admin"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/admin/"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/admin/login"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/admin/base/settings"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/api/admin/users"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/api/base/settings"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/static/base/melodi.png"))
        self.assertTrue(base_module._is_maintenance_exempt_path("/static_base_icons"))
        self.assertTrue(
            base_module._is_maintenance_exempt_path(
                "/api/melodi_invoicing/invoices",
                referer="http://localhost:3000/admin/melodi_invoicing",
            )
        )

        # Routes publiques et APIs non-admin bloquées
        self.assertFalse(base_module._is_maintenance_exempt_path("/"))
        self.assertFalse(base_module._is_maintenance_exempt_path("/boutique"))
        self.assertFalse(base_module._is_maintenance_exempt_path("/api/public/catalog"))
        self.assertFalse(
            base_module._is_maintenance_exempt_path(
                "/api/melodi_invoicing/invoices",
                referer="http://localhost:3000/boutique",
            )
        )

    async def test_maintenance_hook_responses(self):
        from base.module import Base

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        template_dir = os.path.join(root, "base", "templates")

        quart_app = Quart(__name__, template_folder=template_dir)
        quart_app.secret_key = "test-secret"

        @quart_app.route("/")
        async def public_home():
            return "Public OK", 200

        @quart_app.route("/admin/base/settings")
        async def admin_settings():
            return "Admin OK", 200

        @quart_app.route("/api/public/ping")
        async def public_api():
            return {"ok": True}, 200

        class _ServerWrapper:
            def __init__(self, app):
                self.app = app

            def before_request(self):
                def decorator(f):
                    self.app.before_request(f)
                    return f
                return decorator

        fake_app = SimpleNamespace(
            server=_ServerWrapper(quart_app),
            config=SimpleNamespace(
                MAINTENANCE_MODE=True,
                DEFAULT_LANG="fr",
                infos_org={"name": "BYT3LAB"},
            ),
            default_global_template_context={
                "org_name": "BYT3LAB",
                "org_logo_path": "/static/base/melodi.png",
                "org_favicon_url": "/static/base/icon.png",
            },
        )

        test_base = Base(name="base", router_name="base")
        test_base.app = fake_app
        test_base.t = lambda key, default=None, **kw: default or key
        test_base._register_maintenance_hook()

        client = quart_app.test_client()

        # 1. Maintenance ON : page publique -> 503 HTML
        res_public = await client.get("/")
        self.assertEqual(res_public.status_code, 503)
        body_public = await res_public.get_data(as_text=True)
        self.assertIn("Site temporairement indisponible", body_public)
        self.assertIn("/admin", body_public)

        # 2. Maintenance ON : API publique -> 503 JSON
        res_api = await client.get("/api/public/ping")
        self.assertEqual(res_api.status_code, 503)
        json_api = await res_api.get_json()
        self.assertFalse(json_api["success"])
        self.assertTrue(json_api["maintenance"])

        # 3. Maintenance ON : partie administrative -> 200 OK
        res_admin = await client.get("/admin/base/settings")
        self.assertEqual(res_admin.status_code, 200)
        self.assertEqual(await res_admin.get_data(as_text=True), "Admin OK")

        # 4. Maintenance OFF : page publique -> 200 OK
        fake_app.config.MAINTENANCE_MODE = False
        res_public_off = await client.get("/")
        self.assertEqual(res_public_off.status_code, 200)
        self.assertEqual(await res_public_off.get_data(as_text=True), "Public OK")


if __name__ == "__main__":
    unittest.main()
