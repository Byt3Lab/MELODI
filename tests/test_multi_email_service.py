import os
import sys
import unittest
from unittest.mock import MagicMock, AsyncMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from base.services.email_service_registry import (
    EmailServiceRegistry,
    EmailServiceDescriptor,
    resolve_email_icon,
    validate_email_provider,
)
from core.mail.provider import MailProvider
from core.mail.message import MailMessage
from core.mail.service import MailService


class DummyValidProvider(MailProvider):
    async def connect(self) -> None:
        pass

    async def disconnect(self) -> None:
        pass

    async def send(self, message: MailMessage) -> None:
        pass

    async def send_many(self, messages: list[MailMessage]) -> None:
        pass

    async def verify_connection(self) -> bool:
        return True


class DummyInvalidProvider:
    async def send(self, message):
        pass


class TestMultiEmailService(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        EmailServiceRegistry._instance = None
        self.mock_app = MagicMock()
        self.mock_app.config = {
            'DEFAULT_EMAIL_BACKEND': 'smtp',
            'EMAIL_MODE': 'smtp',
        }

    def test_icon_resolution(self):
        self.assertEqual(resolve_email_icon("email"), "/static_base_icons?name=email")
        self.assertEqual(resolve_email_icon("/static/icons/my_icon.svg"), "/static/icons/my_icon.svg")
        self.assertEqual(resolve_email_icon("https://cdn.example.com/logo.png"), "https://cdn.example.com/logo.png")
        self.assertIn("/static_base_icons?name=email", resolve_email_icon(None))

    def test_provider_validation(self):
        valid, missing = validate_email_provider(DummyValidProvider())
        self.assertTrue(valid)
        self.assertEqual(len(missing), 0)

        invalid, missing_inv = validate_email_provider(DummyInvalidProvider())
        self.assertFalse(invalid)
        self.assertIn("connect", missing_inv)
        self.assertIn("disconnect", missing_inv)

    async def test_email_service_registry_registration_and_activation(self):
        registry = EmailServiceRegistry(self.mock_app)

        registry.register_service(EmailServiceDescriptor(
            id='smtp',
            name='Serveurs SMTP Multi-comptes',
            description='Envoi SMTP avec quotas',
            icon='email',
            config_url='/admin/base/settings/smtp',
            module='base'
        ))

        registry.register_service({
            'id': 'ses',
            'name': 'Amazon SES',
            'description': 'Envoi cloud SES',
            'icon': 'cloud',
            'config_url': '/admin/base/settings/email/ses',
            'module': 'base'
        })

        all_services = registry.list_services()
        self.assertEqual(len(all_services), 2)
        service_ids = [s.id for s in all_services]
        self.assertIn('smtp', service_ids)
        self.assertIn('ses', service_ids)

        # Mock repository for active & default
        mock_repo = MagicMock()
        mock_repo.get_setting = AsyncMock()
        def get_setting_mock(key):
            if key == 'active_email_services':
                return '["smtp", "ses"]'
            if key == 'default_email_backend':
                return 'ses'
            return None
        mock_repo.get_setting.side_effect = get_setting_mock

        active_ids = await registry.get_active_service_ids(mock_repo)
        self.assertEqual(active_ids, ['smtp', 'ses'])

        default_id = await registry.get_default_service_id(mock_repo)
        self.assertEqual(default_id, 'ses')

        enriched = await registry.list_services_enriched(mock_repo)
        ses_desc = next(s for s in enriched if s.id == 'ses')
        self.assertTrue(ses_desc.enabled)
        self.assertTrue(ses_desc.is_default)

        smtp_desc = next(s for s in enriched if s.id == 'smtp')
        self.assertTrue(smtp_desc.enabled)
        self.assertFalse(smtp_desc.is_default)

    async def test_mail_service_facade_routing(self):
        registry = EmailServiceRegistry.get_instance(self.mock_app)
        dummy_p1 = DummyValidProvider()
        dummy_p2 = DummyValidProvider()
        dummy_p1.send = AsyncMock()
        dummy_p2.send = AsyncMock()

        mail_service = MailService(app=self.mock_app)
        mail_service.register_provider("p1", dummy_p1)
        mail_service.register_provider("p2", dummy_p2)

        msg = MailMessage(
            subject="Test Multi-Backend",
            sender="info@test.com",
            to=["client@test.com"],
            text_body="Hello World"
        )

        # Send using explicit provider p2
        await mail_service.send(msg, provider="p2")
        dummy_p2.send.assert_awaited_once_with(msg)
        dummy_p1.send.assert_not_awaited()

    async def test_action_register_email_service_auto_wire(self):
        from base.module import Base

        mock_base = MagicMock()
        mock_base.app = self.mock_app
        mock_mail_service = MagicMock()
        mock_mail_service._providers = {}
        mock_mail_service.register_provider = MagicMock()
        self.mock_app.mail_service = mock_mail_service

        payload_valid = {
            "id": "my_mailer",
            "name": "Mailer Module Tiers",
            "description": "Provider personnalisé",
            "provider": DummyValidProvider(),
            "module": "custom_mailer"
        }

        res = await Base.action_register_email_service(mock_base, payload_valid)
        self.assertTrue(res.get("success"))
        mock_mail_service.register_provider.assert_called_once()
        self.assertEqual(mock_mail_service.register_provider.call_args[0][0], "my_mailer")

    async def test_action_register_email_service_rejects_invalid_provider(self):
        from base.module import Base

        mock_base = MagicMock()
        mock_base.app = self.mock_app
        mock_mail_service = MagicMock()
        mock_mail_service.register_provider = MagicMock()
        self.mock_app.mail_service = mock_mail_service

        payload_invalid = {
            "id": "bad_mailer",
            "name": "Bad Mailer",
            "description": "Provider invalide",
            "provider": DummyInvalidProvider(),
            "module": "custom_mailer"
        }

        res = await Base.action_register_email_service(mock_base, payload_invalid)
        self.assertFalse(res.get("success"))
        self.assertIn("validation_error", res.get("extra", {}))
        mock_mail_service.register_provider.assert_not_called()
