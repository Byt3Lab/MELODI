from __future__ import annotations

import json
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from modules.byt3lab_bws.config import Byt3labBwsTables, MODULE_NAME, PREFIX_TABLE
from modules.byt3lab_bws.module import Byt3labBwsModule
from modules.byt3lab_bws.services.bws_client import BwsApiClient, BwsClientError


class TestByt3labBwsModule(unittest.IsolatedAsyncioTestCase):
    def test_module_metadata_and_naming(self):
        mod_dir = os.path.join("modules", "byt3lab_bws")
        with open(os.path.join(mod_dir, "infos.json"), encoding="utf-8") as f:
            infos = json.load(f)
        self.assertEqual(infos["name"], "byt3lab_bws")
        self.assertIn("base", infos["depends"])
        self.assertIn("httpx>=0.27.0", infos["depends_python"])

        # Dynamic SQL table prefixes
        self.assertEqual(MODULE_NAME, "byt3lab_bws")
        self.assertTrue(Byt3labBwsTables.SETTINGS.startswith(PREFIX_TABLE))
        self.assertTrue(Byt3labBwsTables.ORG_LINKS.startswith(PREFIX_TABLE))

    def test_permissions_and_roles_declared(self):
        mod = Byt3labBwsModule()
        perms = [p.name for p in mod._get_permissions()]
        for expected in ("console:access", "admin:read", "admin:manage", "admin:audit", "settings:manage"):
            self.assertIn(expected, perms)

        roles = [r.slug for r in mod._get_roles()]
        self.assertIn("bws_client", roles)
        self.assertIn("bws_operator", roles)
        self.assertIn("bws_admin", roles)

    def test_i18n_packs_exist(self):
        for lang in ("fr", "en"):
            msg_path = os.path.join("modules", "byt3lab_bws", "langs", lang, "messages.json")
            self.assertTrue(os.path.isfile(msg_path), f"Missing {msg_path}")
            with open(msg_path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("bws.brand", data)
            self.assertIn("bws.admin.title", data)

    async def test_bws_client_injects_bff_headers(self):
        client = BwsApiClient(module=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b'{"status":"ok"}'
        mock_response.json.return_value = {"status": "ok"}

        captured = {}

        async def fake_request(method, url, params=None, json=None, headers=None):
            captured["method"] = method
            captured["url"] = url
            captured["headers"] = headers or {}
            return mock_response

        mock_http_client = AsyncMock()
        mock_http_client.request = AsyncMock(side_effect=fake_request)
        mock_cm = AsyncMock()
        mock_cm.__aenter__.return_value = mock_http_client

        with patch("modules.byt3lab_bws.services.bws_client.httpx.AsyncClient", return_value=mock_cm):
            data, status = await client.request(
                "GET",
                "/api/v1/admin/stats",
                actor={"email": "ops@byt3lab.com", "name": "Ops"},
                is_admin=True,
                authenticated=True,
            )

        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertIn("X-BWS-Service-Token", captured["headers"])
        self.assertEqual(captured["headers"]["X-BWS-Actor-Email"], "ops@byt3lab.com")
        self.assertEqual(captured["headers"]["X-BWS-Actor-Admin"], "true")

    async def test_bws_client_raises_on_api_error(self):
        client = BwsApiClient(module=None)
        mock_response = MagicMock()
        mock_response.status_code = 409
        mock_response.content = b'{"message":"REGION_UNAVAILABLE"}'
        mock_response.json.return_value = {"message": "REGION_UNAVAILABLE"}

        mock_http_client = AsyncMock()
        mock_http_client.request = AsyncMock(return_value=mock_response)
        mock_cm = AsyncMock()
        mock_cm.__aenter__.return_value = mock_http_client

        with patch("modules.byt3lab_bws.services.bws_client.httpx.AsyncClient", return_value=mock_cm):
            with self.assertRaises(BwsClientError) as ctx:
                await client.request("POST", "/api/v1/deployments", actor={"email": "a@b.c"})

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("REGION_UNAVAILABLE", ctx.exception.message)

    async def test_module_load_registers_routes_admin_and_website(self):
        from core.routing import Router

        mod = Byt3labBwsModule()
        mod.dirname = "byt3lab_bws"
        mod.router = Router(id="APPLICATION_byt3lab_bws", module=mod)
        mod.admin_router = Router(id="byt3lab_bws_admin", module=mod)
        mod.api_router = Router(id="byt3lab_bws_api", module=mod)
        mod.api_admin_router = Router(id="byt3lab_bws_api_admin", type_router="api", module=mod)

        mock_app = MagicMock()
        mock_app.db = MagicMock()
        mock_app.db.create_all = AsyncMock()
        mock_app.website_manager = MagicMock()
        mock_app.navigation_manager = MagicMock()
        mod.app = mock_app
        mod.register_navigation = MagicMock()

        await mod.load()

        # Permissions & roles populated
        self.assertTrue(len(mod.permissions) >= 5)
        self.assertTrue(len(mod.roles) >= 3)

        # Admin router matches /admin/byt3lab_bws and /admin/byt3lab_bws/
        root_admin_router = Router(id="admin")
        root_admin_router.add_router(mod.admin_router, url_prefix="byt3lab_bws")
        ctrl_no_slash = root_admin_router.match("/byt3lab_bws", "GET")[0]
        ctrl_with_slash = root_admin_router.match("/byt3lab_bws/", "GET")[0]
        self.assertIsNotNone(ctrl_no_slash)
        self.assertIsNotNone(ctrl_with_slash)

        # Public & Console bilingual SEO routes registered on self.router
        for path in (
            "/",
            "/lg-fr",
            "/lg-fr/",
            "/lg-en",
            "/lg-en/",
            "/pricing",
            "/lg-fr/pricing",
            "/lg-en/pricing",
            "/regions",
            "/lg-fr/regions",
            "/lg-en/regions",
            "/console",
            "/console/",
            "/lg-fr/console",
            "/lg-fr/console/",
            "/lg-en/console",
            "/lg-en/console/",
        ):
            ctrl = mod.router.match(path, "GET")[0]
            self.assertIsNotNone(ctrl, f"Route {path} not matched on mod.router")

        # Website registered in WebSiteManager
        mock_app.website_manager.register_site.assert_called_once()
        call_kwargs = mock_app.website_manager.register_site.call_args.kwargs
        self.assertEqual(call_kwargs["module_name"], "byt3lab_bws")
        self.assertIs(call_kwargs["router"], mod.router)

        # Navigation registered with explicit required_permission
        mod.register_navigation.assert_called_once()

    async def test_public_web_controller_renders_without_template_kwarg_error(self):
        from modules.byt3lab_bws.controllers.public_web import BwsPublicWebController

        mock_request = MagicMock()
        mock_request.path = "/lg-en/"
        mock_request.headers = {"host": "localhost:3000"}
        mock_request.scheme = "http"
        mock_request.session = {}
        mock_request.query = {}
        mock_request.app = MagicMock()
        mock_request.app.website_manager = MagicMock(site_active="byt3lab_bws")
        mock_request.module = MagicMock()
        mock_request.module.t = MagicMock(side_effect=lambda key, default="", **kwargs: default or key)

        mock_response = MagicMock()
        mock_response.render_page = AsyncMock(return_value="<html>ok</html>")

        with patch.object(BwsPublicWebController, "_fetch_public", new=AsyncMock(return_value=([], False))):
            for handler, expected_nav in (
                (BwsPublicWebController.home, "home"),
                (BwsPublicWebController.pricing, "pricing"),
                (BwsPublicWebController.regions, "regions"),
            ):
                mock_response.render_page.reset_mock()
                res = await handler(mock_request, mock_response)
                self.assertEqual(res, "<html>ok</html>")
                mock_response.render_page.assert_awaited_once()
                page = mock_response.render_page.call_args.args[0]
                self.assertEqual(page.root_component.context.get("active_nav"), expected_nav)
                self.assertEqual(page.root_component.context.get("current_lang"), "en")
                self.assertEqual(page.root_component.context.get("site_prefix"), "/lg-en")
                self.assertEqual(page.root_component.context.get("console_url"), "/lg-en/console")
                self.assertEqual(page.root_component.context.get("alt_fr_url"), "/lg-fr/")
                self.assertEqual(page.root_component.context.get("alt_en_url"), "/lg-en/")

    def test_all_templates_render_with_real_url_helper(self):
        import jinja2
        from core.utils.url import _url

        tpl_root = os.path.join("modules", "byt3lab_bws", "templates")
        env = jinja2.Environment(loader=jinja2.FileSystemLoader(tpl_root))
        ctx = {
            "_url": _url,
            "t": lambda key, default="", **kwargs: default or key,
            "current_lang": "fr",
            "site_prefix": "/lg-fr",
            "base_prefix": "",
            "console_url": "/lg-fr/console",
            "alt_fr_url": "/lg-fr/",
            "alt_en_url": "/lg-en/",
            "alt_fr_full": "http://localhost:3000/lg-fr/",
            "alt_en_full": "http://localhost:3000/lg-en/",
            "canonical_url": "http://localhost:3000/lg-fr/",
            "active_nav": "home",
            "page_title": "Byt3Lab Web Services",
            "meta_description": "Sovereign PaaS",
            "current_year": 2026,
            "api_online": True,
            "regions": [{"code": "eu-west-fr", "name": "France", "country_code": "FR", "is_available": True}],
            "available_regions_count": 1,
            "apps": [{"id": "melodi", "name": "MELODI ERP", "category": "ERP", "min_memory_mb": 1024}],
            "plans": [{"code": "starter", "name": "Starter", "monthly_price_cents": 2900, "currency": "EUR", "cpu_cores": 2, "memory_mb": 2048, "storage_gb": 40}],
        }

        for rel_tpl in (
            "public/bws_layout.html",
            "public/bws_header.html",
            "public/bws_footer.html",
            "public/home.html",
            "public/pricing.html",
            "public/regions.html",
            "console/index.html",
            "admin/index.html",
        ):
            html = env.get_template(rel_tpl).render(**ctx)
            self.assertTrue(len(html) > 50, f"Template {rel_tpl} rendered empty")
            self.assertNotIn("bootstrap.min.css", html, f"Forbidden bootstrap.min.css found in {rel_tpl}")
            if rel_tpl == "console/index.html":
                self.assertIn("<!DOCTYPE html>", html)
                self.assertIn("<!-- MELODI_HEAD_STYLES -->", html)
                self.assertIn("<!-- MELODI_BODY_SCRIPTS -->", html)
                self.assertIn("utils/api.js", html)


if __name__ == "__main__":
    unittest.main()
