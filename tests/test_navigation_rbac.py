import unittest
from types import SimpleNamespace

from core.component.registry import Registry
from modules.melodi_hub.controllers.web import HubWebController
from modules.melodi_hub.module import HubModule


class _DummyModule(HubModule):
    def __init__(self, registry, dirname):
        self.app = SimpleNamespace(registry=registry)
        self.dirname = dirname


class TestNavigationRBAC(unittest.TestCase):
    def _build_registry(self):
        app = SimpleNamespace(cache={"user_permissions": {}}, admin_router=None)
        registry = Registry(app)
        app.registry = registry

        # Register melodi_hub navigation
        hub_mod = _DummyModule(registry, "melodi_hub")
        hub_mod.register_navigation(
            id="hub_root",
            label="MELODI Hub",
            icon="name=cloud_download&fill=white",
            url="/admin/melodi_hub#/",
            priority=70,
            required_permission="melodi_hub.hub:read",
            children=[
                {"label": "Tableau de Bord", "url": "/admin/melodi_hub#/", "required_permission": "melodi_hub.hub:read"},
                {"label": "Paramètres & Clé JWT", "url": "/admin/melodi_hub#/settings", "required_permission": "melodi_hub.hub:write"},
            ],
        )

        # Register byt3lab_app navigation
        byt3lab_mod = _DummyModule(registry, "byt3lab_app")
        byt3lab_mod.register_navigation(
            id="byt3lab_app_admin",
            label="BYT3LAB Contenu",
            icon="name=language&fill=white",
            url="/admin/byt3lab_app",
            priority=60,
            required_permission="byt3lab_app.byt3lab_app:read",
            children=[
                {"label": "Tableau de bord", "url": "/admin/byt3lab_app#/", "required_permission": "byt3lab_app.byt3lab_app:read"},
                {"label": "Réglages du site", "url": "/admin/byt3lab_app#/settings", "required_permission": "byt3lab_app.byt3lab_app:settings"},
            ],
        )
        return app, registry

    def test_hub_admin_spa_requires_permission(self):
        self.assertEqual(
            getattr(HubWebController.admin_spa, "__required_permission__", None),
            "melodi_hub.hub:read",
        )

    def test_navigation_hidden_for_unauthorized_user(self):
        app, registry = self._build_registry()
        app.cache["user_permissions"]["u1"] = []
        nav = registry.get_zone("navigation", user={"user_id": "u1", "is_sudo": False})
        self.assertEqual(nav, [])

    def test_navigation_filtered_by_module_read_permissions(self):
        app, registry = self._build_registry()
        app.cache["user_permissions"]["u_hub"] = ["melodi_hub.hub:read"]
        nav_hub = registry.get_zone("navigation", user={"user_id": "u_hub", "is_sudo": False})
        self.assertEqual([i["id"] for i in nav_hub], ["hub_root"])
        self.assertEqual([c["label"] for c in nav_hub[0]["children"]], ["Tableau de Bord"])

        app.cache["user_permissions"]["u_b3l"] = ["byt3lab_app.byt3lab_app:read"]
        nav_b3l = registry.get_zone("navigation", user={"user_id": "u_b3l", "is_sudo": False})
        self.assertEqual([i["id"] for i in nav_b3l], ["byt3lab_app_admin"])
        self.assertEqual([c["label"] for c in nav_b3l[0]["children"]], ["Tableau de bord"])

    def test_navigation_shows_all_for_sudo(self):
        _, registry = self._build_registry()
        nav = registry.get_zone("navigation", user={"user_id": "admin", "is_sudo": True})
        self.assertEqual([i["id"] for i in nav], ["hub_root", "byt3lab_app_admin"])
        self.assertEqual(len(nav[0]["children"]), 2)
        self.assertEqual(len(nav[1]["children"]), 2)


if __name__ == "__main__":
    unittest.main()
