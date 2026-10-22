import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from decimal import Decimal
from modules.melodi_treasury.models.models import (
    TreasuryJournalModel,
    TreasuryTransactionModel,
    JournalType,
    TransactionDirection,
    TransactionSource
)
from modules.melodi_treasury.services.services import TreasuryService


class TestTreasuryService(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_create_journal(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()
            branch_mock = MagicMock()
            branch_mock.currency_code = "XAF"
            mock_res = MagicMock()
            mock_res.scalar_one_or_none.return_value = branch_mock
            session.execute = AsyncMock(return_value=mock_res)
            branch_id = "branch_douala"
            name = "Caisse Principale Douala"
            j_type = JournalType.CASH
            initial_balance = "1000.00"

            journal = await TreasuryService.create_journal(
                session=session,
                branch_id=branch_id,
                name=name,
                journal_type=j_type,
                initial_balance=initial_balance
            )

            self.assertEqual(journal.branch_id, branch_id)
            self.assertEqual(journal.name, name)
            self.assertEqual(journal.journal_type, j_type)
            self.assertEqual(journal.balance, Decimal("1000.0000"))
            self.assertEqual(journal.currency, "XAF")
            self.assertTrue(journal.is_active)
            session.add.assert_called_once_with(journal)

        self.loop.run_until_complete(run_test())

    def test_create_transaction_in(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()
            
            journal = TreasuryJournalModel(
                journal_id="j-123",
                name="Caisse Test",
                journal_type=JournalType.CASH,
                balance=Decimal("500.0000"),
                is_active=True
            )
            
            result_mock = MagicMock()
            result_mock.scalar_one_or_none = MagicMock(return_value=journal)
            session.execute = AsyncMock(return_value=result_mock)

            tx = await TreasuryService.create_transaction(
                session=session,
                journal_id="j-123",
                direction=TransactionDirection.IN,
                source_type=TransactionSource.CUSTOMER_INVOICE,
                amount="150.00",
                created_by_user_id="user-456",
                exchange_rate="1.0000"
            )

            self.assertEqual(journal.balance, Decimal("650.0000"))
            self.assertEqual(tx.amount, Decimal("150.0000"))
            self.assertEqual(tx.direction, TransactionDirection.IN)
            self.assertEqual(tx.source_type, TransactionSource.CUSTOMER_INVOICE)
            self.assertEqual(tx.created_by_user_id, "user-456")

        self.loop.run_until_complete(run_test())

    def test_create_transaction_out_cash_insufficient(self):
        async def run_test():
            session = MagicMock()
            session.flush = AsyncMock()
            
            journal = TreasuryJournalModel(
                journal_id="j-123",
                name="Caisse Test",
                journal_type=JournalType.CASH,
                balance=Decimal("100.0000"),
                is_active=True
            )
            
            result_mock = MagicMock()
            result_mock.scalar_one_or_none = MagicMock(return_value=journal)
            session.execute = AsyncMock(return_value=result_mock)

            with self.assertRaises(ValueError) as context:
                await TreasuryService.create_transaction(
                    session=session,
                    journal_id="j-123",
                    direction=TransactionDirection.OUT,
                    source_type=TransactionSource.VENDOR_BILL,
                    amount="150.00",
                    created_by_user_id="user-456"
                )
            
            self.assertIn("Insufficient funds in cash journal", str(context.exception))

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
