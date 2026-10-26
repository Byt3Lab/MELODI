import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from decimal import Decimal
from datetime import datetime
from modules.melodi_economic.module import EconomicModule
from modules.melodi_economic.models.enums import OperationType, OperationCategory, OperationStatus
from modules.melodi_economic.models.operation_model import EconomicOperationModel


class TestEconomicIntegration(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_hook_action_record_operation(self):
        async def run_test():
            mod = EconomicModule(name="melodi_economic", router_name="melodi_economic")
            app_mock = MagicMock()
            session = MagicMock()
            session.flush = AsyncMock()
            session.commit = AsyncMock()
            session.rollback = AsyncMock()

            # Mock no existing operation on idempotency check
            mock_res_empty = MagicMock()
            mock_res_empty.scalar_one_or_none.return_value = None
            session.execute = AsyncMock(return_value=mock_res_empty)

            app_mock.db.get_session.return_value.__aenter__.return_value = session
            mod.app = app_mock
            mod.notify_event_listener = AsyncMock()

            payload = {
                "branch_id": "branch-douala",
                "operation_type": "SALE",
                "source_module": "melodi_retail",
                "source_entity": "sale",
                "source_id": "SALE-999",
                "total_amount": "50000.00",
                "currency_code": "XAF"
            }

            result = await mod.action_record_operation(payload)
            self.assertTrue(result["success"])
            self.assertTrue(result["is_new"])
            self.assertEqual(result["status"], "CONFIRMED")
            session.commit.assert_called_once()

        self.loop.run_until_complete(run_test())

    def test_hook_action_reverse_operation(self):
        async def run_test():
            mod = EconomicModule(name="melodi_economic", router_name="melodi_economic")
            app_mock = MagicMock()
            session = MagicMock()
            session.flush = AsyncMock()
            session.commit = AsyncMock()
            session.rollback = AsyncMock()

            original_op = EconomicOperationModel(
                operation_id="op-to-reverse",
                sequence_number=1,
                branch_id="branch-douala",
                operation_type=OperationType.SALE,
                operation_category=OperationCategory.COMMERCIAL,
                source_module="melodi_retail",
                source_entity="sale",
                source_id="SALE-999",
                idempotency_key="retail:sale:999",
                currency_code="XAF",
                total_amount=Decimal("50000.00"),
                occurred_at=datetime.utcnow(),
                status=OperationStatus.CONFIRMED
            )
            original_op.movements = []
            original_op.parties = []

            mock_res = MagicMock()
            mock_res.scalar_one_or_none.return_value = original_op
            session.execute = AsyncMock(return_value=mock_res)

            app_mock.db.get_session.return_value.__aenter__.return_value = session
            mod.app = app_mock
            mod.notify_event_listener = AsyncMock()

            result = await mod.action_reverse_operation({
                "operation_id": "op-to-reverse",
                "reason": "Test reversal",
                "created_by": "user-test"
            })

            self.assertTrue(result["success"])
            self.assertEqual(result["status"], "REVERSED")
            self.assertTrue(result["reversal_operation_id"].startswith("eco-rev-"))
            session.commit.assert_called_once()

        self.loop.run_until_complete(run_test())

    def test_bilingual_translations(self):
        mod = EconomicModule(name="melodi_economic", router_name="melodi_economic")
        app_mock = MagicMock()
        app_mock.config.LANG = "fr"
        app_mock.config.PATH_DIR_MODULES = "/home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules"
        app_mock.config.PATH_DIR_BASE_MODULE = "/home/gomsugaetant/Documents/byt3lab/projets/MELODI/base"
        app_mock.prefix_table.get.return_value = "ml_eco_"
        mod.init(app_mock, "melodi_economic")

        # Test French
        self.assertEqual(mod.t("melodi_economic.dashboard_title", lang="fr"), "Moteur Économique Universel")
        self.assertEqual(mod.t("melodi_economic.nav_root", lang="fr"), "Moteur Économique")
        self.assertEqual(mod.t("melodi_economic.status_confirmed", lang="fr"), "Confirmé")

        # Test English
        self.assertEqual(mod.t("melodi_economic.dashboard_title", lang="en"), "Universal Economic Engine")
        self.assertEqual(mod.t("melodi_economic.nav_root", lang="en"), "Economic Engine")
        self.assertEqual(mod.t("melodi_economic.status_confirmed", lang="en"), "Confirmed")
        self.assertEqual(mod.t("melodi_economic.btn_explore_ledger", lang="en"), "Explore Ledger")
        self.assertEqual(mod.t("melodi_economic.perm_op_read", lang="en"), "View operations and economic events")
