import unittest
import asyncio
from unittest.mock import MagicMock

from core import PATH_DIR_MODULES, PATH_DIR_BASE_MODULE
from core.page_builder import ComponentRegistry, Page
from modules.example_supplier.module import ExampleSupplierModule
from modules.example_consumer.module import ExampleConsumerModule
from modules.example_consumer.controllers.web import ConsumerWebController


class TestExampleModulesIntegration(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.registry = ComponentRegistry()
        ComponentRegistry.set_default(self.registry)

        self.app = MagicMock()
        self.app.config.PATH_DIR_MODULES = PATH_DIR_MODULES
        self.app.config.PATH_DIR_BASE_MODULE = PATH_DIR_BASE_MODULE
        self.app.config.LANG = "fr"
        self.app.component_registry = self.registry
        self.app.default_global_template_context = {"component_registry": self.registry}
        self.app.module_manager.run_func_when_module_loaded = unittest.mock.AsyncMock()
        base_mock = MagicMock()
        base_mock.inject_user_context = unittest.mock.AsyncMock(return_value={})
        base_mock.t = MagicMock(return_value=None)
        # Initialiser le module fournisseur
        self.supplier = ExampleSupplierModule(name="example_supplier", router_name="example_supplier")
        self.supplier.init(app=self.app, dirname="example_supplier")
        await self.supplier.load()

        # Initialiser le module consommateur
        self.consumer = ExampleConsumerModule(name="example_consumer", router_name="example_consumer")
        self.consumer.init(app=self.app, dirname="example_consumer")
        await self.consumer.load()

        self.app.module_manager.modules = {
            "base": base_mock,
            "example_supplier": self.supplier,
            "example_consumer": self.consumer
        }

    def test_01_supplier_registered_components(self):
        """Vérifie que example_supplier a bien enregistré ses composants."""
        badge = self.registry.get("example_supplier", "status_badge")
        self.assertIsNotNone(badge)
        self.assertEqual(badge.tag, "example-supplier-status-badge")
        collector = badge.collect_all_assets()
        self.assertIn("/static/example_supplier/js/status_badge.js", [a.path for a in collector.get_sorted_js()])
        self.assertIn("/static/example_supplier/css/status_badge.css", [a.path for a in collector.get_sorted_css()])

        card = self.registry.get("example_supplier", "product_card")
        self.assertIsNotNone(card)
        self.assertEqual(card.tag, "example-supplier-product-card")
        self.assertTrue(any(t.as_template and t.path == "components/product_card.html" for t in card.templates))
        self.assertIn(("example_supplier", "status_badge"), card.dependencies)

    async def test_02_consumer_pwa_shell_rendering(self):
        """Vérifie que la vue MelodiJS du consommateur injecte les scripts, styles et templates du fournisseur."""
        from core.routing import Request, Response
        req = MagicMock(spec=Request)
        req.app = self.app

        res = Response()
        res.set_module(self.consumer)
        res.global_template_context["user_is_authenticated"] = True
        res.global_template_context["current_user"] = {"username": "admin", "is_sudo": True}

        html = await ConsumerWebController.admin_pwa(req, res)

        # 1. Vérification de la présence du badge fournisseur et du routeur PWA
        self.assertIn("<example-supplier-status-badge", html)
        self.assertIn("<router-view", html)

        # 2. Vérification de l'injection des styles CSS des composants
        self.assertIn("/static/example_supplier/css/status_badge.css", html)
        self.assertIn("/static/example_supplier/css/product_card.css", html)

        # 3. Vérification de l'injection des scripts JS des composants
        self.assertIn("/static/example_supplier/js/status_badge.js", html)
        self.assertIn("/static/example_supplier/js/product_card.js", html)

        # 4. Vérification de l'injection du template SSR éjecté du product-card
        self.assertIn('<template id="tpl-example-supplier-product-card">', html)
        self.assertIn("Commander l'article", html)

    async def test_03_consumer_pagebuilder_rendering(self):
        """Vérifie que la vue PageBuilder du consommateur assemble les composants du fournisseur côté serveur."""
        from core.routing import Request, Response
        req = MagicMock(spec=Request)
        req.app = self.app

        res = Response()
        res.set_module(self.consumer)
        res.global_template_context["user_is_authenticated"] = True
        res.global_template_context["current_user"] = {"username": "admin", "is_sudo": True}

        html = await ConsumerWebController.admin_pagebuilder(req, res)

        # Vérification que le produit instancié en Python est bien présent avec ses attributs
        self.assertIn("<example-supplier-product-card", html)
        self.assertIn('product-id="202"', html)
        self.assertIn('title="Croissant Pur Beurre AOP"', html)
        self.assertIn('price="2.20"', html)

        # Vérification que le badge instancié en Python est bien présent
        self.assertIn("<example-supplier-status-badge", html)
        self.assertIn('status="online"', html)
        self.assertIn('label="Serveur Fournisseur"', html)

        # Les assets sont automatiquement présents
        self.assertIn("/static/example_supplier/js/product_card.js", html)
        self.assertIn("/static/example_supplier/js/status_badge.js", html)


if __name__ == "__main__":
    unittest.main()
