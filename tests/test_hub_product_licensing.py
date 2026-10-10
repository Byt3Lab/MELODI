import unittest
import asyncio
import time
import json
from unittest.mock import AsyncMock, MagicMock
from modules.melodi_hub.models.models import (
    HubModuleModel,
    HubLicenseOrderModel,
    HubLicenseModuleSubscriptionModel,
)
from modules.melodi_hub.controllers.api import HubJwtManager
from base.services.hub_client_service import HubClientService


class TestHubProductLicensing(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_module_model_product_fields(self):
        mod = HubModuleModel(
            module_id="mod-100",
            name="Comptabilité Avancée",
            slug="melodi_accounting",
            product_id="prod-42",
            price=25000.0,
        )
        self.assertEqual(mod.product_id, "prod-42")
        self.assertEqual(mod.price, 25000.0)

    def test_module_subscription_model(self):
        sub = HubLicenseModuleSubscriptionModel(
            subscription_id="sub-1",
            license_id="lic-abc-123",
            module_id="mod-100",
            module_slug="melodi_accounting",
            status="active"
        )
        self.assertEqual(sub.subscription_id, "sub-1")
        self.assertEqual(sub.license_id, "lic-abc-123")
        self.assertEqual(sub.module_slug, "melodi_accounting")
        self.assertEqual(sub.status, "active")

    def test_license_order_model_module_subscription(self):
        order = HubLicenseOrderModel(
            order_id="ord-555",
            user_id="usr-1",
            order_type="module_subscription",
            module_id="mod-100",
            module_slug="melodi_accounting",
            amount=25000.0,
            payment_status="pending"
        )
        self.assertEqual(order.order_type, "module_subscription")
        self.assertEqual(order.module_slug, "melodi_accounting")

    def test_offline_jwt_token_generation_and_verification(self):
        async def run_test():
            mock_app = MagicMock()
            # Mock get_setting for JWT secret
            with unittest.mock.patch("base.repositories.setting_repository.SettingRepository") as mock_repo_cls:
                mock_repo = MagicMock()
                mock_repo.get_setting = AsyncMock(return_value="test_secret_for_jwt_signing_1234")
                mock_repo_cls.return_value = mock_repo

                instance_uuid = "inst-uuid-9999"
                license_key = "MELODI-TEST-KEY-001"
                modules = ["base", "melodi_accounting", "melodi_crm"]

                token, exp = await HubJwtManager.generate_offline_license_token(
                    app=mock_app,
                    instance_uuid=instance_uuid,
                    license_key=license_key,
                    license_id="lic-1",
                    client_name="Test Enterprise",
                    authorized_modules=modules,
                    expires_in_seconds=365 * 86400
                )

                self.assertIsInstance(token, str)
                self.assertEqual(len(token.split(".")), 3)

                # Verify token
                valid, payload = await HubJwtManager.verify_offline_license_token(mock_app, token, instance_uuid)
                self.assertTrue(valid)
                self.assertEqual(payload.get("instance_uuid"), instance_uuid)
                self.assertEqual(payload.get("license_key"), license_key)
                self.assertListEqual(payload.get("modules"), modules)

                # Verify mismatching instance uuid fails
                wrong_valid, wrong_err = await HubJwtManager.verify_offline_license_token(mock_app, token, "other-uuid")
                self.assertFalse(wrong_valid)

        self.loop.run_until_complete(run_test())

    def test_offline_jwt_token_expiration(self):
        async def run_test():
            mock_app = MagicMock()
            with unittest.mock.patch("base.repositories.setting_repository.SettingRepository") as mock_repo_cls:
                mock_repo = MagicMock()
                mock_repo.get_setting = AsyncMock(return_value="test_secret_for_jwt_signing_1234")
                mock_repo_cls.return_value = mock_repo

                token, exp = await HubJwtManager.generate_offline_license_token(
                    app=mock_app,
                    instance_uuid="uuid-1",
                    license_key="KEY-1",
                    license_id="lic-1",
                    client_name="Test Corp",
                    authorized_modules=["base"],
                    expires_in_seconds=-10  # expired
                )

                valid, err = await HubJwtManager.verify_offline_license_token(mock_app, token)
                self.assertFalse(valid, "Expired token should not verify successfully")

        self.loop.run_until_complete(run_test())

    def test_client_service_offline_authorization(self):
        async def run_test():
            mock_app = MagicMock()
            mock_module = MagicMock()
            mock_module.app = mock_app
            service = HubClientService(mock_module)

            with unittest.mock.patch("base.repositories.setting_repository.SettingRepository") as mock_repo_cls:
                mock_repo = MagicMock()
                mock_repo.get_setting = AsyncMock(return_value="mock_jwt_secret_key_999")
                mock_repo_cls.return_value = mock_repo

                token, exp = await HubJwtManager.generate_offline_license_token(
                    app=mock_app,
                    instance_uuid="inst-777",
                    license_key="MELODI-LIC-777",
                    license_id="lic-777",
                    client_name="My Company",
                    authorized_modules=["base", "melodi_product", "melodi_treasury"],
                    expires_in_seconds=30 * 86400
                )

            stored_settings = {
                "license_private_token": token,
                "license_token_expires_at": str(exp),
                "license_authorized_modules": json.dumps(["base", "melodi_product", "melodi_treasury"]),
                "license_key": "MELODI-LIC-777",
                "license_status": "active"
            }

            async def mock_get_setting(key, default=None):
                return stored_settings.get(key, default)

            # Patch SettingRepository in HubClientService
            with unittest.mock.patch("base.services.hub_client_service.SettingRepository") as mock_client_repo_cls:
                mock_client_repo = MagicMock()
                mock_client_repo.get_setting = AsyncMock(side_effect=mock_get_setting)
                mock_client_repo_cls.return_value = mock_client_repo

                # Check offline license status locally without HTTP call
                offline_status = await service.get_offline_license_status()
                self.assertTrue(offline_status["is_valid"])
                self.assertIn("melodi_product", offline_status["authorized_modules"])
                self.assertIn("melodi_treasury", offline_status["authorized_modules"])

                # Check module authorization
                self.assertTrue(await service.is_module_authorized("base"))
                self.assertTrue(await service.is_module_authorized("core"))
                self.assertTrue(await service.is_module_authorized("melodi_treasury"))
                self.assertFalse(await service.is_module_authorized("unsubscribed_module"))

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
