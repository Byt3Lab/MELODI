import os
import sys
import unittest
from decimal import Decimal
from unittest.mock import MagicMock, AsyncMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from modules.melodi_payment.services.payment_service_registry import (
    PaymentServiceRegistry,
    PaymentServiceDescriptor,
    resolve_payment_icon,
    validate_payment_provider,
)
from modules.melodi_payment.services.provider_service import ProviderService
from modules.melodi_payment.services.payment_service import PaymentService
from modules.melodi_payment.models.payment import PaymentModel, PaymentStatus
from modules.melodi_payment.hooks.actions import PaymentActions
from modules.melodi_payment.controllers.web import PaymentWebController


class DummyValidBackend:
    async def process_payment(self, payload):
        return {"status": "succeeded"}

    async def verify_payment(self, payload):
        return {"status": "succeeded"}


class DummyInvalidBackend:
    async def only_one_method(self):
        pass


class TestMultiPaymentService(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        PaymentServiceRegistry._instance = None
        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        self.mock_module = MagicMock()
        self.mock_module.app = self.mock_app
        self.mock_module.execute_filter = AsyncMock(side_effect=lambda name, val: val)
        self.mock_module.execute_action = AsyncMock(return_value={})

    def test_icon_resolution(self):
        # 1. Nom d'icône système
        sys_url = resolve_payment_icon("credit_card")
        self.assertEqual(sys_url, "/static_base_icons?name=credit_card")

        # 2. Chemin relatif /static
        local_url = resolve_payment_icon("/static/custom_pay/icon.svg")
        self.assertEqual(local_url, "/static/custom_pay/icon.svg")

        # 3. URL externe
        remote_url = resolve_payment_icon("https://cdn.example.com/logo.svg")
        self.assertEqual(remote_url, "https://cdn.example.com/logo.svg")

        # 4. Fallback si None ou vide
        empty_url = resolve_payment_icon(None)
        self.assertIn("/static_base_icons?name=payments", empty_url)

    def test_backend_validation(self):
        # 1. Backend valide
        is_val, missing = validate_payment_provider(DummyValidBackend())
        self.assertTrue(is_val)
        self.assertEqual(len(missing), 0)

        # 2. Backend invalide
        is_val, missing = validate_payment_provider(DummyInvalidBackend())
        self.assertFalse(is_val)
        self.assertIn("process_payment", missing)
        self.assertIn("verify_payment", missing)

        # 3. None
        is_val, missing = validate_payment_provider(None)
        self.assertFalse(is_val)

    async def test_payment_service_registry_registration_and_activation(self):
        registry = PaymentServiceRegistry(self.mock_app)

        # Enregistrement via descripteur
        registry.register_service(PaymentServiceDescriptor(
            id="stripe",
            name="Stripe Payments",
            description="Cartes bancaires internationales",
            icon="credit_card",
            config_url="/admin/melodi_stripe/settings",
            module="melodi_stripe",
            supported_currencies=["EUR", "USD"]
        ))

        # Enregistrement via dictionnaire (format dynamique hook)
        registry.register_service({
            "id": "mtn_momo",
            "name": "MTN Mobile Money",
            "description": "Paiement direct par téléphone en Afrique Centrale",
            "icon": "phone_android",
            "config_url": "/admin/melodi_mtn/settings",
            "module": "melodi_mtn",
            "supported_currencies": ["XAF"],
            "supported_methods": ["mtn_momo"]
        })

        # Vérification des services enregistrés
        services = registry.list_services()
        self.assertEqual(len(services), 2)
        s_ids = [s.id for s in services]
        self.assertIn("stripe", s_ids)
        self.assertIn("mtn_momo", s_ids)

        # Mock repository pour tester persistance activation
        mock_repo = MagicMock()
        mock_repo.get_setting = AsyncMock()
        mock_repo.set_setting = AsyncMock()

        def get_setting_mock(key, default=None):
            if key == "active_payment_services":
                return '["mtn_momo"]'
            if key == "default_payment_provider":
                return "mtn_momo"
            return default
        mock_repo.get_setting.side_effect = get_setting_mock

        active_ids = await registry.get_active_service_ids(mock_repo)
        self.assertEqual(active_ids, ["mtn_momo"])

        default_id = await registry.get_default_service_id(mock_repo)
        self.assertEqual(default_id, "mtn_momo")

        enriched = await registry.list_services_enriched(mock_repo)
        mtn_desc = next(s for s in enriched if s.id == "mtn_momo")
        self.assertTrue(mtn_desc.enabled)
        self.assertTrue(mtn_desc.is_default)
        self.assertEqual(mtn_desc.resolved_icon, "/static_base_icons?name=phone_android")

        stripe_desc = next(s for s in enriched if s.id == "stripe")
        self.assertFalse(stripe_desc.enabled)
        self.assertFalse(stripe_desc.is_default)

        # Test toggle_service
        await registry.toggle_service(mock_repo, "stripe")
        mock_repo.set_setting.assert_any_call("active_payment_services", '["mtn_momo", "stripe"]')

        # Test unregister_service
        self.assertTrue(registry.unregister_service("stripe"))
        self.assertIsNone(registry.get_service("stripe"))
        self.assertEqual(len(registry.list_services()), 1)

    async def test_action_hooks_register_and_unregister(self):
        actions = PaymentActions(self.mock_module)

        # 1. Enregistrement via l'action payment.register_service
        reg_res = await actions.action_register_service({
            "id": "orange_money",
            "name": "Orange Money",
            "description": "Portefeuille Orange Money",
            "icon": "phone_iphone",
            "config_url": "/admin/melodi_orange/settings",
            "module": "melodi_orange",
            "supported_currencies": ["XAF"],
            "capabilities": ["pay", "verify", "refund"]
        })

        self.assertTrue(reg_res.get("success"))
        registry = PaymentServiceRegistry.get_instance(self.mock_app)
        desc = registry.get_service("orange_money")
        self.assertIsNotNone(desc)
        self.assertEqual(desc.name, "Orange Money")

        # 2. Rejet si ID manquant
        bad_res = await actions.action_register_service({"name": "No ID Gateway"})
        self.assertFalse(bad_res.get("success"))

        # 3. Liste des services
        list_res = await actions.action_list_services()
        self.assertTrue(list_res.get("success"))
        self.assertTrue(any(s["id"] == "orange_money" for s in list_res["services"]))

        # 4. Désenregistrement
        unreg_res = await actions.action_unregister_service({"id": "orange_money"})
        self.assertTrue(unreg_res.get("success"))
        self.assertIsNone(registry.get_service("orange_money"))

    async def test_get_available_methods_filters_inactive_providers(self):
        registry = PaymentServiceRegistry.get_instance(self.mock_app)

        registry.register_service({
            "id": "active_prov",
            "name": "Passerelle Active",
            "module": "mod_active",
            "supported_currencies": ["XAF"],
            "supported_methods": [{
                "method_id": "active_momo",
                "name": "MoMo Actif",
                "provider": "active_prov",
                "supported_currencies": ["XAF"]
            }]
        })

        registry.register_service({
            "id": "disabled_prov",
            "name": "Passerelle Désactivée",
            "module": "mod_disabled",
            "supported_currencies": ["XAF"],
            "supported_methods": [{
                "method_id": "disabled_card",
                "name": "Carte Désactivée",
                "provider": "disabled_prov",
                "supported_currencies": ["XAF"]
            }]
        })

        # Mock repo où seul 'active_prov' est activé
        mock_repo = MagicMock()
        mock_repo.get_setting = AsyncMock(return_value='["active_prov"]')

        with patch.object(ProviderService, "_get_setting_repo", return_value=mock_repo):
            # 1. only_active=True (comportement par défaut client / facturation)
            active_methods = await ProviderService.get_available_methods(self.mock_module, only_active=True)
            method_ids = [m["method_id"] for m in active_methods]
            self.assertIn("active_momo", method_ids)
            self.assertNotIn("disabled_card", method_ids)

            # 2. only_active=False (comportement vue administration)
            all_methods = await ProviderService.get_available_methods(self.mock_module, only_active=False)
            all_ids = [m["method_id"] for m in all_methods]
            self.assertIn("active_momo", all_ids)
            self.assertIn("disabled_card", all_ids)

            # Vérification du drapeau is_active
            active_item = next(m for m in all_methods if m["method_id"] == "active_momo")
            disabled_item = next(m for m in all_methods if m["method_id"] == "disabled_card")
            self.assertTrue(active_item["is_active"])
            self.assertFalse(disabled_item["is_active"])

    async def test_process_payment_rejects_disabled_provider(self):
        registry = PaymentServiceRegistry.get_instance(self.mock_app)

        registry.register_service({
            "id": "disabled_gateway",
            "name": "Passerelle Désactivée",
            "module": "melodi_disabled",
            "supported_currencies": ["EUR"],
            "supported_methods": [{"method_id": "disabled_pay", "provider": "disabled_gateway"}]
        })

        # Mock repo où 'disabled_gateway' n'est PAS dans les services actifs
        mock_repo = MagicMock()
        mock_repo.get_setting = AsyncMock(return_value='["other_gateway"]')

        mock_payment = PaymentModel(
            id=1,
            payment_id="PAY-TEST-001",
            amount=Decimal("50.00"),
            currency="EUR",
            status=PaymentStatus.PENDING,
            reference="REF-001"
        )

        mock_session = AsyncMock()
        with patch.object(ProviderService, "_get_setting_repo", return_value=mock_repo), \
             patch("modules.melodi_payment.repositories.payment_repository.PaymentRepository.get_by_payment_id", return_value=mock_payment):

            # Résolution de méthode pointant vers 'disabled_gateway'
            with patch.object(ProviderService, "resolve_provider_for_method", side_effect=[
                "disabled_gateway",  # require_active=False -> trouve le provider
                None                 # require_active=True -> renvoie None car inactif
            ]):
                with self.assertRaises(ValueError) as ctx:
                    await PaymentService.process_payment(
                        session=mock_session,
                        payment_id="PAY-TEST-001",
                        method="disabled_pay",
                        module_instance=self.mock_module
                    )

                self.assertIn("désactivé", str(ctx.exception))
                self.assertIn("disabled_gateway", str(ctx.exception))

    async def test_admin_providers_web_controller(self):
        registry = PaymentServiceRegistry.get_instance(self.mock_app)
        registry.register_service({
            "id": "prov1",
            "name": "Provider 1",
            "module": "mod1"
        })
        registry.register_service({
            "id": "prov2",
            "name": "Provider 2",
            "module": "mod2"
        })

        mock_repo = MagicMock()
        mock_repo.get_setting = AsyncMock(return_value='["prov1"]')
        mock_repo.set_setting = AsyncMock()

        # 1. Test POST pour enregistrer la sélection active et défaut
        req = MagicMock()
        req.module = self.mock_module
        req.method = "POST"
        req.form = {
            "active_services": ["prov1", "prov2"],
            "default_service": "prov2"
        }
        req.query = {}
        res = MagicMock()
        res.render_page = AsyncMock(return_value="rendered")

        with patch.object(ProviderService, "_get_setting_repo", return_value=mock_repo):
            await PaymentWebController.admin_providers(req, res)
            mock_repo.set_setting.assert_any_call("active_payment_services", '["prov1", "prov2"]')
            mock_repo.set_setting.assert_any_call("default_payment_provider", "prov2")

        # 2. Test toggle
        req_toggle = MagicMock()
        req_toggle.module = self.mock_module
        req_toggle.form = {"service_id": "prov1"}
        req_toggle.query = {}
        res_toggle = MagicMock()
        res_toggle.redirect = MagicMock(return_value="redirected")

        with patch.object(ProviderService, "_get_setting_repo", return_value=mock_repo):
            await PaymentWebController.admin_providers_toggle(req_toggle, res_toggle)
            res_toggle.redirect.assert_called_once_with("/admin/melodi_payment/providers")

        # 3. Test set_default
        req_def = MagicMock()
        req_def.module = self.mock_module
        req_def.form = {"service_id": "prov1"}
        req_def.query = {}
        res_def = MagicMock()
        res_def.redirect = MagicMock(return_value="redirected")

        with patch.object(ProviderService, "_get_setting_repo", return_value=mock_repo):
            await PaymentWebController.admin_providers_set_default(req_def, res_def)
            res_def.redirect.assert_called_once_with("/admin/melodi_payment/providers")


if __name__ == "__main__":
    unittest.main()
