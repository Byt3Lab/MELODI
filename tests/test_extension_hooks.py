import unittest
from unittest.mock import MagicMock, AsyncMock, patch

from core.module import Permission, RoleDefinition, Role, BranchCategory
from base.utils import resolve_entity_translation
from base.module import Base
from core.routing import Request, Response
from base.controllers.api.users import UsersAPIController
from base.controllers.api.branches import BranchesAPIController


class TestExtensionHooksAndI18n(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.config = MagicMock()
        self.app.config.LANG = "fr"
        self.app.module_manager = MagicMock()
        self.app.module_manager.modules = {}
        self.app.init_rbac_cache = AsyncMock()

        self.base_module = Base(name="base", router_name="base_router")
        self.base_module.init(app=self.app, dirname="base")
        self.base_module.permissions = self.base_module._get_permissions()
        self.base_module.branch_categories = self.base_module._get_branch_categories()
        self.base_module.contact_categories = self.base_module._get_contact_categories()
        self.app.module_manager.modules["base"] = self.base_module

    def test_01_core_entity_classes_i18n_support(self):
        """Vérifie que les classes du Core acceptent title_key et description_key."""
        mock_mod = MagicMock()
        mock_mod.dirname = "fleet"

        # Permission
        perm = Permission(
            mock_mod,
            "vehicles:read",
            description="Consulter les véhicules",
            title_key="fleet.perm_vehicles_read_title",
            description_key="fleet.perm_vehicles_read_desc"
        )
        self.assertEqual(perm.id, "fleet.vehicles:read")
        self.assertEqual(perm.title_key, "fleet.perm_vehicles_read_title")
        self.assertEqual(perm.description_key, "fleet.perm_vehicles_read_desc")
        self.assertEqual(perm.description, "Consulter les véhicules")

        # RoleDefinition et alias Role
        role = RoleDefinition(
            mock_mod,
            slug="fleet_manager",
            name="Gestionnaire de flotte",
            title_key="fleet.role_manager_title",
            description_key="fleet.role_manager_desc",
            permissions=["fleet.vehicles:read"]
        )
        self.assertEqual(role.slug, "fleet_manager")
        self.assertEqual(role.title_key, "fleet.role_manager_title")
        self.assertEqual(role.description_key, "fleet.role_manager_desc")
        self.assertEqual(role.permissions, ["fleet.vehicles:read"])

        # BranchCategory
        cat = BranchCategory(
            mock_mod,
            slug="garage",
            name="Garage",
            icon="bi-wrench",
            title_key="fleet.branch_category_garage_title",
            description_key="fleet.branch_category_garage_desc"
        )
        self.assertEqual(cat.slug, "garage")
        self.assertEqual(cat.icon, "bi-wrench")
        self.assertEqual(cat.title_key, "fleet.branch_category_garage_title")
        self.assertEqual(cat.description_key, "fleet.branch_category_garage_desc")

    def test_02_i18n_resolver_priority(self):
        """Vérifie la résolution de traduction : module propriétaire -> base -> fallback."""
        # 1. Fallback si clé absente
        res_fallback = resolve_entity_translation(self.app, None, default_text="Texte par défaut")
        self.assertEqual(res_fallback, "Texte par défaut")

        # 2. Traduction via module propriétaire
        fleet_mock = MagicMock()
        fleet_mock.t = MagicMock(return_value="Flotte de véhicules")
        self.app.module_manager.modules["fleet"] = fleet_mock

        res_mod = resolve_entity_translation(
            self.app,
            key="fleet.title",
            default_text="Fallback",
            module_name="fleet",
            lang="fr"
        )
        self.assertEqual(res_mod, "Flotte de véhicules")
        fleet_mock.t.assert_called_with("fleet.title", default=None, lang="fr")

        # 3. Traduction via base module pour clés base
        res_base_fr = resolve_entity_translation(
            self.app,
            key="base.perm_users_read_title",
            default_text="Fallback",
            module_name="base",
            lang="fr"
        )
        self.assertEqual(res_base_fr, "Consulter les utilisateurs")

        res_base_en = resolve_entity_translation(
            self.app,
            key="base.perm_users_read_title",
            default_text="Fallback",
            module_name="base",
            lang="en"
        )
        self.assertEqual(res_base_en, "View users")

    async def test_03_action_extend_permissions(self):
        """Vérifie l'action hook extend_permissions."""
        self.base_module.sync_permissions = AsyncMock()

        payload = [
            {
                "module_name": "fleet",
                "permission_name": "vehicles:read",
                "title_key": "fleet.perm_vehicles_read_title",
                "description_key": "fleet.perm_vehicles_read_desc",
                "title": "Consulter les véhicules",
                "description": "Consulter le parc"
            },
            {
                "module_name": "fleet",
                "permission_name": "vehicles:write",
                "title_key": "fleet.perm_vehicles_write_title",
                "description_key": "fleet.perm_vehicles_write_desc"
            }
        ]

        result = await self.base_module.action_extend_permissions(payload)
        self.assertTrue(result.get("success"))
        self.assertEqual(result.get("count"), 2)

        # Vérifier présence dans self.permissions
        read_perm = next((p for p in self.base_module.permissions if p.id == "fleet.vehicles:read"), None)
        self.assertIsNotNone(read_perm)
        self.assertEqual(read_perm.title_key, "fleet.perm_vehicles_read_title")
        self.assertEqual(read_perm.description_key, "fleet.perm_vehicles_read_desc")
        self.assertEqual(read_perm.description, "Consulter le parc")

        self.base_module.sync_permissions.assert_awaited_once()

    async def test_04_action_extend_roles(self):
        """Vérifie l'action hook extend_roles avec insertion DB et recalcul RBAC."""
        # Mock de session DB
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None  # Role n'existe pas encore
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        class MockDbCtx:
            async def __aenter__(self):
                return mock_session
            async def __aexit__(self, exc_type, exc, tb):
                pass

        self.app.db = MagicMock()
        self.app.db.get_session = MagicMock(return_value=MockDbCtx())

        payload = [
            {
                "slug": "fleet_manager",
                "name": "Gestionnaire de Flotte",
                "title_key": "fleet.role_manager_title",
                "description_key": "fleet.role_manager_desc",
                "module_name": "fleet",
                "permissions": ["fleet.vehicles:read", "fleet.vehicles:write"]
            }
        ]

        res = await self.base_module.action_extend_roles(payload)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("count"), 1)

        # Vérifier ajout dans session
        self.assertTrue(mock_session.add.called)
        self.assertTrue(mock_session.commit.called)
        self.app.init_rbac_cache.assert_awaited_once()

    async def test_05_action_extend_agency_categories(self):
        """Vérifie l'action hook extend_agency_categories."""
        self.base_module.sync_branch_categories = AsyncMock()

        payload = [
            {
                "slug": "garage",
                "name": "Garage Atelier",
                "icon": "bi-wrench",
                "title_key": "fleet.branch_category_garage_title",
                "description_key": "fleet.branch_category_garage_desc",
                "module_name": "fleet"
            }
        ]

        res = await self.base_module.action_extend_agency_categories(payload)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("count"), 1)

        cat = next((b for b in self.base_module.branch_categories if b.slug == "garage"), None)
        self.assertIsNotNone(cat)
        self.assertEqual(cat.title_key, "fleet.branch_category_garage_title")
        self.assertEqual(cat.description_key, "fleet.branch_category_garage_desc")
        self.assertEqual(cat.icon, "bi-wrench")

        self.base_module.sync_branch_categories.assert_awaited_once()

    async def test_06_unified_extend_configuration(self):
        """Vérifie que extend_configuration délègue aux actions dédiées."""
        self.base_module.action_extend_permissions = AsyncMock(return_value={"success": True, "count": 1})
        self.base_module.action_extend_roles = AsyncMock(return_value={"success": True, "count": 1})
        self.base_module.action_extend_agency_categories = AsyncMock(return_value={"success": True, "count": 1})

        payload = {
            "permissions": [{"permission_name": "test:perm"}],
            "roles": [{"slug": "test_role"}],
            "agency_categories": [{"slug": "test_cat"}]
        }

        res = await self.base_module.extend_configuration(payload)
        self.assertTrue(res.get("success"))
        self.base_module.action_extend_permissions.assert_awaited_once()
        self.base_module.action_extend_roles.assert_awaited_once()
        self.base_module.action_extend_agency_categories.assert_awaited_once()

    async def test_07_get_permissions_api_translated(self):
        """Vérifie la réponse multilingue de GET /api/base/permissions."""
        mock_perm = MagicMock()
        mock_perm.permission_id = "base.users:read"
        mock_perm.module_name = "base"
        mock_perm.resource_name = "users"
        mock_perm.action_name = "read"
        mock_perm.title_key = "base.perm_users_read_title"
        mock_perm.description_key = "base.perm_users_read_desc"
        mock_perm.description = "Consulter les utilisateurs"

        mock_role_repo = MagicMock()
        mock_role_repo.get_all_permissions = AsyncMock(return_value=[mock_perm])

        import json
        admin_payload = json.dumps({"username": "admin", "is_sudo": True, "permissions": ["*"]})

        # Requête en Français
        req_fr = MagicMock(spec=Request)
        req_fr.module = self.base_module
        req_fr.app = self.app
        req_fr.get_session = MagicMock(side_effect=lambda k, d=None: "fr" if k == "lang" else (admin_payload if k == "user_payload" else d))
        resp_fr = Response()
        resp_fr.send_json = MagicMock()

        with patch("base.controllers.api.users.RoleRepository", return_value=mock_role_repo):
            await UsersAPIController.get_permissions(req_fr, resp_fr)

        payload_fr = resp_fr.send_json.call_args[0][0]
        self.assertTrue(payload_fr["success"])
        item_fr = payload_fr["data"][0]
        self.assertEqual(item_fr["title_key"], "base.perm_users_read_title")
        self.assertEqual(item_fr["description_key"], "base.perm_users_read_desc")
        self.assertEqual(item_fr["name"], "Consulter les utilisateurs")

        # Requête en Anglais
        req_en = MagicMock(spec=Request)
        req_en.module = self.base_module
        req_en.app = self.app
        req_en.get_session = MagicMock(side_effect=lambda k, d=None: "en" if k == "lang" else (admin_payload if k == "user_payload" else d))
        resp_en = Response()
        resp_en.send_json = MagicMock()

        with patch("base.controllers.api.users.RoleRepository", return_value=mock_role_repo):
            await UsersAPIController.get_permissions(req_en, resp_en)

        payload_en = resp_en.send_json.call_args[0][0]
        self.assertTrue(payload_en["success"])
        item_en = payload_en["data"][0]
        self.assertEqual(item_en["name"], "View users")
        self.assertEqual(item_en["description"], "Allows viewing users list and account details")

    async def test_08_get_branch_types_api_translated(self):
        """Vérifie la réponse multilingue de GET /api/base/branches/types."""
        mock_cat = MagicMock()
        mock_cat.slug = "branch"
        mock_cat.name = "Succursale / Agence"
        mock_cat.title_key = "base.branch_category_branch_title"
        mock_cat.description_key = "base.branch_category_branch_desc"
        mock_cat.icon = "bi-building"
        mock_cat.description = "Établissement commercial"
        mock_cat.module_name = "base"

        # Mock DB get_session
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_cat]
        mock_session.execute = AsyncMock(return_value=mock_result)

        class MockDbCtx:
            async def __aenter__(self):
                return mock_session
            async def __aexit__(self, exc_type, exc, tb):
                pass

        self.app.db = MagicMock()
        self.app.db.get_session = MagicMock(return_value=MockDbCtx())
        self.app.get_branch_types = MagicMock(return_value=[])

        # Requête en Anglais
        req_en = MagicMock(spec=Request)
        req_en.module = self.base_module
        req_en.app = self.app
        req_en.get_session = MagicMock(return_value="en")
        resp_en = Response()
        resp_en.send_json = MagicMock()

        await BranchesAPIController.get_types(req_en, resp_en)
        payload_en = resp_en.send_json.call_args[0][0]
        self.assertTrue(payload_en["success"])
        item_en = payload_en["data"][0]
        self.assertEqual(item_en["slug"], "branch")
        self.assertEqual(item_en["name"], "Branch / Subsidiary")
        self.assertEqual(item_en["description"], "Commercial branch or principal subsidiary")
        self.assertEqual(item_en["title_key"], "base.branch_category_branch_title")
        self.assertEqual(item_en["description_key"], "base.branch_category_branch_desc")


if __name__ == "__main__":
    unittest.main()
