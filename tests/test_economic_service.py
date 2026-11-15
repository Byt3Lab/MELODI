import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime
from decimal import Decimal
from modules.melodi_economic.models.enums import (
    OperationType,
    OperationCategory,
    OperationStatus,
    MovementType,
    MovementDirection,
    CorrectionType,
    EventStatus
)
from modules.melodi_economic.models.operation_model import EconomicOperationModel
from modules.melodi_economic.models.movement_model import EconomicMovementModel
from modules.melodi_economic.models.correction_model import EconomicCorrectionModel
from modules.melodi_economic.models.event_model import EconomicEventModel
from modules.melodi_economic.engine.validation_engine import EconomicValidationEngine, EconomicValidationError
from modules.melodi_economic.services.operation_service import OperationService


class TestEconomicService(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_validation_engine_valid_payload(self):
        payload = {
            "branch_id": "branch-douala",
            "operation_type": "SALE",
            "source_module": "melodi_retail",
            "source_entity": "sale",
            "source_id": "SALE-001",
            "total_amount": "25000.50",
            "currency_code": "XAF",
            "movements": [
                {
                    "movement_type": "CASH_INFLOW",
                    "direction": "IN",
                    "economic_object_type": "TREASURY_ACCOUNT",
                    "economic_object_id": "caisse-1",
                    "amount": "25000.50"
                }
            ],
            "lines": [
                {
                    "description": "Article 1",
                    "quantity": "2",
                    "unit_price": "12500.25"
                }
            ],
            "parties": [
                {
                    "role": "CUSTOMER",
                    "party_name": "Client Comptant"
                }
            ]
        }
        res = EconomicValidationEngine.validate_operation_payload(payload)
        self.assertEqual(res["branch_id"], "branch-douala")
        self.assertEqual(res["operation_type"], OperationType.SALE)
        self.assertEqual(res["operation_category"], OperationCategory.COMMERCIAL)
        self.assertEqual(res["total_amount"], Decimal("25000.50"))
        self.assertEqual(len(res["movements"]), 1)
        self.assertEqual(len(res["lines"]), 1)
        self.assertEqual(len(res["parties"]), 1)

    def test_validation_engine_missing_branch(self):
        payload = {
            "operation_type": "SALE",
            "source_module": "melodi_retail",
            "source_entity": "sale",
            "source_id": "SALE-001"
        }
        with self.assertRaises(EconomicValidationError) as ctx:
            EconomicValidationEngine.validate_operation_payload(payload)
        self.assertEqual(ctx.exception.code, "MISSING_BRANCH_ID")

    def test_validation_engine_invalid_currency(self):
        payload = {
            "branch_id": "branch-douala",
            "operation_type": "SALE",
            "source_module": "melodi_retail",
            "source_entity": "sale",
            "source_id": "SALE-001",
            "currency_code": "INVALID_CURRENCY"
        }
        with self.assertRaises(EconomicValidationError) as ctx:
            EconomicValidationEngine.validate_operation_payload(payload)
        self.assertEqual(ctx.exception.code, "INVALID_CURRENCY")

    def test_record_operation_idempotency(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            # Mock existing operation on second lookup
            existing_op = EconomicOperationModel(
                operation_id="op-existing-1",
                sequence_number=10,
                branch_id="branch-1",
                operation_type=OperationType.PAYMENT,
                operation_category=OperationCategory.FINANCIAL,
                source_module="melodi_treasury",
                source_entity="tx",
                source_id="TX-100",
                idempotency_key="treasury:tx:TX-100",
                currency_code="XAF",
                total_amount=Decimal("5000.0000"),
                occurred_at=datetime.utcnow(),
                status=OperationStatus.CONFIRMED
            )

            result_mock = MagicMock()
            result_mock.scalar_one_or_none.return_value = existing_op
            session.execute = AsyncMock(return_value=result_mock)

            payload = {
                "branch_id": "branch-1",
                "operation_type": "PAYMENT",
                "source_module": "melodi_treasury",
                "source_entity": "tx",
                "source_id": "TX-100",
                "idempotency_key": "treasury:tx:TX-100",
                "currency_code": "XAF",
                "total_amount": "5000.0000"
            }

            op, is_new = await OperationService.record_operation(session, payload)
            self.assertFalse(is_new)
            self.assertEqual(op.operation_id, "op-existing-1")

        self.loop.run_until_complete(run_test())

    def test_reverse_operation_append_only(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            original_op = EconomicOperationModel(
                operation_id="op-orig-100",
                sequence_number=5,
                branch_id="branch-1",
                operation_type=OperationType.SALE,
                operation_category=OperationCategory.COMMERCIAL,
                source_module="melodi_invoicing",
                source_entity="invoice",
                source_id="INV-001",
                idempotency_key="invoicing:inv:INV-001:validated",
                currency_code="XAF",
                total_amount=Decimal("10000.0000"),
                occurred_at=datetime.utcnow(),
                status=OperationStatus.CONFIRMED
            )
            # Add an original movement
            mov = EconomicMovementModel(
                movement_id="mov-1",
                operation_id="op-orig-100",
                movement_type=MovementType.RECEIVABLE_INCREASE,
                direction=MovementDirection.IN,
                economic_object_type="CUSTOMER_RECEIVABLE",
                economic_object_id="cust-1",
                amount=Decimal("10000.0000"),
                currency_code="XAF",
                occurred_at=datetime.utcnow()
            )
            original_op.movements = [mov]
            original_op.parties = []

            result_mock = MagicMock()
            result_mock.scalar_one_or_none.return_value = original_op
            session.execute = AsyncMock(return_value=result_mock)

            reversal_op, correction = await OperationService.reverse_operation(
                session=session,
                operation_id="op-orig-100",
                reason="Client returned product",
                created_by="user-admin"
            )

            # Original status must be changed to REVERSED
            self.assertEqual(original_op.status, OperationStatus.REVERSED)

            # Reversal operation must be created
            self.assertEqual(reversal_op.operation_type, OperationType.REVERSAL)
            self.assertEqual(reversal_op.branch_id, "branch-1")
            self.assertEqual(reversal_op.total_amount, Decimal("10000.0000"))

            # Correction audit must be recorded
            self.assertEqual(correction.original_operation_id, "op-orig-100")
            self.assertEqual(correction.correction_type, CorrectionType.REVERSAL)
            self.assertEqual(correction.reason, "Client returned product")

        self.loop.run_until_complete(run_test())
