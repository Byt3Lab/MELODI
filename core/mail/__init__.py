"""
core/mail/__init__.py
=====================
Point d'entrée public du package ``core.mail``.

Ce module exporte toutes les classes publiques nécessaires aux modules métier
de MELODI pour envoyer des e-mails sans connaître les détails d'implémentation.

Usage minimal :
::

    from core.mail import MailService, SMTPProvider, MailMessage

    provider = SMTPProvider(host="smtp.example.com", port=587, use_tls=True)
    service = MailService(provider)

    msg = MailMessage(
        subject="Bonjour",
        sender="noreply@example.com",
        to=["destinataire@example.com"],
        html_body="<p>Bonjour le monde !</p>",
    )
    await service.send(msg)

Constructeurs depuis fichier de config :
::

    from core.mail import SMTPProvider, MailService

    provider = SMTPProvider.from_config(app.config)
    service = MailService(provider)
"""

from core.mail.enums import MailPriority
from core.mail.exceptions import (
    AttachmentException,
    AuthenticationException,
    ConnectionException,
    InvalidRecipientException,
    MailException,
    SendException,
)
from core.mail.attachment import Attachment
from core.mail.message import MailMessage
from core.mail.provider import MailProvider
from core.mail.service import MailService
from core.mail.smtp_provider import SMTPProvider
from core.mail.postfix_provider import PostfixProvider
from core.mail.ses_provider import SESProvider
from core.mail.custom_module_provider import CustomModuleMailProvider
from core.mail.multi_smtp_provider import MultiSmtpMailProvider

__all__ = [
    # Enums
    "MailPriority",
    # Exceptions
    "MailException",
    "ConnectionException",
    "AuthenticationException",
    "InvalidRecipientException",
    "SendException",
    "AttachmentException",
    # Data models
    "Attachment",
    "MailMessage",
    # Interface
    "MailProvider",
    # Service
    "MailService",
    # Providers
    "SMTPProvider",
    "PostfixProvider",
    "SESProvider",
    "CustomModuleMailProvider",
    "MultiSmtpMailProvider",
]
