import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock

from modules.melodi_mcp_example.config import MODULE_NAME
from modules.melodi_mcp_example.module import MelodiMCPExampleModule
from modules.melodi_mcp_example.services.blog_service import EcoBlogService, INITIAL_SEED_ARTICLES
from modules.melodi_mcp.services.tool_registry import ToolRegistry
from modules.melodi_mcp.services.executor import ToolExecutor


class TestMelodiMCPExample(unittest.TestCase):
    """Tests pour le module melodi_mcp_example et l'enregistrement de ses tools MCP."""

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

    def test_01_seed_initial_data(self):
        async def run_test():
            # Mock de session pour le seed
            session = MagicMock()
            session.commit = AsyncMock()
            session.flush = AsyncMock()

            # Premier appel : count = 0 -> création des articles
            res_count_zero = MagicMock()
            res_count_zero.scalar = MagicMock(return_value=0)
            res_count_zero.scalar_one_or_none = MagicMock(return_value=None)
            session.execute = AsyncMock(return_value=res_count_zero)

            created_count = await EcoBlogService.seed_initial_data(session)
            self.assertEqual(created_count, len(INITIAL_SEED_ARTICLES))
            self.assertTrue(session.add.called)
            self.assertTrue(session.commit.called)

        self.loop.run_until_complete(run_test())

    def test_02_tools_definition_structure(self):
        mod = MelodiMCPExampleModule(name=MODULE_NAME, router_name=MODULE_NAME)
        mod.app = self.mock_app

        tools = mod._get_mcp_tools_definitions()
        self.assertGreaterEqual(len(tools), 6)

        tool_names = [t["name"] for t in tools]
        self.assertIn("ecoblog_list_articles", tool_names)
        self.assertIn("ecoblog_get_article", tool_names)
        self.assertIn("ecoblog_search_articles", tool_names)
        self.assertIn("ecoblog_get_stats", tool_names)
        self.assertIn("ecoblog_create_article", tool_names)
        self.assertIn("ecoblog_delete_article", tool_names)

        # Vérifier que l'outil de suppression exige confirmation et est destructif
        delete_tool = next(t for t in tools if t["name"] == "ecoblog_delete_article")
        self.assertTrue(delete_tool["destructive"])
        self.assertTrue(delete_tool["confirmation_required"])
        self.assertEqual(delete_tool["required_permissions"], ["blog:admin"])

    def test_03_registration_in_mcp_registry(self):
        mod = MelodiMCPExampleModule(name=MODULE_NAME, router_name=MODULE_NAME)
        mod.app = self.mock_app

        tools = mod._get_mcp_tools_definitions()
        registry = ToolRegistry(app=self.mock_app)

        # Enregistrement de chaque outil dans le registre melodi_mcp
        for t in tools:
            registry.register_dict(t)

        self.assertEqual(len(registry.list_tools()), len(tools))
        retrieved = registry.get("ecoblog_search_articles")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.module, "melodi_mcp_example")
        self.assertTrue(retrieved.read_only)

    def test_04_execute_ecoblog_tool_via_mcp_executor(self):
        async def run_test():
            mod = MelodiMCPExampleModule(name=MODULE_NAME, router_name=MODULE_NAME)
            mod.app = self.mock_app

            tools = mod._get_mcp_tools_definitions()
            registry = ToolRegistry(app=self.mock_app)
            for t in tools:
                registry.register_dict(t)

            # Mock du retour de l'action dans HookManager
            mock_article = {
                "id": 1,
                "title": "ZLECAF en marche",
                "summary": "Échanges intra-africains",
                "country_code": "PAN",
                "category": "macroéconomie"
            }
            self.mock_action_manager.execute.return_value = {"articles": [mock_article], "pagination": {"total": 1}}

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "analyste_eco", "is_sudo": False, "permissions": ["blog:read"]}

            res = await executor.execute(
                tool_name="ecoblog_list_articles",
                arguments={"category": "macroéconomie", "page": 1},
                user_context=user_ctx,
                correlation_id="corr-mcp-demo-1"
            )

            self.assertTrue(res["success"])
            self.assertEqual(res["correlation_id"], "corr-mcp-demo-1")
            self.assertEqual(res["data"]["result"]["pagination"]["total"], 1)
            self.assertEqual(res["data"]["metadata"]["tool"], "ecoblog_list_articles")

        self.loop.run_until_complete(run_test())

    def test_05_delete_tool_blocks_without_confirmation(self):
        async def run_test():
            mod = MelodiMCPExampleModule(name=MODULE_NAME, router_name=MODULE_NAME)
            mod.app = self.mock_app

            tools = mod._get_mcp_tools_definitions()
            registry = ToolRegistry(app=self.mock_app)
            for t in tools:
                registry.register_dict(t)

            executor = ToolExecutor(registry=registry, app=self.mock_app)
            user_ctx = {"user_id": "admin_eco", "is_sudo": True}

            # Sans confirmed=True -> doit être rejeté
            res = await executor.execute(
                tool_name="ecoblog_delete_article",
                arguments={"article_id": 42},
                user_context=user_ctx,
                confirmed=False
            )
            self.assertFalse(res["success"])
            self.assertEqual(res["error"]["code"], "CONFIRMATION_REQUIRED")

            # Avec confirmed=True -> exécution autorisée
            self.mock_action_manager.execute.return_value = {"status": "deleted", "article_id": 42}
            res2 = await executor.execute(
                tool_name="ecoblog_delete_article",
                arguments={"article_id": 42},
                user_context=user_ctx,
                confirmed=True
            )
            self.assertTrue(res2["success"])

        self.loop.run_until_complete(run_test())

    def test_06_list_articles_supports_both_limit_and_per_page(self):
        async def run_test():
            session = MagicMock()
            res_mock = MagicMock()
            res_mock.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
            res_mock.scalar = MagicMock(return_value=0)
            session.execute = AsyncMock(return_value=res_mock)

            # Test avec argument limit
            data_limit = await EcoBlogService.list_articles(session=session, limit=25)
            self.assertEqual(data_limit["pagination"]["per_page"], 25)

            # Test avec argument per_page
            data_per_page = await EcoBlogService.list_articles(session=session, per_page=15)
            self.assertEqual(data_per_page["pagination"]["per_page"], 15)

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
