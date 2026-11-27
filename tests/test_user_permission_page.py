import unittest
from unittest.mock import MagicMock
import json

from core.page_builder import Component, Page, ComponentRegistry
from core.routing.response import Response


class TestUserPermissionPage(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.registry = ComponentRegistry()
        ComponentRegistry.set_default(self.registry)

        self.mock_user = {
            "user_id": "usr_123",
            "username": "alice",
            "is_sudo": False,
        }

        self.user_perms = [
            "base.users:read",
            "base.users:create",
            "melodi_pos.orders:create",
            "melodi_pos.orders:read",
            "melodi_pos.terminal:*",
            "commerce.invoices:read",
        ]

        self.base_context = {
            "current_user": self.mock_user,
            "user_permissions": self.user_perms,
            "component_registry": self.registry,
            "app_version": "1.0.0"
        }

    async def test_01_no_injection_by_default(self):
        """Sans inject_permissions, aucun bloc __MELODI_USER_PERMISSIONS__ ne doit être présent."""
        root = Component("melodi_pos", "root", template_str="<div><h1>Test</h1><!-- MELODI_BODY_SCRIPTS --></div>")
        page = Page("Test No Permissions", root, context=self.base_context)

        html = await page.render()
        self.assertNotIn('id="__MELODI_USER_PERMISSIONS__"', html)

    async def test_02_inject_permissions_default_current_module(self):
        """Avec inject_permissions=True, seules les permissions du module de rendu (melodi_pos) sont injectées."""
        root = Component("melodi_pos", "root", template_str="<div><h1>POS</h1><!-- MELODI_BODY_SCRIPTS --></div>")
        page = Page("POS Page", root, context=self.base_context, module_name="melodi_pos")

        # Appel avec inject_permissions=True
        html = await page.render(inject_permissions=True)
        self.assertIn('id="__MELODI_USER_PERMISSIONS__"', html)

        # Extraction du payload JSON
        start = html.find('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">')
        end = html.find('</script>', start)
        raw_json = html[start + len('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">'):end].strip()
        data = json.loads(raw_json)

        self.assertEqual(data["user_id"], "usr_123")
        self.assertEqual(data["username"], "alice")
        self.assertFalse(data["is_sudo"])
        self.assertEqual(data["modules"], ["melodi_pos"])

        # Vérifier que seules les permissions melodi_pos.* sont incluses
        expected_perms = [
            "melodi_pos.orders:create",
            "melodi_pos.orders:read",
            "melodi_pos.terminal:*",
        ]
        self.assertEqual(data["permissions"], expected_perms)
        self.assertNotIn("base.users:read", data["permissions"])
        self.assertNotIn("commerce.invoices:read", data["permissions"])

    async def test_03_inject_permissions_list_of_modules(self):
        """Avec inject_permissions=['base', 'commerce'], seules les permissions de ces modules sont injectées."""
        root = Component("base", "root", template_str="<div><!-- MELODI_BODY_SCRIPTS --></div>")
        page = Page("Multi Modules", root, context=self.base_context)
        page.inject_permissions(["base", "commerce"])

        html = await page.render()
        self.assertIn('id="__MELODI_USER_PERMISSIONS__"', html)

        start = html.find('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">')
        end = html.find('</script>', start)
        raw_json = html[start + len('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">'):end].strip()
        data = json.loads(raw_json)

        self.assertEqual(set(data["modules"]), {"base", "commerce"})
        self.assertIn("base.users:read", data["permissions"])
        self.assertIn("base.users:create", data["permissions"])
        self.assertIn("commerce.invoices:read", data["permissions"])
        self.assertNotIn("melodi_pos.orders:create", data["permissions"])

    async def test_04_inject_permissions_all_wildcard(self):
        """Avec inject_permissions='*', toutes les permissions utilisateur sont injectées."""
        root = Component("base", "root", template_str="<div><!-- MELODI_BODY_SCRIPTS --></div>")
        page = Page("All Permissions", root, context=self.base_context)

        html = await page.render(inject_permissions="*")
        self.assertIn('id="__MELODI_USER_PERMISSIONS__"', html)

        start = html.find('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">')
        end = html.find('</script>', start)
        raw_json = html[start + len('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">'):end].strip()
        data = json.loads(raw_json)

        self.assertEqual(data["permissions"], self.user_perms)
        self.assertEqual(data["modules"], ["*"])

    async def test_05_sudo_user_flag(self):
        """Vérifie que le flag is_sudo est fidèlement transmis pour les super-utilisateurs."""
        sudo_context = dict(self.base_context)
        sudo_context["current_user"] = {
            "user_id": "usr_sudo",
            "username": "root_admin",
            "is_sudo": True
        }

        root = Component("base", "root", template_str="<div><!-- MELODI_BODY_SCRIPTS --></div>")
        page = Page("Sudo Admin", root, context=sudo_context)

        html = await page.render(inject_permissions=True)
        start = html.find('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">')
        end = html.find('</script>', start)
        data = json.loads(html[start + len('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">'):end].strip())

        self.assertTrue(data["is_sudo"])
        self.assertEqual(data["username"], "root_admin")

    async def test_06_response_render_page_integration(self):
        """Vérifie que Response.render_page transmet inject_permissions et infère le module du contrôleur."""
        mock_module = MagicMock()
        mock_module.name = "melodi_restaurant"
        mock_module.app = MagicMock()
        mock_module.app.default_global_template_context = {}
        mock_module.app.running_config = None
        mock_module.app.websocket_port = None
        mock_module.module_template_context = {}

        # Simuler base inject_user_context
        base_mod = MagicMock()
        async def mock_inject():
            return {
                "current_user": self.mock_user,
                "user_permissions": [
                    "melodi_restaurant.tables:read",
                    "melodi_restaurant.dishes:create",
                    "base.users:read"
                ]
            }
        base_mod.inject_user_context = mock_inject
        mock_module.app.module_manager.modules = {"base": base_mod, "melodi_restaurant": mock_module}

        response = Response()
        response.set_module(mock_module)

        root = Component("melodi_restaurant", "root", template_str="<div>Restaurant<!-- MELODI_BODY_SCRIPTS --></div>")
        page = Page("Restaurant", root)

        html = await response.render_page(page, inject_permissions=True)
        self.assertIn('id="__MELODI_USER_PERMISSIONS__"', html)

        start = html.find('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">')
        end = html.find('</script>', start)
        data = json.loads(html[start + len('<script id="__MELODI_USER_PERMISSIONS__" type="application/json">'):end].strip())

        self.assertEqual(data["modules"], ["melodi_restaurant"])
        self.assertEqual(data["permissions"], [
            "melodi_restaurant.tables:read",
            "melodi_restaurant.dishes:create"
        ])
        self.assertNotIn("base.users:read", data["permissions"])


if __name__ == "__main__":
    unittest.main()
