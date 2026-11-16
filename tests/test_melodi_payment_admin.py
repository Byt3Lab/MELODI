import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from decimal import Decimal
from datetime import datetime, timedelta
import os
import re

from modules.melodi_payment.models.payment import PaymentModel, PaymentStatus
from modules.melodi_payment.models.payment_attempt import PaymentAttemptModel, AttemptStatus
from modules.melodi_payment.models.refund import RefundModel, RefundStatus
from modules.melodi_payment.repositories.payment_repository import PaymentRepository
from modules.melodi_payment.repositories.payment_attempt_repository import PaymentAttemptRepository
from modules.melodi_payment.repositories.refund_repository import RefundRepository
from modules.melodi_payment.controllers.web import PaymentWebController
from modules.melodi_payment.services.payment_service import PaymentService
from modules.melodi_payment.services.provider_service import ProviderService
from modules.melodi_payment.services.refund_service import RefundService


class InMemoryAdminPaymentStore:
    """Store en mémoire pour tester l'ensemble des requêtes d'administration."""

    def __init__(self):
        self.payments: dict[int, PaymentModel] = {}
        self.attempts: dict[int, PaymentAttemptModel] = {}
        self.refunds: dict[int, RefundModel] = {}
        self._seq = 1

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = self._seq
            self._seq += 1

        if isinstance(obj, PaymentModel):
            self.payments[obj.id] = obj
        elif isinstance(obj, PaymentAttemptModel):
            self.attempts[obj.id] = obj
            if obj.payment_id in self.payments:
                p = self.payments[obj.payment_id]
                if not hasattr(p, "attempts") or p.attempts is None:
                    p.attempts = []
                p.attempts.append(obj)
                obj.payment = p
        elif isinstance(obj, RefundModel):
            self.refunds[obj.id] = obj
            if obj.payment_id in self.payments:
                p = self.payments[obj.payment_id]
                if not hasattr(p, "refunds") or p.refunds is None:
                    p.refunds = []
                p.refunds.append(obj)
                obj.payment = p

    async def flush(self):
        pass

    async def commit(self):
        pass


class MockAdminAsyncSession:

    def __init__(self, store: InMemoryAdminPaymentStore):
        self.store = store

    def add(self, obj):
        self.store.add(obj)

    async def flush(self):
        await self.store.flush()

    async def commit(self):
        await self.store.commit()

    async def execute(self, stmt):
        stmt_str = str(stmt).lower()
        res_mock = MagicMock()

        # Requêtes sur RefundModel
        if "refunds" in stmt_str or "refundmodel" in stmt_str:
            items = list(self.store.refunds.values())
            res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda it=items: it))
            res_mock.scalar_one_or_none = MagicMock(return_value=items[-1] if items else None)
            total = sum(r.amount for r in items if r.status == RefundStatus.SUCCEEDED)
            res_mock.scalar = MagicMock(return_value=total if "sum" in stmt_str else len(items))
            return res_mock

        # Requêtes sur PaymentAttemptModel
        if "attempts" in stmt_str or "paymentattemptmodel" in stmt_str:
            items = list(self.store.attempts.values())
            res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda it=items: it))
            res_mock.scalar_one_or_none = MagicMock(return_value=items[-1] if items else None)
            res_mock.scalar = MagicMock(return_value=len(items))
            return res_mock

        # Requêtes sur PaymentModel
        if "payments" in stmt_str or "paymentmodel" in stmt_str:
            items = list(self.store.payments.values())
            res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda it=items: it))
            res_mock.scalar_one_or_none = MagicMock(return_value=items[-1] if items else None)
            res_mock.scalar = MagicMock(return_value=len(items))
            return res_mock

        res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda: []))
        res_mock.scalar = MagicMock(return_value=0)
        res_mock.scalar_one_or_none = MagicMock(return_value=None)
        return res_mock


