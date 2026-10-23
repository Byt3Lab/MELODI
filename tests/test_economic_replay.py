import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from decimal import Decimal
from datetime import datetime
from modules.melodi_economic.models.enums import OperationType, OperationCategory, OperationStatus, ProjectionStatus
from modules.melodi_economic.models.operation_model import EconomicOperationModel
from modules.melodi_economic.models.projection_model import EconomicProjectionModel
from modules.melodi_economic.services.accounting_integration_service import AccountingIntegrationService
from modules.melodi_economic.engine.replay_engine import ReplayEngine


class MockAccountingAdapter:
    """Simulateur d'adaptateur comptable (SYSCOHADA / IFRS)."""
    def __init__(self, name: str = "melodi_accounting_syscohada_mock"):
        self.name = name
        self.version = "1.0.0"
        self.journal_entries = []

    async def on_economic_operation(self, op_dict: dict):
        # Simule la génération d'écritures comptables réglementaires
        self.journal_entries.append({
            "operation_id": op_dict["operation_id"],
            "sequence_number": op_dict["sequence_number"],
            "debit": op_dict["total_amount"],
            "credit": op_dict["total_amount"]
        })


class TestEconomicReplay(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_mock_adapter_registration_and_replay(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            # 1. Enregistrement de la projection
            mock_res_empty = MagicMock()
            mock_res_empty.scalar_one_or_none.return_value = None
            session.execute = AsyncMock(return_value=mock_res_empty)

            adapter = MockAccountingAdapter()
            projection = await AccountingIntegrationService.register_adapter(
                session=session,
                adapter_name=adapter.name,
                adapter_version=adapter.version,
                branch_id="branch-douala"
            )

            self.assertEqual(projection.adapter_name, adapter.name)
            self.assertEqual(projection.last_processed_sequence, 0)
            self.assertEqual(projection.status, ProjectionStatus.ACTIVE)

            # 2. Relecture par lots de 3 opérations
            op1 = EconomicOperationModel(
                operation_id="op-1",
                sequence_number=1,
                branch_id="branch-douala",
                operation_type=OperationType.SALE,
                operation_category=OperationCategory.COMMERCIAL,
                source_module="melodi_retail",
                source_entity="sale",
                source_id="1",
                idempotency_key="retail:1",
                currency_code="XAF",
                total_amount=Decimal("1000.0000"),
                occurred_at=datetime.utcnow(),
                status=OperationStatus.CONFIRMED
            )
            op1.movements = []
            op1.lines = []
            op1.parties = []
            op1.settlements = []
            op1.tax_facts = []
            op1.documents = []

            op2 = EconomicOperationModel(
                operation_id="op-2",
                sequence_number=2,
                branch_id="branch-douala",
                operation_type=OperationType.PAYMENT,
                operation_category=OperationCategory.FINANCIAL,
                source_module="melodi_treasury",
                source_entity="tx",
                source_id="2",
                idempotency_key="treasury:2",
                currency_code="XAF",
                total_amount=Decimal("1000.0000"),
                occurred_at=datetime.utcnow(),
                status=OperationStatus.CONFIRMED
            )
            op2.movements = []
            op2.lines = []
            op2.parties = []
            op2.settlements = []
            op2.tax_facts = []
            op2.documents = []

            # Mock return of projection and stream of operations
            mock_proj_res = MagicMock()
            mock_proj_res.scalar_one_or_none.return_value = projection

            mock_ops_res = MagicMock()
            mock_ops_res.scalars.return_value.all.return_value = [op1, op2]

            session.execute = AsyncMock(side_effect=[mock_proj_res, mock_ops_res, mock_proj_res, mock_proj_res])

            replay_result = await ReplayEngine.replay_batch(
                session=session,
                projection_id=projection.projection_id,
                batch_size=10,
                handler=adapter.on_economic_operation
            )

            self.assertTrue(replay_result["success"])
            self.assertEqual(replay_result["replayed_count"], 2)
            self.assertEqual(replay_result["last_sequence"], 2)
            self.assertEqual(len(adapter.journal_entries), 2)
            self.assertEqual(adapter.journal_entries[0]["operation_id"], "op-1")
            self.assertEqual(adapter.journal_entries[1]["operation_id"], "op-2")

        self.loop.run_until_complete(run_test())

    def test_replay_interruption_and_resume(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            projection = EconomicProjectionModel(
                projection_id="proj-resume-test",
                adapter_name="melodi_accounting_test",
                adapter_version="1.0.0",
                branch_id="branch-douala",
                status=ProjectionStatus.ACTIVE,
                last_processed_sequence=1 # Checkpoint already at 1!
            )

            # Opération 2
            op2 = EconomicOperationModel(
                operation_id="op-2",
                sequence_number=2,
                branch_id="branch-douala",
                operation_type=OperationType.PAYMENT,
                operation_category=OperationCategory.FINANCIAL,
                source_module="melodi_treasury",
                source_entity="tx",
                source_id="2",
                idempotency_key="treasury:2",
                currency_code="XAF",
                total_amount=Decimal("2000.0000"),
                occurred_at=datetime.utcnow(),
                status=OperationStatus.CONFIRMED
            )
            op2.movements = []
            op2.lines = []
            op2.parties = []
            op2.settlements = []
            op2.tax_facts = []
            op2.documents = []

            adapter = MockAccountingAdapter()

            mock_proj_res = MagicMock()
            mock_proj_res.scalar_one_or_none.return_value = projection

            mock_ops_res = MagicMock()
            mock_ops_res.scalars.return_value.all.return_value = [op2]

            session.execute = AsyncMock(side_effect=[mock_proj_res, mock_ops_res, mock_proj_res])

            # Replay should resume starting from sequence > 1 (only op2)
            res = await ReplayEngine.replay_batch(
                session=session,
                projection_id=projection.projection_id,
                batch_size=10,
                handler=adapter.on_economic_operation
            )

            self.assertTrue(res["success"])
            self.assertEqual(res["replayed_count"], 1)
            self.assertEqual(adapter.journal_entries[0]["operation_id"], "op-2")

        self.loop.run_until_complete(run_test())
