import unittest
from datetime import datetime
from decimal import Decimal
from modules.melodi_economic.config import MelodiEconomicTables
from modules.melodi_economic.models.enums import (
    OperationType,
    OperationCategory,
    OperationStatus,
    MovementType,
    MovementDirection,
    PartyRole,
    RelationType,
    CorrectionType,
    EventStatus,
    ProjectionStatus
)
from modules.melodi_economic.models.operation_model import EconomicOperationModel
from modules.melodi_economic.models.movement_model import EconomicMovementModel
from modules.melodi_economic.models.operation_line_model import EconomicOperationLineModel
from modules.melodi_economic.models.party_model import EconomicPartyModel
from modules.melodi_economic.models.settlement_model import EconomicSettlementModel
from modules.melodi_economic.models.tax_fact_model import EconomicTaxFactModel
from modules.melodi_economic.models.document_model import EconomicDocumentModel
from modules.melodi_economic.models.relation_model import EconomicRelationModel
from modules.melodi_economic.models.correction_model import EconomicCorrectionModel
from modules.melodi_economic.models.event_model import EconomicEventModel
from modules.melodi_economic.models.projection_model import EconomicProjectionModel


class TestEconomicModels(unittest.TestCase):

    def test_table_names(self):
        self.assertEqual(MelodiEconomicTables.OPERATIONS, "ml_eco_operations")
        self.assertEqual(MelodiEconomicTables.MOVEMENTS, "ml_eco_movements")
        self.assertEqual(MelodiEconomicTables.EVENTS, "ml_eco_events")
        self.assertEqual(MelodiEconomicTables.PROJECTIONS, "ml_eco_projections")

    def test_operation_model_dict(self):
        now = datetime.utcnow()
        op = EconomicOperationModel(
            operation_id="op-test-1",
            sequence_number=1,
            branch_id="branch-douala",
            operation_type=OperationType.SALE,
            operation_category=OperationCategory.COMMERCIAL,
            source_module="melodi_retail",
            source_entity="sale",
            source_id="SALE-100",
            idempotency_key="retail:sale:100",
            currency_code="XAF",
            total_amount=Decimal("15000.0000"),
            occurred_at=now,
            status=OperationStatus.CONFIRMED,
            description="Test sale"
        )
        d = op.to_dict()
        self.assertEqual(d["operation_id"], "op-test-1")
        self.assertEqual(d["sequence_number"], 1)
        self.assertEqual(d["branch_id"], "branch-douala")
        self.assertEqual(d["operation_type"], "SALE")
        self.assertEqual(d["total_amount"], "15000.0000")
        self.assertEqual(d["status"], "CONFIRMED")

    def test_movement_model_dict(self):
        now = datetime.utcnow()
        mov = EconomicMovementModel(
            movement_id="mov-test-1",
            operation_id="op-test-1",
            movement_type=MovementType.CASH_INFLOW,
            direction=MovementDirection.IN,
            economic_object_type="TREASURY_ACCOUNT",
            economic_object_id="journal-cash-1",
            amount=Decimal("5000.0000"),
            currency_code="XAF",
            occurred_at=now
        )
        d = mov.to_dict()
        self.assertEqual(d["movement_id"], "mov-test-1")
        self.assertEqual(d["movement_type"], "CASH_INFLOW")
        self.assertEqual(d["direction"], "IN")
        self.assertEqual(d["amount"], "5000.0000")

    def test_settlement_model_dict(self):
        now = datetime.utcnow()
        settle = EconomicSettlementModel(
            settlement_id="set-1",
            operation_id="op-test-1",
            settlement_type="DIRECT_PAYMENT",
            payment_method="CASH",
            reference="REC-001",
            target_obligation_type="INVOICE",
            target_obligation_id="inv-123",
            amount=Decimal("5000.0000"),
            currency_code="XAF",
            fee_amount=Decimal("0.0000"),
            settled_at=now
        )
        d = settle.to_dict()
        self.assertEqual(d["settlement_id"], "set-1")
        self.assertEqual(d["target_obligation_id"], "inv-123")

    def test_projection_model_dict(self):
        proj = EconomicProjectionModel(
            projection_id="proj-syscohada",
            adapter_name="melodi_accounting_syscohada",
            adapter_version="1.0.0",
            branch_id="branch-douala",
            status=ProjectionStatus.ACTIVE,
            last_processed_sequence=42
        )
        d = proj.to_dict()
        self.assertEqual(d["adapter_name"], "melodi_accounting_syscohada")
        self.assertEqual(d["last_processed_sequence"], 42)
        self.assertEqual(d["status"], "ACTIVE")
