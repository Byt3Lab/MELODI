import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, patch
from decimal import Decimal
from datetime import datetime
from modules.melodi_invoicing.models.models import (
    InvoiceModel,
    InvoiceLineModel,
    InvoiceStatus,
    InvoiceType
)
from modules.melodi_treasury.models.models import TransactionDirection
from modules.melodi_invoicing.services.services import InvoicingService


class TestInvoicingService(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_calculate_invoice_totals(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            # Create invoice with two lines
            invoice = InvoiceModel(
                invoice_id="inv-123",
                branch_id="branch-1",
                invoice_type=InvoiceType.IN_CUSTOMER,
                contact_id="contact-1",
                status=InvoiceStatus.DRAFT
            )
            line1 = InvoiceLineModel(
                line_id="line-1",
                invoice_id="inv-123",
                description="Line 1",
                quantity=Decimal("2.0000"),
                unit_price=Decimal("100.0000"),
                tax_rate=Decimal("0.1925") # 19.25%
            )
            line2 = InvoiceLineModel(
                line_id="line-2",
                invoice_id="inv-123",
                description="Line 2",
                quantity=Decimal("1.0000"),
                unit_price=Decimal("50.0000"),
                tax_rate=Decimal("0.0000") # 0%
            )
            invoice.lines = [line1, line2]

            result_mock = MagicMock()
            result_mock.scalar_one_or_none = MagicMock(return_value=invoice)
            session.execute = AsyncMock(return_value=result_mock)

            res_invoice = await InvoicingService.calculate_invoice_totals(session, "inv-123")

            # Check calculations:
            # line1: 2 * 100 = 200 HT. Tax = 200 * 0.1925 = 38.5. Subtotal = 238.5
            # line2: 1 * 50 = 50 HT. Tax = 0. Subtotal = 50
            # total_amount = 238.5 + 50 = 288.5
            self.assertEqual(line1.subtotal, Decimal("238.5000"))
            self.assertEqual(line2.subtotal, Decimal("50.0000"))
            self.assertEqual(res_invoice.total_amount, Decimal("288.5000"))

        self.loop.run_until_complete(run_test())

    def test_validate_invoice_sequence(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            invoice = InvoiceModel(
                invoice_id="inv-123",
                branch_id="branch-1",
                invoice_type=InvoiceType.IN_CUSTOMER,
                contact_id="contact-1",
                status=InvoiceStatus.DRAFT,
                created_at=datetime(2026, 7, 13)
            )
            invoice.lines = []

            # Mock first query: fetch invoice
            # Mock second query: search for highest sequence number (return None for first invoice)
            first_exec_mock = MagicMock()
            first_exec_mock.scalar_one_or_none = MagicMock(return_value=invoice)

            second_exec_mock = MagicMock()
            second_exec_mock.scalars = MagicMock(return_value=MagicMock(first=MagicMock(return_value=None)))

            session.execute = AsyncMock()
            session.execute.side_effect = [first_exec_mock, second_exec_mock]

            res_invoice = await InvoicingService.validate_invoice(session, "inv-123")

            self.assertEqual(res_invoice.status, InvoiceStatus.VALIDATED)
            self.assertEqual(res_invoice.invoice_number, "INV-2026-0001")

        self.loop.run_until_complete(run_test())

    def test_register_invoice_payment(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()

            # Mock TreasuryService create_transaction safely with patch.object
            from modules.melodi_treasury.services.services import TreasuryService
            with patch.object(TreasuryService, "create_transaction", new_callable=AsyncMock) as mock_create_tx:
                invoice = InvoiceModel(
                    invoice_id="inv-123",
                    branch_id="branch-1",
                    invoice_type=InvoiceType.IN_CUSTOMER,
                    invoice_number="INV-2026-0001",
                    contact_id="contact-1",
                    status=InvoiceStatus.VALIDATED,
                    total_amount=Decimal("500.0000"),
                    amount_paid=Decimal("0.0000")
                )

                result_mock = MagicMock()
                result_mock.scalar_one_or_none = MagicMock(return_value=invoice)
                session.execute = AsyncMock(return_value=result_mock)

                res_invoice = await InvoicingService.register_invoice_payment(
                    session=session,
                    invoice_id="inv-123",
                    journal_id="journal-456",
                    amount="200.00",
                    created_by_user_id="user-999"
                )

                self.assertEqual(res_invoice.amount_paid, Decimal("200.0000"))
                self.assertEqual(res_invoice.status, InvoiceStatus.PARTIALLY_PAID)
                
                # Verify treasury service was called with IN direction
                mock_create_tx.assert_called_once()
                args, kwargs = mock_create_tx.call_args
                self.assertEqual(kwargs.get("direction"), TransactionDirection.IN)
                self.assertEqual(kwargs.get("amount"), Decimal("200.00"))

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
