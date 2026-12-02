import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from modules.melodi_hub.models.models import HubToolModel, HubModuleModel
from modules.melodi_hub.services.tool_service import HubToolService
from modules.melodi_hub.services.module_service import HubModuleService
from base.controllers.api.modules import ModulesAPIController


class TestHubAndBaseShortTitles(unittest.TestCase):
    def test_models_define_title_column(self):
        self.assertIn("title", HubToolModel.__table__.columns)
        self.assertIn("title", HubModuleModel.__table__.columns)
        self.assertEqual(HubToolModel.__table__.columns["title"].type.length, 200)
        self.assertEqual(HubModuleModel.__table__.columns["title"].type.length, 200)

    def test_tool_service_serializes_title(self):
        tool = HubToolModel(
            tool_id="t-1",
            name="MELODI Launcher",
            title="Assistant graphique d'installation en un clic.",
            slug="launcher",
            category="installer",
            description="<p>Description détaillée complète.</p>",
            platforms="windows,linux,mac",
            is_published=True,
        )
        data = HubToolService.serialize_tool(tool)
        self.assertEqual(data["name"], "MELODI Launcher")
        self.assertEqual(data["title"], "Assistant graphique d'installation en un clic.")
        self.assertEqual(data["description"], "<p>Description détaillée complète.</p>")

    def test_module_service_serializes_title(self):
        svc = HubModuleService(SimpleNamespace(db=None))
        mod = HubModuleModel(
            module_id="m-1",
            name="MELODI Facturation",
            title="Gestion des factures clients, taxes et PDF.",
            slug="melodi_invoicing",
            category="commerce",
            type_distribution="central",
            description="<p>Description riche et détaillée.</p>",
            review_status="approved",
            is_published=True,
        )
        data = svc.to_dict(mod)
        self.assertEqual(data["name"], "MELODI Facturation")
        self.assertEqual(data["title"], "Gestion des factures clients, taxes et PDF.")
        self.assertEqual(data["description"], "<p>Description riche et détaillée.</p>")

    def test_base_hub_catalog_api_exposes_and_searches_title(self):
        async def run():
            fake_store = {
                "status": "success",
                "hub_url": "https://hub.example.test",
                "modules": [
                    {
                        "module_id": "m-1",
                        "slug": "melodi_invoicing",
                        "name": "MELODI Facturation",
                        "title": "Devis, factures et relances automatiques.",
                        "category": "commerce",
                        "type_distribution": "central",
                        "description": "<p>Description longue avec détails techniques.</p>",
                        "latest_version": "1.2.0",
                        "publisher": {"name": "Byt3Lab"},
                    }
                ],
            }
            req = SimpleNamespace(
                query={"search": "relances"},
                module=SimpleNamespace(),
                app=SimpleNamespace(
                    module_manager=SimpleNamespace(isInstall=lambda slug: False)
                ),
            )
            captured = {}

            class DummyResponse:
                def render_json(self, payload, status_code=200):
                    captured["payload"] = payload
                    captured["status_code"] = status_code
                    return payload

            with patch(
                "base.services.hub_client_service.HubClientService.fetch_store",
                new=AsyncMock(return_value=fake_store),
            ):
                await ModulesAPIController.get_hub_catalog_api(req, DummyResponse())

            self.assertEqual(captured["status_code"], 200)
            self.assertTrue(captured["payload"]["success"])
            self.assertEqual(len(captured["payload"]["data"]), 1)
            item = captured["payload"]["data"][0]
            self.assertEqual(item["title"], "Devis, factures et relances automatiques.")
            self.assertEqual(item["name"], "MELODI Facturation")

        asyncio.run(run())

    def test_templates_render_short_title_in_lists_and_forms(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        checks = {
            "modules/melodi_hub/templates/admin/hub_admin_shell.html": [
                "tool.title || stripHtml(tool.description)",
                "mod.title || stripHtml(mod.description)",
                'v-model="form.title"',
            ],
            "modules/melodi_hub/templates/public/downloads.html": [
                "app_item.title or (t(app_item.desc_key, app_item.desc_default)|striptags)",
            ],
            "modules/melodi_hub/templates/public/download_app.html": [
                "{% if app.title %}",
            ],
            "modules/melodi_hub/templates/public/applications.html": [
                "data-title=",
                "mod.title or (mod.description",
            ],
            "modules/melodi_hub/templates/public/view_module.html": [
                "{% if module.title %}",
                "target.title or (target.description|striptags)",
            ],
            "modules/melodi_hub/templates/public/marketplace_submit_module.html": [
                'name="title"',
            ],
            "modules/melodi_hub/templates/public/marketplace_view_org.html": [
                "mod.title or (mod.description",
                'name="title"',
            ],
            "base/templates/spa/modules_shell.html": [
                'v-if="m.title"',
                'v-if="detailModule.title"',
            ],
        }
        for rel_path, snippets in checks.items():
            full_path = os.path.join(root, rel_path)
            with open(full_path, "r", encoding="utf-8") as f:
                content = f.read()
            for snippet in snippets:
                self.assertIn(snippet, content, f"Expected '{snippet}' in {rel_path}")


if __name__ == "__main__":
    unittest.main()
