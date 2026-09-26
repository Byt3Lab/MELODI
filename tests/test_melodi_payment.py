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
from modules.melodi_payment.services.payment_service import PaymentService
from modules.melodi_payment.services.provider_service import ProviderService
from modules.melodi_payment.services.refund_service import RefundService
from modules.melodi_payment.hooks.events import PaymentEventPublisher
from modules.melodi_payment.hooks.filters import PaymentFilters
from modules.melodi_example_payment.module import MelodiExamplePaymentModule


class InMemoryPaymentStore:
    """Stockage en mémoire simulant la base PostgreSQL pour les tests unitaires et d'intégration."""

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
            # Lier à la liste du payment en mémoire
            if obj.payment_id in self.payments:
                if not hasattr(self.payments[obj.payment_id], "attempts") or self.payments[obj.payment_id].attempts is None:
                    self.payments[obj.payment_id].attempts = []
                if obj not in self.payments[obj.payment_id].attempts:
                    self.payments[obj.payment_id].attempts.append(obj)
        elif isinstance(obj, RefundModel):
            self.refunds[obj.id] = obj
            if obj.payment_id in self.payments:
                if not hasattr(self.payments[obj.payment_id], "refunds") or self.payments[obj.payment_id].refunds is None:
                    self.payments[obj.payment_id].refunds = []
                if obj not in self.payments[obj.payment_id].refunds:
                    self.payments[obj.payment_id].refunds.append(obj)

    async def flush(self):
        pass

    async def commit(self):
        pass


class MockAsyncSession:
    """Mock de session asynchrone SQLAlchemy."""

    def __init__(self, store: InMemoryPaymentStore):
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

        # Requêtes sur PaymentModel
        if "payments" in stmt_str or "paymentmodel" in stmt_str:
            payments = list(self.store.payments.values())
            res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda: payments))
            res_mock.scalar = MagicMock(return_value=len(payments))
            res_mock.scalar_one_or_none = MagicMock(return_value=payments[-1] if payments else None)
            return res_mock

        # Requêtes sur RefundModel (ex: somme des remboursements)
        if "refunds" in stmt_str or "refundmodel" in stmt_str:
            refunds = list(self.store.refunds.values())
            total = sum(r.amount for r in refunds if r.status == RefundStatus.SUCCEEDED)
            res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda: refunds))
            res_mock.scalar = MagicMock(return_value=total)
            res_mock.scalar_one_or_none = MagicMock(return_value=refunds[-1] if refunds else None)
            return res_mock

        # Requêtes sur PaymentAttemptModel
        if "attempts" in stmt_str or "paymentattemptmodel" in stmt_str:
            attempts = list(self.store.attempts.values())
            res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda: attempts))
            res_mock.scalar_one_or_none = MagicMock(return_value=attempts[-1] if attempts else None)
            return res_mock

        res_mock.scalars = MagicMock(return_value=MagicMock(all=lambda: []))
        res_mock.scalar = MagicMock(return_value=0)
        res_mock.scalar_one_or_none = MagicMock(return_value=None)
        return res_mock


