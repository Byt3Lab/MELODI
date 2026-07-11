"""
tests/test_melodi_orm.py
========================
Tests unitaires complets pour le système de relations de MelodiORM.
"""

from __future__ import annotations

import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock

from core.melodi_orm import (
    Model,
    ModelRegistry,
    ForeignKey,
    Relation,
    VirtualRelation,
    RelationNotAvailableError,
)
from core.melodi_orm.query import Query, SQLCompiler


# --------------------------------------------------------------------------- #
#  Définitions de modèles de test                                             #
# --------------------------------------------------------------------------- #

class Contact(Model):
    __module_name__ = "base"
    name = "default"
    country = "CM"
    city = "Douala"


class Category(Model):
    __module_name__ = "stock"
    name = "default"


class Product(Model):
    __module_name__ = "stock"
    name = "default"
    category_id = None
    
    # ForeignKey physique (même module)
    category = ForeignKey("stock.Category", local_field="category_id")


class SaleOrder(Model):
    __module_name__ = "sales"
    number = "SO001"
    customer_id = None
    currency_id = None
    
    # Relation logique (inter-module)
    customer = Relation("base.Contact", local_field="customer_id")
    # Relation pointant vers un module absent
    crm_lead = Relation("crm.Lead", local_field="customer_id")
    # Relation virtuelle
    stats = VirtualRelation(provider="crm.statistics_provider")


# --------------------------------------------------------------------------- #
#  Classe de test                                                             #
# --------------------------------------------------------------------------- #

class TestMelodiORM(unittest.TestCase):

    def setUp(self) -> None:
        # Réinitialiser le registre avant chaque test
        ModelRegistry.clear()
        ModelRegistry.register(Contact)
        ModelRegistry.register(Category)
        ModelRegistry.register(Product)
        ModelRegistry.register(SaleOrder)

    def test_registry_registration(self) -> None:
        """Vérifie l'enregistrement et la recherche dans ModelRegistry."""
        self.assertTrue(ModelRegistry.has_model("base.Contact"))
        self.assertTrue(ModelRegistry.has_model("sales.SaleOrder"))
        self.assertEqual(ModelRegistry.get_model("base.Contact"), Contact)
        self.assertIn("base", ModelRegistry.list_modules())
        self.assertIn("sales", ModelRegistry.list_modules())

    def test_relation_not_available_error(self) -> None:
        """Vérifie que la détection d'un module absent lève bien RelationNotAvailableError."""
        order = SaleOrder(number="SO001", customer_id="123")
        
        # Le modèle crm.Lead n'est pas enregistré
        with self.assertRaises(RelationNotAvailableError) as context:
            _ = order.crm_lead

        self.assertIn("La relation 'crm_lead' sur le modèle 'SaleOrder' pointe vers le modèle absent 'crm.Lead'", str(context.exception))
        self.assertEqual(context.exception.missing_module, "crm")

    def test_simple_join_compilation(self) -> None:
        """Vérifie la compilation d'une jointure logique simple."""
        q = SaleOrder.select().join("customer")
        sql, params = q.compile()

        self.assertIn("sales_sale_order AS t0", sql)
        self.assertIn("JOIN base_contact AS t1 ON t0.customer_id = t1.id", sql)
        self.assertFalse(params)

    def test_multiple_join_compilation(self) -> None:
        """Vérifie la compilation de jointures multiples avec alias auto."""
        # On définit un modèle factice supplémentaire pour la devise
        class Currency(Model):
            __module_name__ = "base"
            code = "XAF"
            
        ModelRegistry.register(Currency)
        
        # Attacher temporairement la relation de devise
        SaleOrder.__relations__["currency"] = Relation("base.Currency", local_field="currency_id")
        
        q = SaleOrder.select().join("customer").left_join("currency")
        sql, params = q.compile()

        self.assertIn("sales_sale_order AS t0", sql)
        self.assertIn("JOIN base_contact AS t1 ON t0.customer_id = t1.id", sql)
        self.assertIn("LEFT JOIN base_currency AS t2 ON t0.currency_id = t2.id", sql)

        # Nettoyage
        del SaleOrder.__relations__["currency"]

    def test_where_relation_filters(self) -> None:
        """Vérifie la compilation des filtres avec syntaxe dunder (ex: customer__country)."""
        q = SaleOrder.select().where(customer__country="CM", customer__name__icontains="Gaetan")
        sql, params = q.compile()

        self.assertIn("JOIN base_contact AS t1 ON t0.customer_id = t1.id", sql)
        self.assertIn("t1.country = :p1", sql)
        self.assertIn("t1.name ILIKE :p2", sql)
        self.assertEqual(params["p1"], "CM")
        self.assertEqual(params["p2"], "%Gaetan%")

    def test_order_by_relation(self) -> None:
        """Vérifie le tri sur un champ de relation."""
        q = SaleOrder.select().join("customer").order_by("customer.name")
        sql, _ = q.compile()
        self.assertIn("ORDER BY t1.name ASC", sql)

    def test_group_by_relation(self) -> None:
        """Vérifie le regroupement sur un champ de relation."""
        q = SaleOrder.select().join("customer").group_by("customer.country")
        sql, _ = q.compile()
        self.assertIn("GROUP BY t1.country", sql)

    def test_lazy_loading(self) -> None:
        """Vérifie le lazy loading et le cache d'accès."""
        order = SaleOrder(number="SO002", customer_id="c_100")
        
        # Mocker la méthode asynchrone de chargement
        lazy_mock = AsyncMock(return_value=Contact(id="c_100", name="Gaetan"))
        SaleOrder.customer.load_lazy_async = lazy_mock
        
        # Premier accès déclenche la requête
        c1 = order.customer
        self.assertIsNotNone(c1)
        self.assertEqual(c1.name, "Gaetan")
        lazy_mock.assert_called_once()
        
        # Deuxième accès utilise le cache d'instance
        c2 = order.customer
        self.assertEqual(c2, c1)
        lazy_mock.assert_called_once()  # Toujours 1 seul appel

    def test_virtual_relation_provider(self) -> None:
        """Vérifie la résolution des relations virtuelles via provider."""
        provider_mock = MagicMock(return_value={"sales_count": 42})
        SaleOrder.stats.provider = provider_mock
        
        order = SaleOrder(number="SO003")
        res = order.stats
        
        self.assertEqual(res, {"sales_count": 42})
        provider_mock.assert_called_once_with(order)


if __name__ == "__main__":
    unittest.main()