class TestMelodiPaymentAdmin(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.store = InMemoryAdminPaymentStore()
        self.session = MockAdminAsyncSession(self.store)

        # Mock app & module
        self.app = MagicMock()
        session_cm = AsyncMock()
        session_cm.__aenter__.return_value = self.session
        session_cm.__aexit__.return_value = None
        self.app.db.get_session.return_value = session_cm

        self.module = MagicMock()
        self.module.app = self.app
        self.module.dirname = "melodi_payment"
        self.module.notify_event_listener = AsyncMock()
        self.module.execute_action = AsyncMock()
        self.module.execute_filter = AsyncMock(side_effect=lambda name, payload: payload)

        # Peuplement de données de test
        p1 = PaymentModel(
            id=1,
            payment_id="pay_adm_01",
            reference="PAY-2026-001",
            amount=Decimal("15000.0000"),
            currency="XAF",
            status=PaymentStatus.SUCCEEDED,
            method="example_momo",
            provider="melodi_example_payment",
            description="Abonnement mensuel",
            created_at=datetime.utcnow(),
        )
        p2 = PaymentModel(
            id=2,
            payment_id="pay_adm_02",
            reference="PAY-2026-002",
            amount=Decimal("50000.0000"),
            currency="XAF",
            status=PaymentStatus.PENDING,
            method="example_card",
            provider="melodi_example_payment",
            description="Achat matériel",
            created_at=datetime.utcnow() - timedelta(days=1),
        )
        p3 = PaymentModel(
            id=3,
            payment_id="pay_adm_03",
            reference="PAY-2026-003",
            amount=Decimal("25000.0000"),
            currency="EUR",
            status=PaymentStatus.PROCESSING,
            method="stripe_card",
            provider="melodi_stripe",
            description="Service consulting",
            created_at=datetime.utcnow(),
        )
        self.store.add(p1)
        self.store.add(p2)
        self.store.add(p3)

        # Tentative
        att1 = PaymentAttemptModel(
            id=1,
            attempt_id="att_adm_01",
            payment_id=1,
            method="example_momo",
            provider="melodi_example_payment",
            status=AttemptStatus.SUCCEEDED,
            provider_reference="EXT-TXN-123456",
            created_at=datetime.utcnow(),
        )
        att1.request_metadata = {"phone": "+237699000000"}
        att1.response_metadata = {"auth": "APPROVED"}
        self.store.add(att1)

        # Remboursement
        ref1 = RefundModel(
            id=1,
            refund_id="ref_adm_01",
            payment_id=1,
            amount=Decimal("5000.0000"),
            currency="XAF",
            status=RefundStatus.SUCCEEDED,
            provider_reference="EXT-REF-999",
            reason="Erreur facturation",
            created_at=datetime.utcnow(),
        )
        self.store.add(ref1)

    def tearDown(self):
        self.loop.close()

    def _create_mock_req_resp(self, query=None, path_params=None, method="GET", form=None):
        req = MagicMock()
        req.module = self.module
        req.query = query or {}
        req.path_params = path_params or {}
        req.method = method
        req.form = form or {}

        resp = MagicMock()
        resp.render_page = AsyncMock(return_value=("RENDERED_PAGE", 200))
        resp.redirect = MagicMock(side_effect=lambda url: ("REDIRECT", url))
        return req, resp

    def test_01_dashboard_stats_calculation(self):
        """Test du calcul exact et agrégé des statistiques du tableau de bord."""
        async def run_test():
            stats = await PaymentRepository.get_dashboard_stats(self.session)

            self.assertEqual(stats["total_count"], 3)
            self.assertEqual(stats["total_volume"], 90000.0)
            self.assertEqual(stats["succeeded_count"], 1)
            self.assertEqual(stats["succeeded_volume"], 15000.0)
            self.assertEqual(stats["pending_count"], 2) # 1 pending + 1 processing
            self.assertEqual(stats["total_refunded_volume"], 5000.0)
            self.assertEqual(len(stats["recent_days"]), 7)
            self.assertIn("XAF", stats["by_currency"])
            self.assertIn("EUR", stats["by_currency"])

        self.loop.run_until_complete(run_test())

    def test_02_admin_dashboard_view(self):
        """Test de la vue admin_dashboard."""
        async def run_test():
            req, resp = self._create_mock_req_resp()
            with patch.object(ProviderService, "get_registered_providers", new=AsyncMock(return_value=[{"provider_id": "test_p"}])):
                with patch.object(ProviderService, "get_available_methods", new=AsyncMock(return_value=[{"method_id": "test_m"}])):
                    res = await PaymentWebController.admin_dashboard(req, resp)
                    self.assertEqual(res[0], "RENDERED_PAGE")
                    resp.render_page.assert_called_once()

        self.loop.run_until_complete(run_test())

    def test_03_admin_payments_list_view(self):
        """Test de la liste des paiements avec filtres et pagination."""
        async def run_test():
            req, resp = self._create_mock_req_resp(query={"status": "succeeded", "q": "PAY-2026"})
            with patch.object(ProviderService, "get_registered_providers", new=AsyncMock(return_value=[])):
                with patch.object(ProviderService, "get_available_methods", new=AsyncMock(return_value=[])):
                    res = await PaymentWebController.admin_payments_list(req, resp)
                    self.assertEqual(res[0], "RENDERED_PAGE")
                    resp.render_page.assert_called_once()

        self.loop.run_until_complete(run_test())

    def test_04_admin_payment_detail_view(self):
        """Test de la fiche détaillée d'un paiement."""
        async def run_test():
            req, resp = self._create_mock_req_resp(query={"id": "pay_adm_01"})
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=self.store.payments[1])):
                with patch.object(ProviderService, "get_available_methods", new=AsyncMock(return_value=[])):
                    res = await PaymentWebController.admin_payment_detail(req, resp)
                    self.assertEqual(res[0], "RENDERED_PAGE")

        self.loop.run_until_complete(run_test())

    def test_05_admin_payment_detail_post_actions(self):
        """Test des actions POST (process, verify, cancel, refund) depuis la fiche paiement."""
        async def run_test():
            # 1. Action cancel
            req, resp = self._create_mock_req_resp(
                query={"id": "pay_adm_02"},
                method="POST",
                form={"action_type": "cancel", "reason": "Doublon client"}
            )
            with patch.object(PaymentService, "cancel_payment", new=AsyncMock()) as mock_cancel:
                await PaymentWebController.admin_payment_detail(req, resp)
                mock_cancel.assert_called_once()
                resp.redirect.assert_called_once()

            # 2. Action refund
            resp.redirect.reset_mock()
            req, resp = self._create_mock_req_resp(
                query={"id": "pay_adm_01"},
                method="POST",
                form={"action_type": "refund", "amount": "2000", "reason": "Geste commercial"}
            )
            with patch.object(RefundService, "process_refund", new=AsyncMock()) as mock_refund:
                await PaymentWebController.admin_payment_detail(req, resp)
                mock_refund.assert_called_once()
                resp.redirect.assert_called_once()

        self.loop.run_until_complete(run_test())

    def test_06_admin_attempts_view(self):
        """Test de la vue des tentatives (Payment Attempts)."""
        async def run_test():
            req, resp = self._create_mock_req_resp(query={"status": "succeeded"})
            with patch.object(ProviderService, "get_registered_providers", new=AsyncMock(return_value=[])):
                with patch.object(ProviderService, "get_available_methods", new=AsyncMock(return_value=[])):
                    res = await PaymentWebController.admin_attempts(req, resp)
                    self.assertEqual(res[0], "RENDERED_PAGE")

        self.loop.run_until_complete(run_test())

    def test_07_admin_refunds_view(self):
        """Test de la vue des remboursements."""
        async def run_test():
            req, resp = self._create_mock_req_resp()
            res = await PaymentWebController.admin_refunds(req, resp)
            self.assertEqual(res[0], "RENDERED_PAGE")

        self.loop.run_until_complete(run_test())

    def test_08_admin_methods_and_providers_views(self):
        """Test des vues méthodes et providers."""
        async def run_test():
            req, resp = self._create_mock_req_resp()
            with patch.object(ProviderService, "get_available_methods", new=AsyncMock(return_value=[{"name": "MoMo"}])):
                with patch.object(ProviderService, "get_registered_providers", new=AsyncMock(return_value=[{"name": "MTN"}])):
                    res_m = await PaymentWebController.admin_methods(req, resp)
                    self.assertEqual(res_m[0], "RENDERED_PAGE")

                    res_p = await PaymentWebController.admin_providers(req, resp)
                    self.assertEqual(res_p[0], "RENDERED_PAGE")

        self.loop.run_until_complete(run_test())

    def test_09_admin_webhooks_and_logs_views(self):
        """Test des vues webhooks et journaux d'audit."""
        async def run_test():
            req, resp = self._create_mock_req_resp()
            res_w = await PaymentWebController.admin_webhooks(req, resp)
            self.assertEqual(res_w[0], "RENDERED_PAGE")

            res_l = await PaymentWebController.admin_logs(req, resp)
            self.assertEqual(res_l[0], "RENDERED_PAGE")

        self.loop.run_until_complete(run_test())

    def test_10_admin_reconciliation_and_sync(self):
        """Test du rapprochement et de l'action de synchronisation en lot."""
        async def run_test():
            # 1. GET reconciliation view
            req, resp = self._create_mock_req_resp()
            res_rec = await PaymentWebController.admin_reconciliation(req, resp)
            self.assertEqual(res_rec[0], "RENDERED_PAGE")

            # 2. POST sync_single
            req_post, resp_post = self._create_mock_req_resp(
                method="POST",
                form={"action_type": "sync_single", "payment_id": "pay_adm_03"}
            )
            with patch.object(PaymentService, "verify_payment", new=AsyncMock(return_value={"status": "succeeded"})) as mock_verify:
                await PaymentWebController.admin_reconciliation(req_post, resp_post)
                mock_verify.assert_called_once()
                resp_post.redirect.assert_called_once()

        self.loop.run_until_complete(run_test())

    def test_11_admin_settings_view(self):
        """Test de la vue des paramètres du module."""
        async def run_test():
            req, resp = self._create_mock_req_resp()
            res_s = await PaymentWebController.admin_settings(req, resp)
            self.assertEqual(res_s[0], "RENDERED_PAGE")

        self.loop.run_until_complete(run_test())

    def test_12_strict_decoupling_check(self):
        """Vérifie qu'aucun import direct de modules tiers n'a été introduit."""
        payment_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "modules", "melodi_payment"))

        forbidden_patterns = [
            r"from\s+modules\.melodi_",
            r"import\s+modules\.melodi_",
            r"from\s+melodi_",
            r"import\s+melodi_",
        ]

        violations = []
        for root, _, files in os.walk(payment_dir):
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    with open(file_path, "r", encoding="utf-8") as f:
                        for idx, line in enumerate(f, 1):
                            if "from .." in line or "from ." in line:
                                continue
                            for pat in forbidden_patterns:
                                if re.search(pat, line):
                                    violations.append(f"{file_path}:{idx}: {line.strip()}")

        self.assertEqual(violations, [], f"Violations d'imports inter-modules détectées : {violations}")

    def test_13_module_instance_and_admin_routing_integration(self):
        """Vérifie l'export de l'instance module et l'enregistrement complet de toutes les routes admin."""
        from modules.melodi_payment.module import module as payment_mod, MelodiPaymentModule
        from core.module.application_module import ApplicationModule
        from core.application import Application

        self.assertIsInstance(payment_mod, MelodiPaymentModule)
        self.assertIsInstance(payment_mod, ApplicationModule)
        self.assertEqual(payment_mod.name, "melodi_payment")
        self.assertEqual(payment_mod.router_name, "melodi_payment")

        async def run_test():
            app = Application()
            app.module_manager.modules_on = ["melodi_payment"]
            for m in app.module_manager.list_modules_installs:
                await app.module_manager._load_module(m)
            app.module_manager.run_modules()

            # Vérifie que melodi_payment est bien dans les modules chargés
            self.assertIn("melodi_payment", app.module_manager.modules)

            # Vérifie que les routes d'administration matchent exactement
            routes_to_test = [
                ("/melodi_payment", "GET"),
                ("/melodi_payment/", "GET"),
                ("/melodi_payment/dashboard", "GET"),
                ("/melodi_payment/payments", "GET"),
                ("/melodi_payment/payments", "POST"),
                ("/melodi_payment/detail", "GET"),
                ("/melodi_payment/detail", "POST"),
                ("/melodi_payment/attempts", "GET"),
                ("/melodi_payment/refunds", "GET"),
                ("/melodi_payment/methods", "GET"),
                ("/melodi_payment/providers", "GET"),
                ("/melodi_payment/webhooks", "GET"),
                ("/melodi_payment/reconciliation", "GET"),
                ("/melodi_payment/logs", "GET"),
                ("/melodi_payment/settings", "GET"),
            ]

            for path, method in routes_to_test:
                controller, _, _, _, matched_module = app.admin_router.match(path, method)
                self.assertIsNotNone(controller, f"La route {method} {path} n'a pas été trouvée dans admin_router")
                self.assertEqual(matched_module.name, "melodi_payment")

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()

