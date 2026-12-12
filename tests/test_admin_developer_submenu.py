import json
import unittest
from pathlib import Path
from types import SimpleNamespace


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _DummyBaseForNav:
    """Capture les appels à register_navigation() sans charger l'application complète."""

    def __init__(self, server_mode: str = "central"):
        self.app = SimpleNamespace(config=SimpleNamespace(SERVER_MODE=server_mode))
        self.nav_items = []

    def register_navigation(self, **kwargs):
        self.nav_items.append(kwargs)


class TestAdminDeveloperSubmenu(unittest.TestCase):
    def test_sidebar_navigation_separates_simple_and_developer_items(self):
        from base.module import Base

        dummy = _DummyBaseForNav(server_mode="central")
        Base.add_navigation(dummy)

        labels = [item["label"] for item in dummy.nav_items]
        self.assertIn("Gestion", labels)
        self.assertIn("Développeur", labels)
        self.assertNotIn("Système", labels)

        gestion = next(item for item in dummy.nav_items if item["label"] == "Gestion")
        self.assertTrue(gestion.get("required_permission"), "Gestion doit déclarer required_permission")

        gestion_child_labels = [c["label"] for c in gestion["children"]]
        self.assertIn("Paramètres", gestion_child_labels)
        self.assertNotIn("Mise à jour de l'application", gestion_child_labels)

        params = next(c for c in gestion["children"] if c["label"] == "Paramètres")
        param_urls = {c["url"] for c in params["children"]}
        self.assertEqual(
            param_urls,
            {
                "/admin/base/settings",
                "/admin/base/appearance",
                "/admin/base/appearance#/languages",
                "/admin/base/settings#/storage",
                "/admin/base/settings#/websites",
            },
        )

        developer = next(item for item in dummy.nav_items if item["label"] == "Développeur")
        self.assertTrue(developer.get("required_permission"), "Développeur doit déclarer required_permission")
        dev_urls = {c["url"] for c in developer["children"]}
        expected_dev_urls = {
            "/admin/base/system-status",
            "/admin/base/errors",
            "/admin/base/users#/logs",
            "/admin/base/update",
            "/admin/base/settings/hub",
            "/admin/base/settings#/deployment",
            "/admin/base/settings#/server",
            "/admin/base/settings#/cache",
            "/admin/base/settings#/tasks",
            "/admin/base/settings#/auth-extensions",
            "/admin/design-system",
        }
        self.assertEqual(dev_urls, expected_dev_urls)

        for child in developer["children"]:
            self.assertTrue(
                child.get("required_permission"),
                f"L'entrée Développeur '{child['label']}' doit déclarer required_permission",
            )

    def test_base_dashboard_has_collapsed_developer_section(self):
        html = (PROJECT_ROOT / "base/templates/base_dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="admin-developer-tools"', html)
        self.assertIn('data-testid="admin-developer-section"', html)
        self.assertNotIn('<details class="ds-card p-3 p-md-4 mt-4" id="admin-developer-tools" open', html)
        self.assertIn("dashboard.dev_section_title", html)
        self.assertIn("dashboard.dev_warning", html)
        self.assertIn("/admin/base/system-status", html)
        self.assertIn("/admin/base/update", html)
        self.assertIn("/admin/base/settings#/deployment", html)
        self.assertIn("/admin/base/errors", html)
        self.assertIn("/admin/design-system", html)

    def test_settings_spa_has_developer_submenu_and_warning(self):
        ts_src = (PROJECT_ROOT / "base/static/spa/settings/app.ts").read_text(encoding="utf-8")
        js_compiled = (PROJECT_ROOT / "base/static/spa/settings/app.js").read_text(encoding="utf-8")
        shell_html = (PROJECT_ROOT / "base/templates/spa/settings_shell.html").read_text(encoding="utf-8")

        for content in (ts_src, js_compiled):
            self.assertIn("settings-dev-toggle", content)
            self.assertIn("settings-dev-submenu", content)
            self.assertIn("settings-dev-warning", content)
            self.assertIn("devMenuOpen", content)

        self.assertIn("window.__MELODI_SETTINGS_I18N__", shell_html)
        self.assertIn('data-testid="general-engines-details"', shell_html)

    def test_i18n_parity_for_developer_submenu_keys(self):
        settings_fr = json.loads((PROJECT_ROOT / "base/langs/fr/admin_settings.json").read_text(encoding="utf-8"))
        settings_en = json.loads((PROJECT_ROOT / "base/langs/en/admin_settings.json").read_text(encoding="utf-8"))
        for key in (
            "settings.page_title",
            "settings.page_subtitle",
            "settings.general_nav_group",
            "settings.dev_section_title",
            "settings.dev_badge",
            "settings.dev_warning_title",
            "settings.dev_warning_desc",
            "settings.dev_back_general",
            "settings.engines_summary",
        ):
            self.assertIn(key, settings_fr, f"Clé FR manquante: {key}")
            self.assertIn(key, settings_en, f"Clé EN manquante: {key}")

        dash_fr = json.loads((PROJECT_ROOT / "base/langs/fr/admin_dashboard.json").read_text(encoding="utf-8"))
        dash_en = json.loads((PROJECT_ROOT / "base/langs/en/admin_dashboard.json").read_text(encoding="utf-8"))
        for key in (
            "dashboard.dev_section_title",
            "dashboard.dev_section_subtitle",
            "dashboard.dev_badge",
            "dashboard.dev_warning",
            "dashboard.infra_card",
            "dashboard.infra_card_desc",
            "dashboard.errors_card",
            "dashboard.errors_card_desc",
            "dashboard.hub_card",
            "dashboard.hub_card_desc",
            "dashboard.design_system_card",
            "dashboard.design_system_card_desc",
        ):
            self.assertIn(key, dash_fr, f"Clé FR manquante: {key}")
            self.assertIn(key, dash_en, f"Clé EN manquante: {key}")


if __name__ == "__main__":
    unittest.main()
