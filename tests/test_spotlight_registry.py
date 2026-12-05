import asyncio
import unittest
from types import SimpleNamespace

from base.services.spotlight_registry import SpotlightRegistry, resolve_spotlight_icon
from base.controllers.api.spotlight import SpotlightAPIController


class _FakeCache:
    def __init__(self, perms_by_user: dict[str, list[str]]):
        self._data = {"user_permissions": perms_by_user}

    def get(self, key: str, default=None):
        return self._data.get(key, default)


class _FakeResponse:
    def __init__(self):
        self.payload = None
        self.status = 200

    def send_json(self, data, status=200):
        self.payload = data
        self.status = status
        return self


class TestSpotlightRegistry(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        SpotlightRegistry.reset_instance()
        self.app = SimpleNamespace(
            cache=_FakeCache({
                "u_basic": ["melodi_invoicing.invoices:read"],
                "u_manager": ["melodi_invoicing.invoices:read", "melodi_invoicing.invoices:create"],
            })
        )
        self.registry = SpotlightRegistry.get_instance(self.app)

    def tearDown(self):
        SpotlightRegistry.reset_instance()

    def test_01_register_commands_rbac_and_unregister(self):
        """Vérifie l'enregistrement par module, le filtrage RBAC et le désenregistrement."""
        self.registry.register_commands(
            [
                {
                    "id": "inv:list",
                    "title": "Liste des factures",
                    "mode": "/",
                    "url": "/admin/invoicing",
                    "required_permission": "melodi_invoicing.invoices:read",
                    "priority": 80,
                },
                {
                    "id": "inv:create",
                    "title": "Créer une facture",
                    "mode": ">",
                    "url": "/admin/invoicing#/new",
                    "required_permission": "melodi_invoicing.invoices:create",
                    "priority": 90,
                },
                {
                    "id": "inv:public",
                    "title": "Aide Facturation",
                    "mode": ">",
                    "url": "/admin/invoicing#/help",
                    "priority": 50,
                },
            ],
            module_name="melodi_invoicing",
        )

        basic_user = {"user_id": "u_basic", "username": "alice", "is_sudo": False}
        manager_user = {"user_id": "u_manager", "username": "bob", "is_sudo": False}
        sudo_user = {"user_id": "u_root", "username": "root", "is_sudo": True}

        basic_ids = [c["id"] for c in self.registry.get_catalog_for_user(basic_user)["commands"]]
        self.assertIn("inv:list", basic_ids)
        self.assertIn("inv:public", basic_ids)
        self.assertNotIn("inv:create", basic_ids)

        manager_ids = [c["id"] for c in self.registry.get_catalog_for_user(manager_user)["commands"]]
        self.assertEqual(manager_ids, ["inv:create", "inv:list", "inv:public"])

        sudo_ids = [c["id"] for c in self.registry.get_catalog_for_user(sudo_user)["commands"]]
        self.assertEqual(len(sudo_ids), 3)

        removed = self.registry.unregister_module("melodi_invoicing")
        self.assertEqual(removed["commands"], 3)
        self.assertEqual(self.registry.get_catalog_for_user(sudo_user)["commands"], [])

    def test_02_icon_resolution_and_subpage_children_rbac(self):
        """Vérifie la résolution d'icônes et le filtrage RBAC des sous-pages."""
        self.assertIn("receipt_long", resolve_spotlight_icon("receipt_long"))
        self.assertEqual(resolve_spotlight_icon("/custom/icon.svg"), "/custom/icon.svg")

        self.registry.register_command(
            {
                "id": "inv:sub",
                "title": "Actions Facturation",
                "action_type": "subpage",
                "children": [
                    {
                        "id": "inv:sub:create",
                        "title": "Nouvelle facture",
                        "url": "/admin/invoicing#/new",
                        "required_permission": "melodi_invoicing.invoices:create",
                    }
                ],
            },
            module_name="melodi_invoicing",
        )

        basic_user = {"user_id": "u_basic", "is_sudo": False}
        manager_user = {"user_id": "u_manager", "is_sudo": False}

        self.assertEqual(self.registry.get_catalog_for_user(basic_user)["commands"], [])
        manager_cmds = self.registry.get_catalog_for_user(manager_user)["commands"]
        self.assertEqual(len(manager_cmds), 1)
        self.assertEqual(len(manager_cmds[0]["children"]), 1)

    async def test_03_targeted_routing_no_fanout_cache_and_isolation(self):
        """Vérifie le routage strict query:<module>[.<filtre>], le cache TTL et l'isolation d'erreur."""
        calls = {"invoice": 0, "other_mod": 0}

        async def invoice_provider(query, user, ctx):
            calls["invoice"] += 1
            return [
                {
                    "id": f"inv:{query}",
                    "title": f"Facture #{query}",
                    "subtitle": "Client Alpha",
                    "url": f"/admin/invoicing#/{query}",
                    "priority": 90,
                }
            ]

        async def other_module_provider(query, user, ctx):
            calls["other_mod"] += 1
            return [{"id": "other:1", "title": "Ne doit pas être appelé"}]

        async def slow_provider(query, user, ctx):
            await asyncio.sleep(0.5)
            return [{"id": "slow:1", "title": "Trop lent"}]

        async def broken_provider(query, user, ctx):
            raise RuntimeError("Erreur simulée")

        self.registry.register_provider({
            "id": "inv:invoice",
            "module": "melodi_invoicing",
            "filter_name": "invoice",
            "label": "Factures",
            "see_all_url_template": "/admin/invoicing/#/?q={query}",
            "see_all_label": "Voir toutes les factures pour « {query} »",
            "handler": invoice_provider,
            "required_permission": "melodi_invoicing.invoices:read",
        })
        self.registry.register_provider({
            "id": "inv:slow",
            "module": "melodi_invoicing",
            "filter_name": "slow",
            "label": "Lent",
            "handler": slow_provider,
            "timeout_seconds": 0.05,
        })
        self.registry.register_provider({
            "id": "inv:broken",
            "module": "melodi_invoicing",
            "filter_name": "broken",
            "label": "Cassé",
            "handler": broken_provider,
        })
        self.registry.register_provider({
            "id": "other:item",
            "module": "other_module",
            "filter_name": "item",
            "label": "Autre",
            "handler": other_module_provider,
        })

        basic_user = {"user_id": "u_basic", "is_sudo": False}

        # 1. target="" -> 0 fan-out DB
        res_none = await self.registry.query_providers(query="1042", target="", user=basic_user)
        self.assertEqual(res_none["items"], [])
        self.assertEqual(calls["invoice"], 0)
        self.assertEqual(calls["other_mod"], 0)

        # 2. target="melodi_invoicing.invoice" -> 1 seul provider appelé
        res_one = await self.registry.query_providers(query="1042", target="melodi_invoicing.invoice", user=basic_user)
        self.assertEqual(len(res_one["items"]), 1)
        self.assertEqual(res_one["items"][0]["title"], "Facture #1042")
        self.assertFalse(res_one["cached"])
        self.assertEqual(calls["invoice"], 1)
        self.assertEqual(calls["other_mod"], 0)

        # 3. 2e appel identique -> servi depuis le cache TTL (0 appel handler supplémentaire)
        res_cached = await self.registry.query_providers(query="1042", target="melodi_invoicing.invoice", user=basic_user)
        self.assertTrue(res_cached["cached"])
        self.assertEqual(calls["invoice"], 1)

        # 4. target="melodi_invoicing" (module complet) -> timeout/erreur isolés, other_module jamais appelé
        res_mod = await self.registry.query_providers(query="2048", target="melodi_invoicing", user=basic_user)
        self.assertEqual(len(res_mod["items"]), 1)
        self.assertEqual(res_mod["items"][0]["title"], "Facture #2048")
        self.assertEqual(calls["other_mod"], 0)

        # 5. Catalogue RBAC expose target & see_all pour les utilisateurs autorisés uniquement
        basic_provs = self.registry.get_catalog_for_user(basic_user)["providers"]
        inv_meta = next(p for p in basic_provs if p["target"] == "melodi_invoicing.invoice")
        self.assertEqual(inv_meta["see_all_url_template"], "/admin/invoicing/#/?q={query}")

        no_perm_user = {"user_id": "u_nobody", "is_sudo": False}
        res_denied = await self.registry.query_providers(query="1042", target="melodi_invoicing.invoice", user=no_perm_user)
        self.assertEqual(res_denied["items"], [])

    async def test_04_api_controller_auth_and_responses(self):
        """Vérifie que l'API Spotlight exige une authentification et renvoie catalog/query."""
        unauth_req = SimpleNamespace(app=self.app, data_context={}, query_params={})
        resp = _FakeResponse()
        await SpotlightAPIController.get_catalog(unauth_req, resp)
        self.assertEqual(resp.status, 401)

        self.registry.register_command(
            {"id": "base:ping", "title": "Ping", "url": "/admin", "mode": ">"},
            module_name="base",
        )
        auth_req = SimpleNamespace(
            app=self.app,
            data_context={"user_payload": {"user_id": "u_root", "is_sudo": True}},
            query={"q": "", "target": ""},
        )
        resp_ok = _FakeResponse()
        await SpotlightAPIController.get_catalog(auth_req, resp_ok)
        self.assertEqual(resp_ok.status, 200)
        self.assertTrue(resp_ok.payload["success"])
        self.assertEqual(resp_ok.payload["commands"][0]["id"], "base:ping")

        async def _demo_user_handler(query, user, ctx):
            return [{"id": "u:1", "title": f"user_{query}", "url": "/admin/base/users#/users/1"}]

        self.registry.register_provider({
            "id": "base:query_user",
            "module": "base",
            "filter_name": "user",
            "label": "Utilisateurs",
            "handler": _demo_user_handler,
        })
        query_req = SimpleNamespace(
            app=self.app,
            data_context={"user_payload": {"user_id": "u_root", "is_sudo": True}},
            query={"q": "alice", "target": "base.user"},
        )
        resp_q = _FakeResponse()
        await SpotlightAPIController.query(query_req, resp_q)
        self.assertEqual(resp_q.status, 200)
        self.assertEqual(len(resp_q.payload["items"]), 1)
        self.assertEqual(resp_q.payload["items"][0]["title"], "user_alice")

    async def test_05_i18n_dynamic_translation_and_lang_cache(self):
        """Vérifie la traduction dynamique fr/en des commandes/providers et l'isolation du cache par langue."""
        class _FakeModule:
            def t(self, key, default="", lang=None):
                table = {
                    ("demo.title", "fr"): "Créer une facture",
                    ("demo.title", "en"): "Create invoice",
                    ("demo.label", "fr"): "Factures",
                    ("demo.label", "en"): "Invoices",
                }
                return table.get((key, lang), default)

        self.app.module_manager = SimpleNamespace(modules={"demo_mod": _FakeModule()})
        self.registry.register_command(
            {
                "id": "demo:create",
                "title": "Créer une facture",
                "title_key": "demo.title",
                "url": "/admin/demo#/new",
            },
            module_name="demo_mod",
        )

        seen_langs = []

        async def _lang_handler(query, user, ctx):
            seen_langs.append(ctx.get("lang"))
            return [{"id": "d:1", "title": f"Item ({ctx.get('lang')})", "url": "/admin/demo#/1"}]

        self.registry.register_provider(
            {
                "id": "demo:search",
                "module": "demo_mod",
                "filter_name": "item",
                "label": "Factures",
                "label_key": "demo.label",
                "handler": _lang_handler,
            },
            module_name="demo_mod",
        )

        sudo_user = {"user_id": "u_root", "is_sudo": True}
        cat_fr = self.registry.get_catalog_for_user(sudo_user, lang="fr")
        cat_en = self.registry.get_catalog_for_user(sudo_user, lang="en")
        self.assertEqual(cat_fr["commands"][0]["title"], "Créer une facture")
        self.assertEqual(cat_en["commands"][0]["title"], "Create invoice")
        self.assertEqual(cat_fr["providers"][0]["label"], "Factures")
        self.assertEqual(cat_en["providers"][0]["label"], "Invoices")

        q_fr = await self.registry.query_providers("test", target="demo_mod.item", user=sudo_user, lang="fr")
        q_en = await self.registry.query_providers("test", target="demo_mod.item", user=sudo_user, lang="en")
        self.assertEqual(q_fr["items"][0]["title"], "Item (fr)")
        self.assertEqual(q_en["items"][0]["title"], "Item (en)")
        self.assertEqual(seen_langs, ["fr", "en"])


if __name__ == "__main__":
    unittest.main()