class TestMelodiPayment(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.store = InMemoryPaymentStore()
        self.session = MockAsyncSession(self.store)

        # Mock module melodi_payment
        self.module = MagicMock()
        self.module.dirname = "melodi_payment"
        self.module.notify_event_listener = AsyncMock()
        self.module.execute_action = AsyncMock()
        self.module.execute_filter = AsyncMock(side_effect=lambda name, payload: payload)

    def tearDown(self):
        self.loop.close()

    def test_01_create_payment_success(self):
        """Test création d'un paiement nominal en statut 'pending'."""
        async def run_test():
            with patch.object(PaymentRepository, "get_by_idempotency_key", new=AsyncMock(return_value=None)):
                res = await PaymentService.create_payment(
                    session=self.session,
                    amount="25000",
                    currency="XAF",
                    reference="PAY-TEST-001",
                    description="Facture test",
                    source_type="commerce.invoice",
                    source_id="101",
                    payer={"name": "Jean Dupont", "phone": "+237699000000"},
                    module_instance=self.module,
                )

                self.assertFalse(res["is_idempotent"])
                payment = res["payment"]
                self.assertEqual(payment["status"], "pending")
                self.assertEqual(payment["amount"], "25000.0000")
                self.assertEqual(payment["currency"], "XAF")
                self.assertEqual(payment["reference"], "PAY-TEST-001")
                self.assertEqual(payment["source_type"], "commerce.invoice")
                self.assertEqual(payment["source_id"], "101")
                self.assertIsNotNone(payment["payment_id"])

                # Vérification de l'émission de l'événement
                self.module.notify_event_listener.assert_called_with(
                    PaymentEventPublisher.EVENT_PAYMENT_CREATED,
                    payment
                )

        self.loop.run_until_complete(run_test())

    def test_02_create_payment_invalid_amount(self):
        """Test rejet des montants invalides ou négatifs."""
        async def run_test():
            # Montant <= 0
            with self.assertRaises(ValueError):
                await PaymentService.create_payment(
                    session=self.session,
                    amount="-500",
                    currency="XAF",
                    module_instance=self.module
                )

            with self.assertRaises(ValueError):
                await PaymentService.create_payment(
                    session=self.session,
                    amount="0",
                    currency="XAF",
                    module_instance=self.module
                )

            # Montant non numérique
            with self.assertRaises(ValueError):
                await PaymentService.create_payment(
                    session=self.session,
                    amount="abc",
                    currency="XAF",
                    module_instance=self.module
                )

        self.loop.run_until_complete(run_test())

    def test_03_idempotency_key(self):
        """Test de la déduplication par clé d'idempotence."""
        async def run_test():
            # Créer un premier paiement
            existing_payment = PaymentModel(
                payment_id="pay_existing_123",
                reference="PAY-EXISTING-123",
                idempotency_key="unique_key_42",
                amount=Decimal("5000.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            self.store.add(existing_payment)

            with patch.object(PaymentRepository, "get_by_idempotency_key", new=AsyncMock(return_value=existing_payment)):
                res = await PaymentService.create_payment(
                    session=self.session,
                    amount="5000",
                    currency="XAF",
                    idempotency_key="unique_key_42",
                    module_instance=self.module,
                )

                self.assertTrue(res["is_idempotent"])
                self.assertEqual(res["payment"]["payment_id"], "pay_existing_123")
                # Aucun nouvel enregistrement
                self.assertEqual(len(self.store.payments), 1)

        self.loop.run_until_complete(run_test())

    def test_04_process_payment_nominal_success(self):
        """Test du cycle de traitement complet : pending -> processing -> succeeded."""
        async def run_test():
            payment = PaymentModel(
                payment_id="pay_proc_001",
                reference="PAY-PROC-001",
                amount=Decimal("15000.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            self.store.add(payment)

            # Simulation de la résolution du provider et de la réponse
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=payment)):
                with patch.object(ProviderService, "resolve_provider_for_method", new=AsyncMock(return_value="melodi_example_payment")):
                    self.module.execute_action.return_value = {
                        "status": "succeeded",
                        "provider_reference": "EXT-TXN-998877",
                        "response_metadata": {"auth": "OK"}
                    }

                    res = await PaymentService.process_payment(
                        session=self.session,
                        payment_id="pay_proc_001",
                        method="example_momo",
                        module_instance=self.module,
                    )

                    self.assertEqual(res["status"], "succeeded")
                    self.assertEqual(payment.status, PaymentStatus.SUCCEEDED)
                    self.assertEqual(payment.method, "example_momo")
                    self.assertEqual(payment.provider, "melodi_example_payment")

                    # Vérifier l'appel à l'action inter-module sans import direct
                    self.module.execute_action.assert_called_once()
                    args = self.module.execute_action.call_args[0]
                    self.assertEqual(args[0], "melodi_example_payment")
                    self.assertEqual(args[1], "process_payment")

                    # Vérifier les événements émis
                    published_events = [c[0][0] for c in self.module.notify_event_listener.call_args_list]
                    self.assertIn(PaymentEventPublisher.EVENT_PAYMENT_PROCESSING, published_events)
                    self.assertIn(PaymentEventPublisher.EVENT_PAYMENT_SUCCEEDED, published_events)

        self.loop.run_until_complete(run_test())

    def test_05_process_payment_failure_flow(self):
        """Test de tentative échouée : pending -> processing -> failed."""
        async def run_test():
            payment = PaymentModel(
                payment_id="pay_proc_fail",
                reference="PAY-PROC-FAIL",
                amount=Decimal("999999.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            self.store.add(payment)

            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=payment)):
                with patch.object(ProviderService, "resolve_provider_for_method", new=AsyncMock(return_value="melodi_example_payment")):
                    self.module.execute_action.return_value = {
                        "status": "failed",
                        "error_code": "DECLINED",
                        "error_message": "Solde client insuffisant."
                    }

                    res = await PaymentService.process_payment(
                        session=self.session,
                        payment_id="pay_proc_fail",
                        method="example_momo",
                        module_instance=self.module,
                    )

                    self.assertEqual(res["status"], "failed")
                    self.assertEqual(payment.status, PaymentStatus.FAILED)

                    published_events = [c[0][0] for c in self.module.notify_event_listener.call_args_list]
                    self.assertIn(PaymentEventPublisher.EVENT_PAYMENT_FAILED, published_events)

        self.loop.run_until_complete(run_test())

    def test_06_multiple_payment_attempts_preserved(self):
        """Test que plusieurs tentatives successives sont bien conservées dans l'historique."""
        async def run_test():
            payment = PaymentModel(
                payment_id="pay_multi_att",
                reference="PAY-MULTI-ATT",
                amount=Decimal("10000.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            self.store.add(payment)

            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=payment)):
                with patch.object(ProviderService, "resolve_provider_for_method", new=AsyncMock(return_value="melodi_example_payment")):
                    # Tentative 1 : échec
                    self.module.execute_action.return_value = {"status": "failed", "error_message": "Timeout"}
                    await PaymentService.process_payment(self.session, "pay_multi_att", "momo_1", self.module)
                    self.assertEqual(payment.status, PaymentStatus.FAILED)

                    # Tentative 2 : succès
                    self.module.execute_action.return_value = {"status": "succeeded", "provider_reference": "TXN-2"}
                    await PaymentService.process_payment(self.session, "pay_multi_att", "momo_2", self.module)
                    self.assertEqual(payment.status, PaymentStatus.SUCCEEDED)

                    # Vérifier que les 2 tentatives sont conservées
                    self.assertEqual(len(self.store.attempts), 2)
                    attempts_list = list(self.store.attempts.values())
                    self.assertEqual(attempts_list[0].status, AttemptStatus.FAILED)
                    self.assertEqual(attempts_list[1].status, AttemptStatus.SUCCEEDED)

        self.loop.run_until_complete(run_test())

    def test_07_invalid_state_transitions(self):
        """Test du blocage des transitions illégales par la machine d'état."""
        async def run_test():
            # 1. Paiement réussi ne peut plus être relancé en process
            succeeded_payment = PaymentModel(
                payment_id="pay_succ_locked",
                reference="PAY-SUCC-LOCKED",
                amount=Decimal("10000.0000"),
                currency="XAF",
                status=PaymentStatus.SUCCEEDED,
            )
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=succeeded_payment)):
                with self.assertRaises(ValueError) as ctx:
                    await PaymentService.process_payment(self.session, "pay_succ_locked", "momo", self.module)
                self.assertIn("Action impossible", str(ctx.exception))

            # 2. Paiement réussi ne peut pas être annulé
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=succeeded_payment)):
                with self.assertRaises(ValueError) as ctx:
                    await PaymentService.cancel_payment(self.session, "pay_succ_locked", "motif", self.module)
                self.assertIn("Impossible d'annuler", str(ctx.exception))

            # 3. Paiement en attente ne peut pas être remboursé
            pending_payment = PaymentModel(
                payment_id="pay_pending_cant_refund",
                reference="PAY-PENDING-REF",
                amount=Decimal("10000.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=pending_payment)):
                with self.assertRaises(ValueError) as ctx:
                    await RefundService.process_refund(self.session, "pay_pending_cant_refund", 5000, "motif", self.module)
                self.assertIn("Remboursement impossible", str(ctx.exception))

        self.loop.run_until_complete(run_test())

    def test_08_cancel_payment_success(self):
        """Test de l'annulation d'un paiement en attente."""
        async def run_test():
            payment = PaymentModel(
                payment_id="pay_to_cancel",
                reference="PAY-CANCEL",
                amount=Decimal("5000.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=payment)):
                res = await PaymentService.cancel_payment(
                    session=self.session,
                    payment_id="pay_to_cancel",
                    reason="Client a changé d'avis",
                    module_instance=self.module,
                )
                self.assertEqual(res["status"], "success")
                self.assertEqual(payment.status, PaymentStatus.CANCELLED)

                published_events = [c[0][0] for c in self.module.notify_event_listener.call_args_list]
                self.assertIn(PaymentEventPublisher.EVENT_PAYMENT_CANCELLED, published_events)

        self.loop.run_until_complete(run_test())

    def test_09_full_and_partial_refunds(self):
        """Test complet de remboursement : partiel, cumulatif et total."""
        async def run_test():
            payment = PaymentModel(
                id=1,
                payment_id="pay_refund_100k",
                reference="PAY-REFUND-100K",
                amount=Decimal("100000.0000"),
                currency="XAF",
                status=PaymentStatus.SUCCEEDED,
                provider="melodi_example_payment",
            )
            self.store.add(payment)

            self.module.execute_action.return_value = {"status": "succeeded", "provider_reference": "REF-EXT"}

            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=payment)):
                # Étape 1 : Remboursement partiel #1 (30 000 XAF)
                with patch.object(RefundRepository, "get_total_refunded", new=AsyncMock(return_value=Decimal("0.0000"))):
                    res1 = await RefundService.process_refund(
                        session=self.session,
                        payment_id="pay_refund_100k",
                        amount=Decimal("30000"),
                        reason="Retour article 1",
                        module_instance=self.module,
                    )
                    self.assertEqual(res1["payment_status"], "partially_refunded")
                    self.assertEqual(payment.status, PaymentStatus.PARTIALLY_REFUNDED)

                # Étape 2 : Remboursement partiel #2 (20 000 XAF)
                with patch.object(RefundRepository, "get_total_refunded", new=AsyncMock(return_value=Decimal("30000.0000"))):
                    res2 = await RefundService.process_refund(
                        session=self.session,
                        payment_id="pay_refund_100k",
                        amount=Decimal("20000"),
                        reason="Retour article 2",
                        module_instance=self.module,
                    )
                    self.assertEqual(res2["payment_status"], "partially_refunded")
                    self.assertEqual(payment.status, PaymentStatus.PARTIALLY_REFUNDED)

                # Étape 3 : Tentative de dépassement (60 000 XAF alors qu'il ne reste que 50 000 XAF)
                with patch.object(RefundRepository, "get_total_refunded", new=AsyncMock(return_value=Decimal("50000.0000"))):
                    with self.assertRaises(ValueError) as ctx:
                        await RefundService.process_refund(
                            session=self.session,
                            payment_id="pay_refund_100k",
                            amount=Decimal("60000"),
                            reason="Tentative dépassement",
                            module_instance=self.module,
                        )
                    self.assertIn("Montant de remboursement trop élevé", str(ctx.exception))

                # Étape 4 : Solde final restant (50 000 XAF) -> Devient 'refunded'
                with patch.object(RefundRepository, "get_total_refunded", new=AsyncMock(return_value=Decimal("50000.0000"))):
                    res3 = await RefundService.process_refund(
                        session=self.session,
                        payment_id="pay_refund_100k",
                        amount=Decimal("50000"),
                        reason="Solde du remboursement",
                        module_instance=self.module,
                    )
                    self.assertEqual(res3["payment_status"], "refunded")
                    self.assertEqual(payment.status, PaymentStatus.REFUNDED)

                published_events = [c[0][0] for c in self.module.notify_event_listener.call_args_list]
                self.assertIn(PaymentEventPublisher.EVENT_PARTIALLY_REFUNDED, published_events)
                self.assertIn(PaymentEventPublisher.EVENT_REFUNDED, published_events)

        self.loop.run_until_complete(run_test())

    def test_10_provider_discovery_and_methods_filtering(self):
        """Test de la découverte dynamique des providers et du filtrage des méthodes via les filtres."""
        async def run_test():
            example_provider = MelodiExamplePaymentModule(name="melodi_example_payment", router_name="example_router")

            # Simulation du filtre 'payment.providers'
            providers = await example_provider.on_register_providers([])
            self.assertEqual(len(providers), 1)
            self.assertEqual(providers[0]["provider_id"], "example_provider")

            # Simulation du filtre 'payment.methods' avec contexte XAF
            methods_payload = await example_provider.on_register_methods({
                "context": {"currency": "XAF", "amount": 10000},
                "methods": []
            })
            methods = methods_payload["methods"]
            self.assertEqual(len(methods), 2)
            method_ids = [m["method_id"] for m in methods]
            self.assertIn("example_momo", method_ids)
            self.assertIn("example_card", method_ids)

            # Simulation de la résolution
            resolve_payload = await example_provider.on_resolve_provider({
                "method": "example_momo",
                "provider": None
            })
            self.assertEqual(resolve_payload["provider"], "melodi_example_payment")

        self.loop.run_until_complete(run_test())

    def test_11_isolation_without_provider(self):
        """Vérifie que melodi_payment gère proprement l'absence de provider sans planter."""
        async def run_test():
            payment = PaymentModel(
                payment_id="pay_no_provider",
                reference="PAY-NO-PROV",
                amount=Decimal("5000.0000"),
                currency="XAF",
                status=PaymentStatus.PENDING,
            )
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=payment)):
                with patch.object(ProviderService, "resolve_provider_for_method", new=AsyncMock(return_value=None)):
                    with self.assertRaises(ValueError) as ctx:
                        await PaymentService.process_payment(
                            session=self.session,
                            payment_id="pay_no_provider",
                            method="unknown_method_xyz",
                            module_instance=self.module
                        )
                    self.assertIn("Aucun fournisseur actif", str(ctx.exception))

        self.loop.run_until_complete(run_test())

    def test_12_strict_architectural_decoupling(self):
        """Vérifie l'absence absolue d'importations directes de modules tiers dans melodi_payment."""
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
                            # On ignore les imports relatifs à l'intérieur du module melodi_payment
                            if "from .." in line or "from ." in line:
                                continue
                            for pat in forbidden_patterns:
                                if re.search(pat, line):
                                    violations.append(f"{file_path}:{idx}: {line.strip()}")

        self.assertEqual(violations, [], f"Violations d'imports inter-modules détectées : {violations}")

    def test_13_public_actions(self):
        """Test des actions publiques enregistrées par PaymentActions."""
        async def run_test():
            from modules.melodi_payment.hooks.actions import PaymentActions
            app_mock = MagicMock()
            session_cm = AsyncMock()
            session_cm.__aenter__.return_value = self.session
            session_cm.__aexit__.return_value = None
            app_mock.db.get_session.return_value = session_cm
            self.module.app = app_mock

            actions_handler = PaymentActions(self.module)
            actions_handler.register_all()

            # 1. Action payment.create
            with patch.object(PaymentRepository, "get_by_idempotency_key", new=AsyncMock(return_value=None)):
                res_create = await actions_handler.action_create_payment({
                    "amount": "50000",
                    "currency": "XAF",
                    "description": "Via action",
                })
                self.assertIn("payment", res_create)
                created_p = res_create["payment"]
                p_id = created_p["payment_id"]

            # 2. Action payment.get
            with patch.object(PaymentRepository, "get_by_payment_id", new=AsyncMock(return_value=self.store.payments[1])):
                res_get = await actions_handler.action_get_payment({"payment_id": p_id})
                self.assertEqual(res_get["payment_id"], p_id)

            # 3. Action payment.get_methods
            res_methods = await actions_handler.action_get_methods({"currency": "XAF"})
            self.assertIn("methods", res_methods)

            # 4. Action payment.list_providers
            res_prov = await actions_handler.action_list_providers({})
            self.assertIn("providers", res_prov)

        self.loop.run_until_complete(run_test())

    def test_14_api_controller(self):
        """Test du contrôleur API REST PaymentAPIController."""
        async def run_test():
            from modules.melodi_payment.controllers.api import PaymentAPIController

            app_mock = MagicMock()
            session_cm = AsyncMock()
            session_cm.__aenter__.return_value = self.session
            session_cm.__aexit__.return_value = None
            app_mock.db.get_session.return_value = session_cm
            self.module.app = app_mock

            req = MagicMock()
            req.module = self.module
            req.json = {
                "amount": "12000",
                "currency": "XAF",
                "description": "API Test",
            }
            req.query = {}
            req.path_params = {}

            resp = MagicMock()
            resp.render_json.side_effect = lambda data, status_code=200: (data, status_code)

            # POST /payments
            with patch.object(PaymentRepository, "get_by_idempotency_key", new=AsyncMock(return_value=None)):
                data, code = await PaymentAPIController.create_payment(req, resp)
                self.assertEqual(data["status"], "success")
                self.assertEqual(code, 201)

            # GET /methods
            req.query = {"currency": "XAF"}
            data_m = await PaymentAPIController.get_methods(req, resp)
            self.assertIsNotNone(data_m)

            # GET /providers
            data_p = await PaymentAPIController.list_providers(req, resp)
            self.assertIsNotNone(data_p)

        self.loop.run_until_complete(run_test())

    def test_15_payment_model_to_dict_and_props(self):
        """Test des propriétés JSON et sérialisations de PaymentModel, Attempt et Refund."""
        p = PaymentModel(
            id=10,
            payment_id="pay_test_props",
            reference="REF-PROP-1",
            amount=Decimal("1234.5600"),
            currency="EUR",
            status=PaymentStatus.PENDING,
        )
        p.payer = {"email": "test@example.com"}
        p.metadata_dict = {"order_id": 999}

        d = p.to_dict()
        self.assertEqual(d["amount"], "1234.5600")
        self.assertEqual(d["payer"]["email"], "test@example.com")
        self.assertEqual(d["metadata"]["order_id"], 999)

        # Attempt
        att = PaymentAttemptModel(
            id=1,
            attempt_id="att_test_1",
            payment_id=10,
            method="card",
            provider="test_prov",
            status=AttemptStatus.SUCCEEDED
        )
        att.request_metadata = {"client": "web"}
        self.assertEqual(att.to_dict()["request_metadata"]["client"], "web")

        # Refund
        ref = RefundModel(
            id=1,
            refund_id="ref_test_1",
            payment_id=10,
            amount=Decimal("200.0000"),
            currency="EUR",
            status=RefundStatus.SUCCEEDED
        )
        ref.metadata_dict = {"reason_code": "RET"}
        self.assertEqual(ref.to_dict()["metadata"]["reason_code"], "RET")


if __name__ == "__main__":
    unittest.main()
