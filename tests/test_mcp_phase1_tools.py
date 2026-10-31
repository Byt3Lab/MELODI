import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock

from base.module import Base
from modules.melodi_wallet.module import MelodiWalletModule
from modules.melodi_mcp.contract.errors import MCPErrorCode
from modules.melodi_mcp.services.tool_registry import ToolRegistry
from modules.melodi_mcp.services.executor import ToolExecutor


class TestMCPPhase1Tools(unittest.TestCase):
    """Tests unitaires pour l'exposition des outils MCP Phase 1 (base et melodi_wallet)."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        ToolRegistry.reset_instance()

        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        self.mock_app.cache = MagicMock()
        self.mock_app.cache.get.return_value = {}
        self.mock_app.server = MagicMock()
        self.mock_app.server.app = MagicMock()
        self.mock_app.server.app.debug = False

        self.mock_hook_manager = MagicMock()
        self.mock_action_manager = MagicMock()
        self.mock_action_manager._actions = {}
        self.mock_action_manager.execute = AsyncMock()
        self.mock_hook_manager.action = self.mock_action_manager
        self.mock_event_listener = MagicMock()
        self.mock_event_listener.notify = AsyncMock()
        self.mock_hook_manager.event_listener = self.mock_event_listener
        self.mock_app.hook_manager = self.mock_hook_manager

        self.mock_registry = MagicMock()
        self.mock_registry.zones = {"mcp_tools": {}}
        self.mock_app.registry = self.mock_registry

        self.mock_module_manager = MagicMock()
        self.mock_module_manager.isOn.return_value = True
        self.mock_app.module_manager = self.mock_module_manager

    def tearDown(self):
        ToolRegistry.reset_instance()
        self.loop.close()

    def test_01_base_tools_definitions(self):
        """Vérifie la présence et la conformité des outils MCP déclarés par le module base."""
        base_mod = Base(name="base", router_name="base")
        base_mod.app = self.mock_app

        tools = base_mod._get_mcp_tools_definitions()
        self.assertGreaterEqual(len(tools), 7)

        tool_names = [t["name"] for t in tools]
        self.assertIn("base_list_contacts", tool_names)
        self.assertIn("base_get_contact", tool_names)
        self.assertIn("base_create_contact", tool_names)
        self.assertIn("base_update_contact", tool_names)
        self.assertIn("base_list_users", tool_names)
        self.assertIn("base_list_branches", tool_names)
        self.assertIn("base_get_currencies_and_rates", tool_names)

        # Vérification d'un outil CRM
        contact_tool = next(t for t in tools if t["name"] == "base_list_contacts")
        self.assertEqual(contact_tool["category"], "crm")
        self.assertTrue(contact_tool["read_only"])
        self.assertEqual(contact_tool["required_permissions"], ["contacts:read"])
        self.assertEqual(contact_tool["handler"], "base:list_contacts")

    def test_02_wallet_tools_definitions(self):
        """Vérifie la structure et les drapeaux de sécurité des outils melodi_wallet."""
        wallet_mod = MelodiWalletModule(name="melodi_wallet", router_name="melodi_wallet")
        wallet_mod.app = self.mock_app

        tools = wallet_mod._get_mcp_tools_definitions()
        self.assertGreaterEqual(len(tools), 7)

        tool_names = [t["name"] for t in tools]
        self.assertIn("wallet_get_balance", tool_names)
        self.assertIn("wallet_get_user_wallets", tool_names)
        self.assertIn("wallet_get_transactions", tool_names)
        self.assertIn("wallet_create_wallet", tool_names)
        self.assertIn("wallet_deposit_funds", tool_names)
        self.assertIn("wallet_transfer_funds", tool_names)
        self.assertIn("wallet_pay_invoice", tool_names)

        # Vérification des outils financiers avec confirmation explicite obligatoire
        transfer_tool = next(t for t in tools if t["name"] == "wallet_transfer_funds")
        self.assertTrue(transfer_tool["confirmation_required"])
        self.assertFalse(transfer_tool["read_only"])
        self.assertEqual(transfer_tool["required_permissions"], ["wallet:transfer"])

        pay_tool = next(t for t in tools if t["name"] == "wallet_pay_invoice")
        self.assertTrue(pay_tool["confirmation_required"])
        self.assertEqual(pay_tool["required_permissions"], ["wallet:pay_invoice"])

    def test_03_registration_in_registry(self):
        """Vérifie que tous les outils Phase 1 s'enregistrent sans conflit dans ToolRegistry."""
        base_mod = Base(name="base", router_name="base")
        base_mod.app = self.mock_app
        wallet_mod = MelodiWalletModule(name="melodi_wallet", router_name="melodi_wallet")
        wallet_mod.app = self.mock_app

        registry = ToolRegistry(app=self.mock_app)
        for t in base_mod._get_mcp_tools_definitions():
            registry.register_dict(t)
        for t in wallet_mod._get_mcp_tools_definitions():
            registry.register_dict(t)

        all_tools = registry.list_tools()
        self.assertGreaterEqual(len(all_tools), 14)

        crm_tools = registry.list_tools(category="crm")
        self.assertEqual(len(crm_tools), 4)

        finance_tools = registry.list_tools(category="finance")
        self.assertEqual(len(finance_tools), 7)

    def test_04_execute_base_list_contacts_via_executor(self):
        """Teste l'exécution de base_list_contacts avec permissions et délégation à HookManager."""
        async def run_test():
            base_mod = Base(name="base", router_name="base")
            base_mod.app = self.mock_app

            registry = ToolRegistry(app=self.mock_app)
            for t in base_mod._get_mcp_tools_definitions():
                registry.register_dict(t)

            executor = ToolExecutor(registry=registry, app=self.mock_app)

            # 1. Échec si permission manquante
            user_without_perm = {"user_id": "usr-01", "is_sudo": False, "permissions": []}
            res_denied = await executor.execute(
                tool_name="base_list_contacts",
                arguments={"limit": 5},
                user_context=user_without_perm,
                correlation_id="corr-base-1"
            )
            self.assertFalse(res_denied["success"])
            self.assertEqual(res_denied["error"]["code"], MCPErrorCode.PERMISSION_DENIED.value)

            # 2. Succès si permission accordée
            user_with_perm = {"user_id": "usr-01", "is_sudo": False, "permissions": ["contacts:read"]}
            mock_contacts_data = {
                "status": "success",
                "total": 1,
                "contacts": [{"contact_id": "c1", "name": "Jean Dupont", "is_person": True}]
            }
            self.mock_action_manager.execute.return_value = mock_contacts_data

            res_ok = await executor.execute(
                tool_name="base_list_contacts",
                arguments={"limit": 5},
                user_context=user_with_perm,
                correlation_id="corr-base-2"
            )
            self.assertTrue(res_ok["success"])
            self.assertEqual(res_ok["data"]["result"]["total"], 1)
            self.mock_action_manager.execute.assert_called_with("base", "list_contacts", {
                "limit": 5,
                "_context": {
                    "user_id": "usr-01",
                    "username": None,
                    "is_sudo": False,
                    "branch_id": None,
                    "correlation_id": "corr-base-2",
                    "tool_name": "base_list_contacts",
                    "module_name": "base",
                }
            })

        self.loop.run_until_complete(run_test())

    def test_05_execute_wallet_transfer_confirmation_enforcement(self):
        """Teste que wallet_transfer_funds bloque sans confirmation explicite et s'exécute avec."""
        async def run_test():
            wallet_mod = MelodiWalletModule(name="melodi_wallet", router_name="melodi_wallet")
            wallet_mod.app = self.mock_app

            registry = ToolRegistry(app=self.mock_app)
            for t in wallet_mod._get_mcp_tools_definitions():
                registry.register_dict(t)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "usr-wallet", "is_sudo": False, "permissions": ["wallet:transfer"]}

            transfer_args = {
                "source_wallet_id": 10,
                "destination_wallet_id": 20,
                "amount": 5000.0,
                "description": "Virement d'approvisionnement"
            }

            # 1. Sans confirmation explicite -> Doit échouer avec CONFIRMATION_REQUIRED
            res_blocked = await executor.execute(
                tool_name="wallet_transfer_funds",
                arguments=transfer_args,
                user_context=user_ctx,
                confirmed=False,
                correlation_id="corr-tx-1"
            )
            self.assertFalse(res_blocked["success"])
            self.assertEqual(res_blocked["error"]["code"], MCPErrorCode.CONFIRMATION_REQUIRED.value)

            # 2. Avec confirmation explicite -> Succès
            self.mock_action_manager.execute.return_value = {
                "status": "success",
                "transfer": {"transfer_id": 99, "amount": 5000.0}
            }
            res_confirmed = await executor.execute(
                tool_name="wallet_transfer_funds",
                arguments=transfer_args,
                user_context=user_ctx,
                confirmed=True,
                correlation_id="corr-tx-2"
            )
            self.assertTrue(res_confirmed["success"])
            self.assertEqual(res_confirmed["data"]["result"]["status"], "success")

        self.loop.run_until_complete(run_test())

    def test_06_base_module_is_always_active_even_if_not_in_modules_on(self):
        """Vérifie que le module base est toujours considéré comme actif par ToolRegistry."""
        # Simule le comportement réel de MELODI où base n'est pas dans modules_on
        self.mock_module_manager.isOn.side_effect = lambda m: m == "melodi_wallet"
        self.assertFalse(self.mock_module_manager.isOn("base"))

        registry = ToolRegistry(app=self.mock_app)
        self.assertTrue(registry.is_module_active("base"))
        self.assertTrue(registry.is_module_active("melodi_wallet"))
        self.assertFalse(registry.is_module_active("uninstalled_module"))


if __name__ == "__main__":
    unittest.main()
