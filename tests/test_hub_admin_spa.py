import asyncio
import json
import os
import re
import unittest
from unittest.mock import AsyncMock, MagicMock

from modules.melodi_hub.controllers.web import HubWebController
from modules.melodi_hub.controllers.api import HubAPIController

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HUB_DIR = os.path.join(BASE_DIR, "modules", "melodi_hub")
ICONS_DIR = os.path.join(BASE_DIR, "base", "static", "icons")
SHELL_PATH = os.path.join(HUB_DIR, "templates", "admin", "hub_admin_shell.html")
SPA_DIR = os.path.join(HUB_DIR, "static", "spa", "admin")


class TestHubAdminSpa(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_shell_template_structure_and_zero_fouc(self):
        self.assertTrue(os.path.isfile(SHELL_PATH), "hub_admin_shell.html must exist")
        with open(SHELL_PATH, encoding="utf-8") as f:
            content = f.read()

        # Root mount point & skeleton loader
        self.assertIn('id="hub-admin-app"', content)
        self.assertIn("ds-skeleton-", content)

        # All expected SPA templates
        expected_templates = [
            "tpl-hub-shell",
            "tpl-hub-dashboard",
            "tpl-hub-tools-list",
            "tpl-hub-tool-form",
            "tpl-hub-tool-detail",
            "tpl-hub-releases-list",
            "tpl-hub-release-form",
            "tpl-hub-release-detail",
            "tpl-hub-modules-list",
            "tpl-hub-module-form",
            "tpl-hub-module-detail",
            "tpl-hub-orgs-list",
            "tpl-hub-org-detail",
            "tpl-hub-languages-list",
            "tpl-hub-language-form",
            "tpl-hub-bugs-list",
            "tpl-hub-testimonials-list",
            "tpl-hub-settings",
        ]
        for tpl_id in expected_templates:
            self.assertIn(f'id="{tpl_id}"', content, f"Missing template #{tpl_id}")

        # Forbidden external icon fonts
        self.assertNotIn("material-symbols-outlined", content)

    def test_all_system_icons_exist_in_base_static_icons(self):
        with open(SHELL_PATH, encoding="utf-8") as f:
            content = f.read()
        icon_names = set(re.findall(r"_url\('icons',\s*\{'name':\s*'([a-z0-9_]+)'", content))
        self.assertGreater(len(icon_names), 15, "Shell should use system icons via _url('icons', ...)")
        for name in sorted(icon_names):
            svg_path = os.path.join(ICONS_DIR, f"{name}.svg")
            self.assertTrue(os.path.isfile(svg_path), f"System icon '{name}.svg' missing in base/static/icons/")

    def test_i18n_keys_present_in_fr_and_en(self):
        with open(SHELL_PATH, encoding="utf-8") as f:
            content = f.read()
        used_keys = set(re.findall(r"t\('hub_admin\.([a-z0-9_]+)'", content))
        self.assertGreater(len(used_keys), 50)

        for lang in ("fr", "en"):
            msg_path = os.path.join(HUB_DIR, "langs", lang, "messages.json")
            with open(msg_path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("hub_admin", data, f"Missing 'hub_admin' namespace in {lang}/messages.json")
            catalog = data["hub_admin"]
            missing = [k for k in sorted(used_keys) if k not in catalog]
            self.assertEqual(missing, [], f"Missing hub_admin keys in {lang}/messages.json: {missing}")

    def test_typescript_and_scss_compliance(self):
        # Compiled artifacts must exist
        self.assertTrue(os.path.isfile(os.path.join(SPA_DIR, "app.js")))
        self.assertTrue(os.path.isfile(os.path.join(SPA_DIR, "hub_admin.css")))

        # Check TS sources for forbidden patterns
        forbidden = ["@ts-nocheck", "window.Vue", "fetch(", "confirm(", "prompt(", "alert(", "material-symbols-outlined"]
        ts_files = []
        for root, _, files in os.walk(SPA_DIR):
            for f in files:
                if f.endswith(".ts"):
                    ts_files.append(os.path.join(root, f))
        self.assertGreaterEqual(len(ts_files), 10)
        for path in ts_files:
            with open(path, encoding="utf-8") as fh:
                src = fh.read()
            for bad in forbidden:
                self.assertNotIn(bad, src, f"Forbidden pattern '{bad}' found in {path}")

        # Obsolete admin_*_app.ts and templates/admin/admin_*.html must be removed
        js_dir = os.path.join(HUB_DIR, "static", "js")
        obsolete_js = [f for f in os.listdir(js_dir) if f.startswith("admin_") and f.endswith("_app.ts")]
        self.assertEqual(obsolete_js, [])

    def test_no_legacy_admin_routes_registered(self):
        with open(os.path.join(HUB_DIR, "module.py"), encoding="utf-8") as f:
            src = f.read()
        admin_routes = re.findall(r'self\.admin_router\.add_route\("([^"]*)"', src)
        self.assertEqual(admin_routes, ["", "/"], f"Only SPA root routes should be registered, found: {admin_routes}")
        for legacy in ("admin_tools", "admin_releases", "admin_modules", "admin_organizations", "admin_languages", "admin_bugs", "admin_testimonials", "admin_settings"):
            self.assertFalse(hasattr(HubWebController, legacy), f"Legacy handler '{legacy}' should be removed")

    def test_admin_spa_controller_zero_db_queries(self):
        async def run():
            req = MagicMock()
            req.module = MagicMock()
            req.module.t = lambda k, d="": d
            req.get_admin_layout = lambda comp: comp
            resp = MagicMock()
            captured_page = None

            async def fake_render_page(page):
                nonlocal captured_page
                captured_page = page
                return "OK"

            resp.render_page = fake_render_page
            res = await HubWebController.admin_spa(req, resp)
            self.assertEqual(res, "OK")
            self.assertIsNotNone(captured_page)
            # Ensure no DB access was attempted
            req.app.db.get_session.assert_not_called()

        self.loop.run_until_complete(run())

    def test_v1_api_routes_require_authentication(self):
        async def run():
            from modules.melodi_hub.controllers.api import HubJwtManager

            for handler in (
                HubAPIController.check_updates,
                HubAPIController.list_store_tools,
                HubAPIController.get_tool_details,
                HubAPIController.list_store_modules,
                HubAPIController.get_module_details,
                HubAPIController.download_package,
                HubAPIController.list_store_languages,
                HubAPIController.check_languages_updates,
                HubAPIController.report_bug,
                HubAPIController.submit_testimonial,
            ):
                req = MagicMock()
                req.headers = {}
                req.query = {}
                req.get_session = MagicMock(return_value=None)
                req.data_context = {}
                resp = MagicMock()
                captured = {}

                def fake_json(data, status_code=200):
                    captured["status"] = status_code
                    captured["data"] = data
                    return data

                resp.render_json = fake_json
                await handler(req, resp)
                self.assertEqual(captured.get("status"), 401, f"{handler.__name__} must reject unauthenticated requests with 401")

            # Verify forged sig_ token is rejected and real HS256 token is accepted
            mock_app = MagicMock()
            mock_app.module_manager = None
            ok_forged, _ = await HubJwtManager.verify_token(mock_app, "eyJ0eXAiOiJKV1QifQ.eyJzdWIiOiJ0ZXN0In0.sig_forged")
            self.assertFalse(ok_forged)

            real_token = await HubJwtManager.generate_token(mock_app, "hub_api_sec_12345678")
            ok_real, payload = await HubJwtManager.verify_token(mock_app, real_token)
            self.assertTrue(ok_real)
            self.assertEqual(payload["api_key"], "hub_api_sec_12345678")

        self.loop.run_until_complete(run())

    def test_admin_api_rbac_protection(self):
        req = MagicMock()
        req.get_session = MagicMock(return_value=None)
        req.data_context = {}
        ok, status, _ = HubAPIController._require_admin_auth(req, "hub:read")
        self.assertFalse(ok)
        self.assertEqual(status, 401)

        # Authenticated user without permission -> 403
        req.get_session = MagicMock(return_value={"user_id": "u1", "is_sudo": False})
        req.app = MagicMock()
        req.app.cache = {"user_permissions": {"u1": []}}
        ok, status, _ = HubAPIController._require_admin_auth(req, "hub:write")
        self.assertFalse(ok)
        self.assertEqual(status, 403)

        # Authenticated user with hub:write -> 200
        req.app.cache = {"user_permissions": {"u1": ["hub:write"]}}
        ok, status, _ = HubAPIController._require_admin_auth(req, "hub:write")
        self.assertTrue(ok)
        self.assertEqual(status, 200)

        # Sudo -> 200
        req.get_session = MagicMock(return_value={"user_id": "u0", "is_sudo": True})
        ok, status, _ = HubAPIController._require_admin_auth(req, "hub:write")
        self.assertTrue(ok)
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
