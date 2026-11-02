import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from decimal import Decimal

from modules.melodi_pos.config import POSTables, MODULE_NAME, PREFIX_TABLE
from modules.melodi_pos.models.models import (
    POSProductModel,
    POSOrderModel,
    POSOrderItemModel,
    POSCategory,
    POSPaymentMethod,
    POSOrderStatus
)
from modules.melodi_pos.services.pos_service import POSService
from modules.melodi_pos.module import module as pos_module


class TestMelodiPOS(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_pos_module_metadata(self):
        self.assertEqual(pos_module.name, "melodi_pos")
        permissions = pos_module._get_permissions()
        perm_ids = [p.id for p in permissions]
        self.assertTrue(any("pos:read" in pid for pid in perm_ids))
        self.assertTrue(any("pos:write" in pid for pid in perm_ids))

    def test_pos_table_naming_and_dynamic_prefixes(self):
        self.assertEqual(MODULE_NAME, "melodi_pos")
        self.assertEqual(POSTables.PRODUCTS, f"{PREFIX_TABLE}products")
        self.assertEqual(POSTables.ORDERS, f"{PREFIX_TABLE}orders")
        self.assertEqual(POSTables.ORDER_ITEMS, f"{PREFIX_TABLE}order_items")
        self.assertEqual(POSProductModel.__tablename__, POSTables.PRODUCTS)
        self.assertEqual(POSOrderModel.__tablename__, POSTables.ORDERS)
        self.assertEqual(POSOrderItemModel.__tablename__, POSTables.ORDER_ITEMS)

    def test_pos_create_order_logic(self):
        async def run():
            session = MagicMock()
            session.execute = AsyncMock()
            session.add = MagicMock()
            session.flush = AsyncMock()

            branch_id = "branch-douala"
            payload = {
                "customer_name": "Jean Dupont",
                "cashier_name": "Alice",
                "items": [
                    {
                        "product_id": "prod-1",
                        "name": "Baguette Tradition",
                        "price": 250,
                        "quantity": 3
                    },
                    {
                        "product_id": "prod-2",
                        "name": "Croissant",
                        "price": 400,
                        "quantity": 2
                    }
                ],
                "discount_amount": 50,
                "tax_amount": 0,
                "amount_paid": 2000,
                "payment_method": "CASH"
            }

            order = await POSService.create_order(session, branch_id, payload)

            # Subtotal = (250 * 3) + (400 * 2) = 750 + 800 = 1550
            # Total = 1550 - 50 = 1500
            # Change = 2000 - 1500 = 500
            self.assertEqual(order["customer_name"], "Jean Dupont")
            self.assertEqual(order["total_amount"], 1500.0)
            self.assertEqual(order["amount_paid"], 2000.0)
            self.assertEqual(order["change_given"], 500.0)
            self.assertEqual(order["payment_method"], "CASH")
            self.assertEqual(len(order["items"]), 2)
            self.assertTrue(order["order_number"].startswith("POS-"))

            session.add.assert_called_once()
            self.assertTrue(session.execute.called)

        self.loop.run_until_complete(run())


if __name__ == "__main__":
    unittest.main()
