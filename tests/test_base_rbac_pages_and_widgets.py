import json
import unittest
from unittest.mock import AsyncMock, MagicMock

from base.controllers.web.admin import AdminWebController
from base.controllers.web.design_system import DesignSystemWebController
from base.controllers.web.modules import ModulesWebController
from base.controllers.web.settings import SettingsWebController
from base.controllers.web.system_status import SystemStatusWebController
from base.controllers.web.themes import ThemesWebController
from core.component.registry import Registry


class TestBaseRBACPagesAndWidgets(unittest.IsolatedAsyncioTestCase):
    """Vérifie le contrôle RBAC sur toutes les pages admin de base/ et les widgets du dashboard."""

    def _make_req_res(self, user_payload: dict | None, perms_by_user: dict | None = None):
        req = MagicMock()
        req.type_request = "web"
        req.data_context = {}
        req.query = {}
        req.get_session = MagicMock(
            side_effect=lambda k, default=None: json.dumps(user_payload) if (k == "user_payload" and user_payload is not None) else default
        )
        req.app = MagicMock()
        req.app.cache = MagicMock()
        req.app.cache.get = MagicMock(
            side_effect=lambda k, default=None: (perms_by_user or {}) if k == "user_permissions" else default
        )
        res = MagicMock()
        res.send_response = AsyncMock(return_value="<h1>Accès refusé</h1>")
        res.redirect = MagicMock(return_value=("REDIRECT", 302))
        res.render_page = AsyncMock(return_value="<html>OK</html>")
        return req, res

    def test_01_all_protected_base_web_controllers_declare_required_permission(self):
        expected = {
            ModulesWebController.admin_modules: "base.modules:read",
            ModulesWebController.update: "base.settings:write",
            ModulesWebController.update_module: "base.modules:write",
            ModulesWebController.feedback: "base.modules:read",
            ThemesWebController.admin_appearance: "base.settings:read",
            SettingsWebController.admin_settings: "base.settings:read",
            SettingsWebController.hub_settings: "base.settings:read",
            SettingsWebController.settings_web_site_on: "base.settings:write",
            SettingsWebController.settings_web_sites_clear: "base.settings:write",
            AdminWebController.admin_users: "base.users:read",
            AdminWebController.local_servers: "base.settings:write",
            SystemStatusWebController.index: "base.settings:read",
            DesignSystemWebController.index: "base.settings:read",
        }
        for handler, perm in expected.items():
            self.assertEqual(
                getattr(handler, "__required_permission__", None),
                perm,
                f"Contrôleur {handler.__qualname__} devrait exiger '{perm}'",
            )

    async def test_02_unauthorized_user_gets_403_on_all_protected_pages(self):
        handlers = [
            ModulesWebController.admin_modules,
            ModulesWebController.update,
            ModulesWebController.update_module,
            ModulesWebController.feedback,
            ThemesWebController.admin_appearance,
            SettingsWebController.admin_settings,
            SettingsWebController.hub_settings,
            SettingsWebController.settings_web_site_on,
            SettingsWebController.settings_web_sites_clear,
            AdminWebController.admin_users,
            AdminWebController.local_servers,
            SystemStatusWebController.index,
            DesignSystemWebController.index,
        ]
        user = {"user_id": 42, "username": "standard_user", "is_sudo": False}

        for handler in handlers:
            req, res = self._make_req_res(user, perms_by_user={42: []})
            result = await handler(req, res)
            self.assertIsInstance(result, tuple, f"{handler.__qualname__} doit retourner (body, 403)")
            self.assertEqual(result[1], 403, f"{handler.__qualname__} doit refuser l'accès (403)")
            res.render_page.assert_not_called()

    async def test_03_authorized_user_can_access_modules_page(self):
        user = {"user_id": 7, "username": "mod_reader", "is_sudo": False}
        req, res = self._make_req_res(user, perms_by_user={7: ["base.modules:read"]})

        html = await ModulesWebController.admin_modules(req, res)
        self.assertEqual(html, "<html>OK</html>")
        res.render_page.assert_awaited_once()

    def test_04_dashboard_widgets_filtered_by_user_permissions(self):
        app = MagicMock()
        app.cache = MagicMock()
        perms_map = {
            10: [],
            20: ["base.users:read"],
            30: ["base.modules:read"],
        }
        app.cache.get = MagicMock(
            side_effect=lambda k, default=None: perms_map if k == "user_permissions" else default
        )
        registry = Registry(app)

        registry.register("dashboard", "base", {
            "title": "Aperçu général du système",
            "component": "<div>System</div>",
            "priority": 100,
            "required_permission": ["base.users:read", "base.roles:read", "base.modules:read"],
        })
        registry.register("dashboard", "mod_a", {
            "title": "Widget Modules Uniquement",
            "component": "<div>Modules</div>",
            "priority": 80,
            "required_permission": "base.modules:read",
        })
        registry.register("dashboard", "mod_b", {
            "title": "Widget Public",
            "component": "<div>Public</div>",
            "priority": 50,
            "required_permission": None,
        })

        # 1. Utilisateur sans permission : ne voit que le widget public
        no_perm_titles = [
            w["title"] for w in registry.get_zone("dashboard", user={"user_id": 10, "is_sudo": False})
        ]
        self.assertEqual(no_perm_titles, ["Widget Public"])

        # 2. Utilisateur avec base.users:read : voit Aperçu (ANY match) + Public, pas Modules Uniquement
        user_perm_titles = [
            w["title"] for w in registry.get_zone("dashboard", user={"user_id": 20, "is_sudo": False})
        ]
        self.assertEqual(user_perm_titles, ["Aperçu général du système", "Widget Public"])

        # 3. Utilisateur avec base.modules:read : voit les 3 widgets
        mod_perm_titles = [
            w["title"] for w in registry.get_zone("dashboard", user={"user_id": 30, "is_sudo": False})
        ]
        self.assertEqual(
            mod_perm_titles,
            ["Aperçu général du système", "Widget Modules Uniquement", "Widget Public"],
        )

        # 4. Super-admin (is_sudo=True) : voit tout
        sudo_titles = [
            w["title"] for w in registry.get_zone("dashboard", user={"user_id": 1, "is_sudo": True})
        ]
        self.assertEqual(
            sudo_titles,
            ["Aperçu général du système", "Widget Modules Uniquement", "Widget Public"],
        )


if __name__ == "__main__":
    unittest.main()
