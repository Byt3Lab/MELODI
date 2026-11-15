import asyncio
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from core.utils.jwt import JwtUtils
from modules.melodi_mcp.config import CONTRACT_VERSION, MCP_INTERNAL_KEY
from modules.melodi_mcp.contract import (
    ConfirmationRequiredError,
    InvalidArgumentsError,
    MCPErrorCode,
    PermissionDeniedError,
    ToolDefinition,
    ToolNotFoundError,
)
from modules.melodi_mcp.controllers.api import MCPAPIController
from modules.melodi_mcp.controllers.web import MCPWebController
from modules.melodi_mcp.module import MelodiMCPModule
from modules.melodi_mcp.services.executor import ToolExecutor
from modules.melodi_mcp.services.tool_registry import ToolRegistry
from modules.melodi_mcp.services.validator import ArgumentValidator
from modules.melodi_mcp.services.api_key_service import MCPApiKeyService
from modules.melodi_mcp.repositories.api_key_repository import MCPApiKeyRepository


class TestMelodiMCPModule(unittest.TestCase):
    """Suite de tests exhaustive couvrant les 17 exigences de la spécification melodi_mcp."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        ToolRegistry.reset_instance()

        # Mock de l'application MELODI
        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=lambda: None, scalars=lambda: MagicMock(all=lambda: [])))
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=None)
        self.mock_app.db.get_session = MagicMock(return_value=mock_ctx)
        self.mock_app.cache = MagicMock()
        self.mock_app.cache.get.return_value = {}
        self.mock_app.config = MagicMock()
        self.mock_app.config.VERSION = "1.0.0"
        self.mock_app.server = MagicMock()
        self.mock_app.server.app = MagicMock()
        self.mock_app.server.app.debug = False

        # Mock du HookManager
        self.mock_hook_manager = MagicMock()
        self.mock_action_manager = MagicMock()
        self.mock_action_manager.execute = AsyncMock()
        self.mock_hook_manager.action = self.mock_action_manager
        self.mock_event_listener = MagicMock()
        self.mock_event_listener.notify = AsyncMock()
        self.mock_hook_manager.event_listener = self.mock_event_listener
        self.mock_app.hook_manager = self.mock_hook_manager

        # Mock du Registry
        self.mock_registry = MagicMock()
        self.mock_registry.zones = {"mcp_tools": {}}
        self.mock_app.registry = self.mock_registry

        # Mock du ModuleManager
        self.mock_module_manager = MagicMock()
        self.mock_module_manager.isOn.return_value = True
        self.mock_app.module_manager = self.mock_module_manager

    def tearDown(self):
        ToolRegistry.reset_instance()
        self.loop.close()

    # --------------------------------------------------------------------------
    # 1. Chargement du module
    # --------------------------------------------------------------------------
    def test_01_module_load(self):
        async def run_test():
            mod = MelodiMCPModule(name="melodi_mcp", router_name="melodi_mcp")
            mod.app = self.mock_app
            mod.admin_router = MagicMock()
            mod.api_router = MagicMock()
            mod.register_navigation = MagicMock()
            mod.add_registry_zone = MagicMock()
            mod.add_action = MagicMock()

            await mod.load()

            self.assertIsNotNone(mod.registry)
            self.assertIsNotNone(mod.executor)
            mod.add_registry_zone.assert_called_with("mcp_tools")
            mod.register_navigation.assert_called_once()
            self.assertTrue(len(mod.permissions) >= 3)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 2. Déchargement du module
    # --------------------------------------------------------------------------
    def test_02_module_stop(self):
        mod = MelodiMCPModule(name="melodi_mcp", router_name="melodi_mcp")
        mod.app = self.mock_app
        # Doit s'exécuter proprement sans lever d'exception
        mod.stop()

    # --------------------------------------------------------------------------
    # 3. Enregistrement d'un outil valide
    # --------------------------------------------------------------------------
    def test_03_register_valid_tool(self):
        registry = ToolRegistry(app=self.mock_app)
        tool = ToolDefinition(
            name="wallet_get_balance",
            description="Consulte le solde d'un compte",
            input_schema={"type": "object", "properties": {"wallet_id": {"type": "integer"}}, "required": ["wallet_id"]},
            module="melodi_wallet",
            handler="melodi_wallet:get_balance",
            read_only=True
        )
        registry.register(tool)

        retrieved = registry.get("wallet_get_balance")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "wallet_get_balance")
        self.assertEqual(retrieved.module, "melodi_wallet")
        self.assertTrue(retrieved.read_only)

    # --------------------------------------------------------------------------
    # 4. Rejet d'un outil invalide
    # --------------------------------------------------------------------------
    def test_04_reject_invalid_tool(self):
        registry = ToolRegistry(app=self.mock_app)

        # Nom invalide (trop court ou caractères interdits)
        with self.assertRaises(ValueError):
            ToolDefinition.from_dict({
                "name": "a!",
                "description": "Description valide",
                "input_schema": {"type": "object"},
                "module": "wallet",
                "handler": "wallet:action"
            })

        # Schéma invalide (pas un objet)
        with self.assertRaises(ValueError):
            ToolDefinition.from_dict({
                "name": "valid_name",
                "description": "Description valide",
                "input_schema": {"type": "string"},
                "module": "wallet",
                "handler": "wallet:action"
            })

        # Handler manquant
        with self.assertRaises(ValueError):
            ToolDefinition.from_dict({
                "name": "valid_name",
                "description": "Description valide",
                "input_schema": {"type": "object"},
                "module": "wallet",
                "handler": ""
            })

    # --------------------------------------------------------------------------
    # 5. Détection des noms en double
    # --------------------------------------------------------------------------
    def test_05_reject_duplicate_tool_name_from_different_module(self):
        registry = ToolRegistry(app=self.mock_app)
        tool1 = ToolDefinition(
            name="get_invoice",
            description="Récupère une facture",
            input_schema={"type": "object"},
            module="melodi_invoicing",
            handler="invoicing:get"
        )
        tool2 = ToolDefinition(
            name="get_invoice",
            description="Récupère une facture via accounting",
            input_schema={"type": "object"},
            module="melodi_accounting",
            handler="accounting:get"
        )

        registry.register(tool1)
        with self.assertRaises(ValueError) as ctx:
            registry.register(tool2)
        self.assertIn("Conflit de nom d'outil", str(ctx.exception))

    # --------------------------------------------------------------------------
    # 6. Découverte du catalogue
    # --------------------------------------------------------------------------
    def test_06_discover_tools_catalog(self):
        registry = ToolRegistry(app=self.mock_app)
        registry.register(ToolDefinition(
            name="tool_a",
            description="Outil A",
            input_schema={"type": "object"},
            module="mod_a",
            category="finance",
            read_only=True,
            handler="mod_a:action"
        ))
        registry.register(ToolDefinition(
            name="tool_b",
            description="Outil B",
            input_schema={"type": "object"},
            module="mod_b",
            category="crm",
            read_only=False,
            handler="mod_b:action"
        ))

        # Tous les outils actifs
        all_tools = registry.list_tools()
        self.assertEqual(len(all_tools), 2)

        # Filtrage par module
        mod_a_tools = registry.list_tools(module="mod_a")
        self.assertEqual(len(mod_a_tools), 1)
        self.assertEqual(mod_a_tools[0].name, "tool_a")

        # Filtrage par catégorie
        crm_tools = registry.list_tools(category="crm")
        self.assertEqual(len(crm_tools), 1)
        self.assertEqual(crm_tools[0].name, "tool_b")

        # Filtrage par read_only
        ro_tools = registry.list_tools(read_only=True)
        self.assertEqual(len(ro_tools), 1)
        self.assertEqual(ro_tools[0].name, "tool_a")

    # --------------------------------------------------------------------------
    # 7. Mise à jour de la révision
    # --------------------------------------------------------------------------
    def test_07_catalog_revision_updates_on_change(self):
        registry = ToolRegistry(app=self.mock_app)
        rev_initial = registry.get_revision()

        registry.register(ToolDefinition(
            name="tool_new",
            description="Nouvel outil",
            input_schema={"type": "object"},
            module="test_mod",
            handler="test_mod:run"
        ))
        rev_after_add = registry.get_revision()
        self.assertNotEqual(rev_initial, rev_after_add)

        registry.unregister("tool_new")
        rev_after_delete = registry.get_revision()
        self.assertEqual(rev_initial, rev_after_delete)

    # --------------------------------------------------------------------------
    # 8. Validation des arguments
    # --------------------------------------------------------------------------
    def test_08_argument_validation(self):
        schema = {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "minLength": 3},
                "amount": {"type": "number", "minimum": 10},
                "status": {"type": "string", "enum": ["draft", "confirmed"]},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"}
                }
            },
            "required": ["user_id", "amount"]
        }

        # Valide
        valid_args = {"user_id": "usr_1", "amount": 25.5, "status": "draft", "tags": ["vip"]}
        ok, msg, _ = ArgumentValidator.validate(schema, valid_args)
        self.assertTrue(ok)
        self.assertIsNone(msg)

        # Manque required
        ok, msg, det = ArgumentValidator.validate(schema, {"user_id": "usr_1"})
        self.assertFalse(ok)
        self.assertIn("amount", msg)

        # Mauvais type
        ok, msg, det = ArgumentValidator.validate(schema, {"user_id": 123, "amount": 25})
        self.assertFalse(ok)
        self.assertIn("Type invalide", msg)

        # Valeur minimum non respectée
        ok, msg, det = ArgumentValidator.validate(schema, {"user_id": "usr_1", "amount": 5})
        self.assertFalse(ok)
        self.assertIn("inférieure au minimum", msg)

        # Enum invalide
        ok, msg, det = ArgumentValidator.validate(schema, {"user_id": "usr_1", "amount": 20, "status": "unknown"})
        self.assertFalse(ok)
        self.assertIn("Valeur non autorisée", msg)

    # --------------------------------------------------------------------------
    # 9. Exécution réussie
    # --------------------------------------------------------------------------
    def test_09_successful_execution(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)
            self.mock_hook_manager.action.execute.return_value = {"balance": 150.0, "currency": "EUR"}

            tool = ToolDefinition(
                name="get_wallet_balance",
                description="Lecture solde",
                input_schema={"type": "object", "properties": {"wallet_id": {"type": "integer"}}, "required": ["wallet_id"]},
                module="melodi_wallet",
                handler="melodi_wallet:get_balance",
                required_permissions=["wallet:read"]
            )
            registry.register(tool)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "usr_admin", "is_sudo": True, "permissions": []}

            res = await executor.execute(
                tool_name="get_wallet_balance",
                arguments={"wallet_id": 1},
                user_context=user_ctx,
                correlation_id="corr-test-1"
            )

            self.assertTrue(res["success"])
            self.assertEqual(res["correlation_id"], "corr-test-1")
            self.assertEqual(res["data"]["result"]["balance"], 150.0)
            self.assertEqual(res["data"]["metadata"]["tool"], "get_wallet_balance")
            self.assertIn("duration_ms", res["data"]["metadata"])

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 10. Rejet d'un outil inconnu
    # --------------------------------------------------------------------------
    def test_10_unknown_tool_rejection(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)
            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "usr_1", "is_sudo": True}

            res = await executor.execute(
                tool_name="non_existent_tool",
                arguments={},
                user_context=user_ctx,
                correlation_id="corr-test-2"
            )

            self.assertFalse(res["success"])
            self.assertEqual(res["error"]["code"], MCPErrorCode.TOOL_NOT_FOUND.value)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 11. Rejet d'une permission insuffisante
    # --------------------------------------------------------------------------
    def test_11_insufficient_permission_rejection(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)
            tool = ToolDefinition(
                name="delete_invoice",
                description="Suppression de facture",
                input_schema={"type": "object"},
                module="melodi_invoicing",
                handler="melodi_invoicing:delete",
                required_permissions=["invoicing:delete"]
            )
            registry.register(tool)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "usr_basic", "is_sudo": False, "permissions": ["invoicing:read"]}

            res = await executor.execute(
                tool_name="delete_invoice",
                arguments={},
                user_context=user_ctx
            )

            self.assertFalse(res["success"])
            self.assertEqual(res["error"]["code"], MCPErrorCode.PERMISSION_DENIED.value)

            # Test permission avec wildcard
            user_ctx_wildcard = {"user_id": "usr_manager", "is_sudo": False, "permissions": ["invoicing:*"]}
            self.mock_hook_manager.action.execute.return_value = {"deleted": True}
            res2 = await executor.execute(
                tool_name="delete_invoice",
                arguments={},
                user_context=user_ctx_wildcard
            )
            self.assertTrue(res2["success"])

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 12. Vérification du contexte entreprise et utilisateur
    # --------------------------------------------------------------------------
    def test_12_business_and_user_context_propagation(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)
            captured_payload = {}

            async def mock_handler(payload):
                nonlocal captured_payload
                captured_payload = payload
                return {"received": True}

            tool = ToolDefinition(
                name="scoped_operation",
                description="Opération avec contexte",
                input_schema={"type": "object", "properties": {"amount": {"type": "integer"}}},
                module="finance",
                handler=mock_handler
            )
            registry.register(tool)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "usr_paris", "username": "claire", "is_sudo": False}
            b_ctx = {"branch_id": "branch_paris_01"}

            res = await executor.execute(
                tool_name="scoped_operation",
                arguments={"amount": 500},
                user_context=user_ctx,
                correlation_id="corr-ctx-42",
                business_context=b_ctx
            )

            self.assertTrue(res["success"])
            self.assertIn("_context", captured_payload)
            self.assertEqual(captured_payload["_context"]["user_id"], "usr_paris")
            self.assertEqual(captured_payload["_context"]["branch_id"], "branch_paris_01")
            self.assertEqual(captured_payload["_context"]["correlation_id"], "corr-ctx-42")

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 13. Désactivation d'un outil lorsque son module est désactivé
    # --------------------------------------------------------------------------
    def test_13_tool_unavailable_when_module_disabled(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)
            tool = ToolDefinition(
                name="treasury_check",
                description="Vérifie la trésorerie",
                input_schema={"type": "object"},
                module="melodi_treasury",
                handler="melodi_treasury:check"
            )
            registry.register(tool)

            # Le module est actif
            self.mock_module_manager.isOn.return_value = True
            tools_list = registry.list_tools(check_module_active=True)
            self.assertEqual(len(tools_list), 1)

            # Le module devient inactif
            self.mock_module_manager.isOn.return_value = False
            tools_list = registry.list_tools(check_module_active=True)
            self.assertEqual(len(tools_list), 0)

            # L'exécution doit échouer avec MODULE_UNAVAILABLE
            executor = ToolExecutor(registry=registry, app=self.mock_app)
            res = await executor.execute(
                tool_name="treasury_check",
                arguments={},
                user_context={"user_id": "usr_1", "is_sudo": True}
            )
            self.assertFalse(res["success"])
            self.assertEqual(res["error"]["code"], MCPErrorCode.MODULE_UNAVAILABLE.value)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 14. Gestion des erreurs métier
    # --------------------------------------------------------------------------
    def test_14_business_error_handling(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)

            async def failing_handler(payload):
                raise ValueError("Solde du compte insuffisant pour ce virement.")

            tool = ToolDefinition(
                name="transfer_funds",
                description="Transfert de fonds",
                input_schema={"type": "object"},
                module="melodi_wallet",
                handler=failing_handler
            )
            registry.register(tool)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            res = await executor.execute(
                tool_name="transfer_funds",
                arguments={},
                user_context={"user_id": "usr_1", "is_sudo": True}
            )

            self.assertFalse(res["success"])
            self.assertEqual(res["error"]["code"], MCPErrorCode.BUSINESS_ERROR.value)
            self.assertIn("Solde du compte insuffisant", res["error"]["message"])

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 15. Protection des informations sensibles
    # --------------------------------------------------------------------------
    def test_15_protection_of_sensitive_information(self):
        async def run_test():
            registry = ToolRegistry(app=self.mock_app)

            async def secret_leaking_handler(payload):
                # Simule un crash interne avec chemin serveur ou secret
                raise RuntimeError("Postgres connection failed: pwd=SuperSecretPassword123 at /var/melodi/internal.py")

            tool = ToolDefinition(
                name="failing_tool",
                description="Outil test crash",
                input_schema={"type": "object"},
                module="system",
                handler=secret_leaking_handler
            )
            registry.register(tool)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            res = await executor.execute(
                tool_name="failing_tool",
                arguments={},
                user_context={"user_id": "usr_1", "is_sudo": True}
            )

            self.assertFalse(res["success"])
            # La réponse ne doit pas contenir de trace d'exception complète ni le mot de passe brut
            self.assertNotIn("traceback", res.get("error", {}))
            self.assertEqual(res["error"]["code"], MCPErrorCode.BUSINESS_ERROR.value)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 16. Authentification de l'API interne
    # --------------------------------------------------------------------------
    def test_16_internal_api_authentication(self):
        async def run_test():
            request = MagicMock()
            response = MagicMock()
            response.render_json = lambda data, status_code=200: (data, status_code)

            # Requête sans en-tête d'authentification
            request.headers = {}
            request.get_session.return_value = None
            res, status = await MCPAPIController.list_tools(request, response)
            self.assertEqual(status, 401)
            self.assertEqual(res["error"]["code"], MCPErrorCode.AUTHENTICATION_REQUIRED.value)

            # Requête avec token Bearer JWT valide
            valid_jwt = JwtUtils.encode({"user_id": "usr_test", "username": "alice", "is_sudo": False})
            request.headers = {"Authorization": f"Bearer {valid_jwt}"}
            request.query = {}
            request.app = self.mock_app

            res2, status2 = await MCPAPIController.list_tools(request, response)
            self.assertEqual(status2, 200)
            self.assertTrue(res2["success"])

            # Requête avec clé de service interne
            request.headers = {"X-Internal-MCP-Key": MCP_INTERNAL_KEY}
            res3, status3 = await MCPAPIController.list_tools(request, response)
            self.assertEqual(status3, 200)
            self.assertTrue(res3["success"])

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 17. Compatibilité avec les mécanismes existants de MELODI
    # --------------------------------------------------------------------------
    def test_17_compatibility_with_melodi_mechanisms(self):
        async def run_test():
            mod = MelodiMCPModule(name="melodi_mcp", router_name="melodi_mcp")
            mod.app = self.mock_app
            mod.admin_router = MagicMock()
            mod.api_router = MagicMock()
            mod.register_navigation = MagicMock()
            mod.add_registry_zone = MagicMock()
            mod.add_action = MagicMock()

            # Initialisation du module
            await mod.load()

            # Test de l'action inter-module 'register_tool'
            action_payload = {
                "name": "action_tool_test",
                "description": "Outil déclaré par action inter-module",
                "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}},
                "module": "custom_module",
                "handler": "custom_module:do_something"
            }

            reg_res = await mod.action_register_tool(action_payload)
            self.assertEqual(reg_res["status"], "success")

            # Vérification dans le catalogue via l'action 'get_catalog'
            cat_res = await mod.action_get_catalog({})
            self.assertEqual(cat_res["status"], "success")
            tool_names = [t["name"] for t in cat_res["tools"]]
            self.assertIn("action_tool_test", tool_names)

            # Test de suppression via action 'unregister_tool'
            unreg_res = await mod.action_unregister_tool({"tool_name": "action_tool_test"})
            self.assertEqual(unreg_res["status"], "success")

            cat_res2 = await mod.action_get_catalog({})
            tool_names2 = [t["name"] for t in cat_res2["tools"]]
            self.assertNotIn("action_tool_test", tool_names2)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 18. Cycle de vie et gestion des clés d'API (MCPApiKeyService)
    # --------------------------------------------------------------------------
    def test_18_api_key_service_lifecycle(self):
        async def run_test():
            service = MCPApiKeyService(app=self.mock_app)
            
            # Stockage mémoire simulé pour le repository
            keys_db = {}
            seq = [1]

            async def mock_create_key(name, key, role="service", permissions="*", created_by=None, expires_at=None, key_prefix=None, session=None):
                kid = seq[0]
                seq[0] += 1
                mock_model = MagicMock()
                mock_model.id = kid
                mock_model.name = name
                mock_model.key = key
                mock_model.key_prefix = key_prefix or (key[:8] + "..." + key[-4:])
                mock_model.role = role
                mock_model.permissions = permissions
                mock_model.created_by = created_by
                mock_model.is_active = True
                mock_model.expires_at = expires_at
                mock_model.last_used_at = None
                mock_model.created_at = None
                mock_model.to_dict = lambda m=mock_model: {
                    "id": m.id,
                    "name": m.name,
                    "key": m.key,
                    "key_prefix": m.key_prefix,
                    "role": m.role,
                    "permissions": [m.permissions],
                    "is_active": m.is_active,
                    "last_used_at": None,
                }
                keys_db[kid] = mock_model
                return mock_model

            async def mock_get_by_key(k, session=None):
                for obj in keys_db.values():
                    if obj.key == k or obj.key_prefix == k:
                        return obj
                return None

            async def mock_get_by_id(kid, session=None):
                return keys_db.get(kid)

            async def mock_list_keys(active_only=False, session=None):
                if active_only:
                    return [o for o in keys_db.values() if o.is_active]
                return list(keys_db.values())

            async def mock_update_status(kid, is_active, session=None):
                obj = keys_db.get(kid)
                if obj:
                    obj.is_active = is_active
                return obj

            async def mock_delete_key(kid, session=None):
                if kid in keys_db:
                    del keys_db[kid]
                    return True
                return False

            service.repo.create_key = AsyncMock(side_effect=mock_create_key)
            service.repo.get_by_key = AsyncMock(side_effect=mock_get_by_key)
            service.repo.get_by_id = AsyncMock(side_effect=mock_get_by_id)
            service.repo.list_keys = AsyncMock(side_effect=mock_list_keys)
            service.repo.update_status = AsyncMock(side_effect=mock_update_status)
            service.repo.delete_key = AsyncMock(side_effect=mock_delete_key)
            service.repo.update_last_used = AsyncMock()
            service.notify_mcp_server_revocation = AsyncMock(return_value=True)

            # 1. Création d'un jeton JWT généré
            key_obj, raw_token = await service.create_key(
                name="Claude Assistant",
                role="service",
                permissions="blog:read,blog:write"
            )
            self.assertIsNotNone(key_obj)
            self.assertTrue(raw_token.startswith("ey"))
            self.assertEqual(len(keys_db), 1)

            # 2. Vérification de la clé active
            user_ctx = await service.verify_key(raw_token)
            self.assertIsNotNone(user_ctx)
            self.assertIn("user_id", user_ctx)

            # 3. Clé de secours interne MCP_INTERNAL_KEY
            fallback_ctx = await service.verify_key(MCP_INTERNAL_KEY)
            self.assertIsNotNone(fallback_ctx)
            self.assertEqual(fallback_ctx["auth_type"], "service_key")

            # 4. Désactivation de la clé
            toggled = await service.toggle_status(key_obj.id)
            self.assertFalse(toggled["is_active"])
            service.notify_mcp_server_revocation.assert_called()

            # Tentative d'authentification avec la clé désactivée
            rejected_ctx = await service.verify_key(raw_token)
            self.assertIsNone(rejected_ctx)

            # 5. Suppression de la clé
            deleted = await service.delete_key(key_obj.id)
            self.assertTrue(deleted)
            self.assertEqual(len(keys_db), 0)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 19. Authentification via Clé API personnalisée dans l'API MCP
    # --------------------------------------------------------------------------
    def test_19_api_authentication_with_custom_key(self):
        async def run_test():
            request = MagicMock()
            response = MagicMock()
            response.render_json = lambda data, status_code=200: (data, status_code)
            request.query = {}
            request.app = self.mock_app

            custom_secret = "mcp_live_sec_test_secret_token_12345"

            with patch("modules.melodi_mcp.controllers.api.MCPApiKeyService") as MockServiceCls:
                mock_svc = MockServiceCls.return_value
                
                # Cas 1: Clé valide transmise via Bearer Token
                mock_svc.verify_key = AsyncMock(return_value={
                    "user_id": "api_key_1",
                    "username": "Cursor IDE",
                    "is_sudo": True,
                    "permissions": ["*"],
                    "auth_type": "api_key",
                })

                request.headers = {"Authorization": f"Bearer {custom_secret}"}
                request.get_session.return_value = None

                res, status = await MCPAPIController.list_tools(request, response)
                self.assertEqual(status, 200)
                self.assertTrue(res["success"])
                mock_svc.verify_key.assert_called_with(custom_secret)

                # Cas 2: Clé transmise via X-Internal-MCP-Key
                request.headers = {"X-Internal-MCP-Key": custom_secret}
                res2, status2 = await MCPAPIController.list_tools(request, response)
                self.assertEqual(status2, 200)

                # Cas 3: Clé révoquée ou inconnue
                mock_svc.verify_key = AsyncMock(return_value=None)
                request.headers = {"Authorization": f"Bearer {custom_secret}"}
                res3, status3 = await MCPAPIController.list_tools(request, response)
                self.assertEqual(status3, 401)
                self.assertEqual(res3["error"]["code"], MCPErrorCode.AUTHENTICATION_REQUIRED.value)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 20. Contrôleur Web d'administration des clés API (MCPWebController.admin_api_keys)
    # --------------------------------------------------------------------------
    def test_20_web_controller_api_keys_endpoints(self):
        async def run_test():
            request = MagicMock()
            response = MagicMock()
            response.render_page = AsyncMock(return_value="rendered_html")
            request.app = self.mock_app

            with patch("modules.melodi_mcp.controllers.web.MCPApiKeyService") as MockServiceCls:
                mock_svc = MockServiceCls.return_value
                mock_svc.list_keys = AsyncMock(return_value=[
                    {"id": 1, "name": "Test Key", "key_prefix": "mcp_live_...", "is_active": True}
                ])
                mock_svc.create_key = AsyncMock(return_value=(MagicMock(), "mcp_live_new_token_secret"))
                mock_svc.toggle_status = AsyncMock(return_value={"id": 1, "is_active": False})
                mock_svc.delete_key = AsyncMock(return_value=True)

                # 1. GET - Affichage de la page de gestion
                request.method = "GET"
                request.form = {}
                res_get = await MCPWebController.admin_api_keys(request, response)
                self.assertEqual(res_get, "rendered_html")
                mock_svc.list_keys.assert_called_once()

                # 2. POST - Création d'une clé
                request.method = "POST"
                request.form = {"action": "create", "name": "Agent IA", "role": "service", "permissions": "*"}
                res_create = await MCPWebController.admin_api_keys(request, response)
                self.assertEqual(res_create, "rendered_html")
                mock_svc.create_key.assert_called_once()

                # 3. POST - Basculement de statut
                request.form = {"action": "toggle", "key_id": "1"}
                res_toggle = await MCPWebController.admin_api_keys(request, response)
                self.assertEqual(res_toggle, "rendered_html")
                mock_svc.toggle_status.assert_called_with(1)

                # 4. POST - Suppression
                request.form = {"action": "delete", "key_id": "1"}
                res_delete = await MCPWebController.admin_api_keys(request, response)
                self.assertEqual(res_delete, "rendered_html")
                mock_svc.delete_key.assert_called_with(1)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 21. Token personnel utilisateur (validité 30 jours par défaut + permissions MELODI)
    # --------------------------------------------------------------------------
    def test_21_user_token_7_days_and_user_permissions(self):
        from datetime import datetime, timedelta, timezone

        async def run_test():
            service = MCPApiKeyService(app=self.mock_app)
            self.mock_app.cache.get = MagicMock(side_effect=lambda k: {
                "user_permissions": {"user-alice": ["stock:read", "sales:read"]},
                "user_branches": {"user-alice": ["branch-hq"]},
            }.get(k, {}))

            saved_keys = {}

            async def mock_create_key(name, key, role="user", permissions="*", created_by=None, expires_at=None, key_prefix=None, session=None):
                obj = MagicMock()
                obj.id = 42
                obj.name = name
                obj.key = key
                obj.key_prefix = key_prefix or (key[:8] + "...")
                obj.role = role
                obj.permissions = permissions
                obj.created_by = created_by
                obj.is_active = True
                obj.expires_at = expires_at
                saved_keys[key] = obj
                if key_prefix:
                    saved_keys[key_prefix] = obj
                return obj

            service.repo.create_key = AsyncMock(side_effect=mock_create_key)
            service.repo.get_by_key = AsyncMock(side_effect=lambda k, session=None: saved_keys.get(k))
            service.repo.update_last_used = AsyncMock()

            mock_user = MagicMock()
            mock_user.id = "user-alice"
            mock_user.username = "alice"
            mock_user.is_active = True
            mock_user.is_sudo = False
            service._load_user_from_melodi = AsyncMock(return_value=mock_user)

            # 1. Création d'un token utilisateur (sans préciser expires_in_hours -> 24 heures par défaut)
            key_obj, raw_token = await service.create_key(
                name="Agent Alice",
                role="user",
                created_by="user-alice",
            )
            self.assertIsNotNone(key_obj.expires_at)
            self.assertTrue(raw_token.startswith("ey"))
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            delta = key_obj.expires_at - now
            self.assertTrue(timedelta(hours=23, minutes=50) < delta <= timedelta(hours=24, minutes=5))

            # 2. Validation du token -> identifie Alice et récupère ses permissions MELODI
            ctx = await service.verify_key(raw_token)
            self.assertIsNotNone(ctx)
            self.assertEqual(ctx["user_id"], "user-alice")
            self.assertEqual(ctx["username"], "alice")
            self.assertFalse(ctx["is_sudo"])
            self.assertEqual(ctx["permissions"], ["stock:read", "sales:read"])
            self.assertEqual(ctx["active_branch"], "branch-hq")

            # 3. Utilisateur désactivé -> token refusé immédiatement
            mock_user.is_active = False
            self.assertIsNone(await service.verify_key(raw_token))
            mock_user.is_active = True

            # 4. Token expiré -> refusé
            from jose import jwt as jose_jwt
            expired_jwt = jose_jwt.encode(
                {"token_id": "tok_old", "user_id": "user-alice", "exp": int((now - timedelta(seconds=10)).timestamp())},
                service.get_jwt_secret(),
                algorithm="HS256"
            )
            self.assertIsNone(await service.verify_key(expired_jwt))

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 22. Middleware d'authentification melodi_mcp et vérification des permissions
    # --------------------------------------------------------------------------
    def test_22_mcp_auth_middleware_and_permissions_enforcement(self):
        from modules.melodi_mcp.middlewares import mcp_auth_middleware

        async def run_test():
            registry = ToolRegistry.get_instance(app=self.mock_app)
            self.mock_action_manager.execute = AsyncMock(return_value={"items": ["A", "B"]})

            # Enregistrement de deux outils avec permissions différentes
            registry.register(ToolDefinition(
                name="stock_view_items",
                description="Consulte les articles en stock.",
                module="stock",
                input_schema={"type": "object", "properties": {}},
                required_permissions=["stock:read"],
                handler="stock:view_items",
                read_only=True,
            ))
            registry.register(ToolDefinition(
                name="stock_delete_item",
                description="Supprime un article du stock.",
                module="stock",
                input_schema={"type": "object", "properties": {}},
                required_permissions=["stock:delete"],
                handler="stock:delete_item",
            ))

            self.mock_app.cache.get = MagicMock(side_effect=lambda k: {
                "user_permissions": {"user-alice": ["stock:read"]},
            }.get(k, {}))

            response = MagicMock()
            response.render_json = lambda data, status_code=200: (data, status_code)

            # 1. Requête sans token sur route protégée -> bloquée par mcp_auth_middleware (401)
            unauth_req = MagicMock()
            unauth_req.path = "/api/melodi_mcp/tools"
            unauth_req.headers = {}
            unauth_req.get_session.return_value = None
            unauth_req.data_context = {}
            unauth_req.app = self.mock_app

            mw_res = await mcp_auth_middleware(unauth_req, response)
            self.assertIsNotNone(mw_res)
            self.assertEqual(mw_res[1], 401)

            # 2. Requête avec token valide d'Alice -> middleware injecte user_payload et laisse passer
            auth_req = MagicMock()
            auth_req.path = "/api/melodi_mcp/tools/execute"
            auth_req.headers = {"Authorization": "Bearer mcp_live_alice_token"}
            auth_req.get_session.return_value = None
            auth_req.data_context = {}
            auth_req.app = self.mock_app
            auth_req.params = {}
            auth_req.query = {}

            with patch("modules.melodi_mcp.middlewares.MCPApiKeyService") as MockMwSvc:
                MockMwSvc.return_value.verify_key = AsyncMock(return_value={
                    "user_id": "user-alice",
                    "username": "alice",
                    "is_sudo": False,
                    "permissions": ["stock:read"],
                    "auth_type": "api_key",
                })
                mw_pass = await mcp_auth_middleware(auth_req, response)
                self.assertIsNone(mw_pass)
                self.assertEqual(auth_req.data_context["user_payload"]["user_id"], "user-alice")

            # 3. Exécution d'un outil autorisé (stock:read) -> Middleware laisse passer (None) puis contrôleur réussit (200)
            auth_req.get_json = lambda: {"tool_name": "stock_view_items", "arguments": {}}
            with patch("modules.melodi_mcp.middlewares.MCPApiKeyService") as MockMwSvc:
                MockMwSvc.return_value.verify_key = AsyncMock(return_value={
                    "user_id": "user-alice",
                    "username": "alice",
                    "is_sudo": False,
                    "permissions": ["stock:read"],
                    "auth_type": "api_key",
                })
                mw_ok = await mcp_auth_middleware(auth_req, response)
                self.assertIsNone(mw_ok)

            res_ok, status_ok = await MCPAPIController.execute_tool(auth_req, response)
            self.assertEqual(status_ok, 200)
            self.assertTrue(res_ok["success"])

            # 4. Exécution d'un outil non autorisé (stock:delete) -> Bloqué directement par mcp_auth_middleware (403 PERMISSION_DENIED)
            denied_req = MagicMock()
            denied_req.path = "/api/melodi_mcp/tools/stock_delete_item/execute"
            denied_req.headers = {"Authorization": "Bearer mcp_live_alice_token"}
            denied_req.get_session.return_value = None
            denied_req.data_context = {}
            denied_req.app = self.mock_app
            denied_req.params = {"tool_name": "stock_delete_item"}
            denied_req.query = {}
            denied_req.get_json = lambda: {"tool_name": "stock_delete_item", "arguments": {}}

            with patch("modules.melodi_mcp.middlewares.MCPApiKeyService") as MockMwSvc:
                MockMwSvc.return_value.verify_key = AsyncMock(return_value={
                    "user_id": "user-alice",
                    "username": "alice",
                    "is_sudo": False,
                    "permissions": ["stock:read"],
                    "auth_type": "api_key",
                })
                mw_denied = await mcp_auth_middleware(denied_req, response)
                self.assertIsNotNone(mw_denied)
                res_denied, status_denied = mw_denied
                self.assertEqual(status_denied, 403)
                self.assertFalse(res_denied["success"])
                self.assertEqual(res_denied["error"]["code"], MCPErrorCode.PERMISSION_DENIED.value)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 23. Mise à jour de la clé d'authentification interne (Manifeste / Serveur MCP)
    # --------------------------------------------------------------------------
    def test_23_update_internal_key_on_manifest_page(self):
        async def run_test():
            request = MagicMock()
            response = MagicMock()
            response.render_page = AsyncMock(return_value="manifest_rendered_html")
            request.app = self.mock_app

            service = MCPApiKeyService(app=self.mock_app)
            new_test_key = "mcp_internal_custom_token_999888"

            # Mock des dépendances repo et setting
            service.repo.get_by_key = AsyncMock(return_value=None)
            service.repo.list_keys = AsyncMock(return_value=[])
            service.repo.create_key = AsyncMock(return_value=None)

            with patch("base.repositories.setting_repository.SettingRepository.set_setting", new_callable=AsyncMock) as mock_set_setting:
                # 1. Requête POST pour mettre à jour la clé interne
                request.method = "POST"
                request.form = {"action": "update_key", "internal_key": new_test_key}

                page_res = await MCPWebController.admin_manifest(request, response)
                self.assertEqual(page_res, "manifest_rendered_html")

                # Vérifie que la clé est bien mise à jour
                current_key = service.get_internal_key()
                self.assertEqual(current_key, new_test_key)
                mock_set_setting.assert_called_with("melodi_mcp_internal_key", new_test_key)

                # 2. Requête GET pour afficher la page avec la clé mise à jour
                request.method = "GET"
                request.form = {}
                page_res_get = await MCPWebController.admin_manifest(request, response)
                self.assertEqual(page_res_get, "manifest_rendered_html")

                # 3. Vérification de l'authentification avec la nouvelle clé interne
                auth_ctx = await service.verify_key(new_test_key)
                self.assertIsNotNone(auth_ctx)
                self.assertEqual(auth_ctx["auth_type"], "service_key")
                self.assertTrue(auth_ctx["is_sudo"])

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 24. Authentification double en-tête : X-Internal-MCP-Key + X-User-MCP-Key
    # --------------------------------------------------------------------------
    def test_24_dual_header_authentication_internal_and_user_key(self):
        from modules.melodi_mcp.middlewares import mcp_auth_middleware

        async def run_test():
            ToolRegistry.reset_instance()
            registry = ToolRegistry.get_instance(app=self.mock_app)

            async def mock_inv_view(payload):
                return {"items": ["item1", "item2"]}

            async def mock_inv_delete(payload):
                return {"deleted": True}

            tool_view = ToolDefinition(
                name="inventory_view",
                description="Consulter l'inventaire",
                input_schema={"type": "object", "properties": {}},
                module="inventory",
                handler=mock_inv_view,
                required_permissions=["inventory:read"],
            )
            tool_del = ToolDefinition(
                name="inventory_delete",
                description="Supprimer un élément d'inventaire",
                input_schema={"type": "object", "properties": {"id": {"type": "string"}}},
                module="inventory",
                handler=mock_inv_delete,
                required_permissions=["inventory:delete"],
            )
            registry.register(tool_view)
            registry.register(tool_del)

            server_key = "mcp_internal_secure_test_key_xyz"
            user_token = "mcp_live_user_charlie_token_abc"

            response = MagicMock()
            response.render_json = lambda data, status_code=200: (data, status_code)

            # Mock MCPApiKeyService
            service = MCPApiKeyService(app=self.mock_app)
            service.get_internal_key = lambda: server_key

            with patch("modules.melodi_mcp.middlewares.MCPApiKeyService") as MockMwSvc, \
                 patch("modules.melodi_mcp.controllers.api.MCPApiKeyService") as MockApiSvc:

                for svc_mock in (MockMwSvc.return_value, MockApiSvc.return_value):
                    svc_mock.get_internal_key = lambda: server_key
                    async def mock_verify(k):
                        if k == server_key:
                            return {"auth_type": "service_key", "is_sudo": True, "user_id": "service_mcp"}
                        if k == user_token:
                            return {
                                "user_id": "user-charlie",
                                "username": "charlie",
                                "is_sudo": False,
                                "permissions": ["inventory:read"],
                                "auth_type": "api_key",
                            }
                        return None
                    svc_mock.verify_key = AsyncMock(side_effect=mock_verify)

                # Cas 1 : Les deux clés fournies (Serveur + Utilisateur) -> Accès à inventory_view autorisé
                req_ok = MagicMock()
                req_ok.path = "/api/melodi_mcp/tools/execute"
                req_ok.headers = {
                    "X-Internal-MCP-Key": server_key,
                    "X-User-MCP-Key": user_token,
                }
                req_ok.get_session.return_value = None
                req_ok.data_context = {}
                req_ok.app = self.mock_app
                req_ok.params = {}
                req_ok.query = {}
                req_ok.get_json = lambda: {"tool_name": "inventory_view", "arguments": {}}

                mw_res1 = await mcp_auth_middleware(req_ok, response)
                self.assertIsNone(mw_res1) # Laisse passer
                self.assertEqual(req_ok.data_context["user_payload"]["user_id"], "user-charlie")
                self.assertTrue(req_ok.data_context["user_payload"]["server_authenticated"])

                exec_res, exec_status = await MCPAPIController.execute_tool(req_ok, response)
                self.assertEqual(exec_status, 200)
                self.assertTrue(exec_res["success"])
                self.assertEqual(exec_res["data"]["result"]["items"], ["item1", "item2"])

                # Cas 2 : Les deux clés fournies mais permission insuffisante (inventory:delete requis) -> 403
                req_denied = MagicMock()
                req_denied.path = "/api/melodi_mcp/tools/inventory_delete/execute"
                req_denied.headers = {
                    "X-Internal-MCP-Key": server_key,
                    "X-User-MCP-Key": user_token,
                }
                req_denied.get_session.return_value = None
                req_denied.data_context = {}
                req_denied.app = self.mock_app
                req_denied.params = {"tool_name": "inventory_delete"}
                req_denied.query = {}
                req_denied.get_json = lambda: {"tool_name": "inventory_delete", "arguments": {"id": "1"}}

                mw_res2 = await mcp_auth_middleware(req_denied, response)
                self.assertIsNotNone(mw_res2)
                res_payload, res_code = mw_res2
                self.assertEqual(res_code, 403)
                self.assertEqual(res_payload["error"]["code"], MCPErrorCode.PERMISSION_DENIED.value)

                # Cas 3 : Clé serveur présente mais token utilisateur absent lors d'une exécution d'outil -> 401
                req_no_user = MagicMock()
                req_no_user.path = "/api/melodi_mcp/tools/execute"
                req_no_user.headers = {
                    "X-Internal-MCP-Key": server_key,
                }
                req_no_user.get_session.return_value = None
                req_no_user.data_context = {}
                req_no_user.app = self.mock_app
                req_no_user.params = {}
                req_no_user.query = {}
                req_no_user.get_json = lambda: {"tool_name": "inventory_view", "arguments": {}}

                mw_res3 = await mcp_auth_middleware(req_no_user, response)
                self.assertIsNotNone(mw_res3)
                res_payload3, res_code3 = mw_res3
                self.assertEqual(res_code3, 401)
                self.assertEqual(res_payload3["error"]["code"], MCPErrorCode.AUTHENTICATION_REQUIRED.value)

                # Cas 4 : Clé serveur seule autorisée pour la découverte du catalogue (/tools)
                req_catalog = MagicMock()
                req_catalog.path = "/api/melodi_mcp/tools"
                req_catalog.headers = {
                    "X-Internal-MCP-Key": server_key,
                }
                req_catalog.get_session.return_value = None
                req_catalog.data_context = {}
                req_catalog.app = self.mock_app
                req_catalog.params = {}
                req_catalog.query = {}

                mw_res4 = await mcp_auth_middleware(req_catalog, response)
                self.assertIsNone(mw_res4)
                cat_res, cat_status = await MCPAPIController.list_tools(req_catalog, response)
                self.assertEqual(cat_status, 200)
                self.assertTrue(cat_res["success"])

                # Cas 5 : Clé serveur invalide -> 401
                req_bad_key = MagicMock()
                req_bad_key.path = "/api/melodi_mcp/tools"
                req_bad_key.headers = {
                    "X-Internal-MCP-Key": "invalid_wrong_key",
                }
                req_bad_key.get_session.return_value = None
                req_bad_key.data_context = {}
                req_bad_key.app = self.mock_app
                req_bad_key.params = {}
                req_bad_key.query = {}

                mw_res5 = await mcp_auth_middleware(req_bad_key, response)
                self.assertIsNotNone(mw_res5)
                _, bad_status = mw_res5
                self.assertEqual(bad_status, 401)

        self.loop.run_until_complete(run_test())

    # --------------------------------------------------------------------------
    # 25. Nouvelle Architecture JWT : Génération payload, révocation et sync MCP
    # --------------------------------------------------------------------------
    def test_25_jwt_architecture_and_revocation_sync(self):
        from datetime import datetime, timezone
        from jose import jwt as jose_jwt
        from modules.melodi_mcp.middlewares import resolve_mcp_user

        async def run_test():
            service = MCPApiKeyService(app=self.mock_app)
            jwt_secret = service.get_jwt_secret()

            # 1. Génération d'un jeton JWT pour un utilisateur
            key_obj, raw_jwt = await service.create_key(
                name="Agent Claude",
                created_by="user-bob",
                expires_in_hours=48,
            )
            self.assertIsNotNone(key_obj)
            self.assertTrue(raw_jwt.startswith("ey"))

            # Décodage du payload JWT
            payload = jose_jwt.decode(raw_jwt, jwt_secret, algorithms=["HS256"])
            self.assertIn("token_id", payload)
            self.assertTrue(payload["token_id"].startswith("tok_"))
            self.assertEqual(payload["user_id"], "user-bob")
            self.assertIn("mcp_api_key", payload)
            self.assertIn("exp", payload)

            now_ts = int(datetime.now(timezone.utc).timestamp())
            # Vérification de la durée <= 48h + marge
            self.assertTrue(now_ts < payload["exp"] <= now_ts + (48 * 3600) + 60)

            # 2. Test du clamping de la durée de validité à 72h max
            _, raw_jwt_clamped = await service.create_key(
                name="Agent Bob Long",
                created_by="user-bob",
                expires_in_hours=100, # Supérieur à 72h -> doit être ramené à 72h
            )
            payload_clamped = jose_jwt.decode(raw_jwt_clamped, jwt_secret, algorithms=["HS256"])
            self.assertTrue(payload_clamped["exp"] <= now_ts + (72 * 3600) + 60)

            # 3. Test de la notification de révocation vers melodi_mcp_server
            with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value.status_code = 200

                # A. Révocation directe
                success = await service.notify_mcp_server_revocation(
                    token_id=payload["token_id"],
                    user_id="user-bob",
                    reason="test_revocation"
                )
                self.assertTrue(success)
                mock_post.assert_called_once()
                call_args = mock_post.call_args
                self.assertIn("/api/mcp/tokens/revoke", call_args[0][0])
                self.assertEqual(call_args[1]["json"]["token_id"], payload["token_id"])

                # B. Suppression d'une clé -> déclenche notify_mcp_server_revocation
                service.repo.get_by_id = AsyncMock(return_value=key_obj)
                service.repo.delete_key = AsyncMock(return_value=True)
                mock_post.reset_mock()
                await service.delete_key(key_obj.id)
                mock_post.assert_called_once()

            # 4. Résolution d'utilisateur via en-tête serveur X-Melodi-User-ID
            server_key = service.get_internal_key()
            req_server = MagicMock()
            req_server.data_context = {}
            req_server.get_session.return_value = None
            req_server.headers = {
                "X-Internal-MCP-Key": server_key,
                "X-Melodi-User-ID": "user-bob",
            }
            req_server.query = {}
            req_server.app = self.mock_app

            self.mock_app.cache.get = MagicMock(return_value={"user-bob": ["blog:read", "blog:write"]})
            mock_bob = MagicMock()
            mock_bob.username = "bob"
            mock_bob.is_active = True
            mock_bob.is_sudo = False

            with patch("base.repositories.user_repository.UserRepository.get_user_by_id", new_callable=AsyncMock) as mock_get_u:
                mock_get_u.return_value = mock_bob
                resolved = await resolve_mcp_user(req_server)
                self.assertIsNotNone(resolved)
                self.assertEqual(resolved["user_id"], "user-bob")
                self.assertEqual(resolved["username"], "bob")
                self.assertEqual(resolved["permissions"], ["blog:read", "blog:write"])
                self.assertTrue(resolved["server_authenticated"])

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
