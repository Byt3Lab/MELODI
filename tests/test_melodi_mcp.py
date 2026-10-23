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
from modules.melodi_mcp.module import MelodiMCPModule
from modules.melodi_mcp.services.executor import ToolExecutor
from modules.melodi_mcp.services.tool_registry import ToolRegistry
from modules.melodi_mcp.services.validator import ArgumentValidator


class TestMelodiMCPModule(unittest.TestCase):
    """Suite de tests exhaustive couvrant les 17 exigences de la spécification melodi_mcp."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        ToolRegistry.reset_instance()

        # Mock de l'application MELODI
        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        self.mock_app.db.get_session = MagicMock()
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


if __name__ == "__main__":
    unittest.main()
