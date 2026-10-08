"""
core/mail/service.py
====================
Orchestrateur multi-backend du système d'envoi d'e-mails de MELODI.

:class:`MailService` agit comme façade et point d'entrée pour les modules métier.
Supporte le multi-backend d'envoi d'e-mails (SMTP multi-comptes, SES, Postfix, modules tiers)
avec sélection du provider par défaut et gestion dynamique des backends enregistrés.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any, Optional

from core.mail.exceptions import MailException, SendException

if TYPE_CHECKING:
    from core import Application
    from core.mail.message import MailMessage
    from core.mail.provider import MailProvider

logger = logging.getLogger("core.mail.service")


class MailService:
    """
    Façade d'envoi d'e-mails multi-backend pour MELODI.
    Gère une collection de fournisseurs d'e-mails (MailProvider) et achemine
    les messages vers le provider spécifié ou le provider par défaut du système.
    """

    def __init__(self, provider: Optional["MailProvider"] = None, app: Optional["Application"] = None) -> None:
        self.app = app
        self._providers: dict[str, "MailProvider"] = {}
        self._default_provider: Optional["MailProvider"] = provider

        if provider is not None:
            self._providers["custom"] = provider

    @property
    def provider(self) -> "MailProvider":
        if self._default_provider is None:
            self._default_provider = self._initialize_default_provider()
        return self._default_provider

    @provider.setter
    def provider(self, new_provider: "MailProvider") -> None:
        self._default_provider = new_provider

    def _get_config(self, key: str, default: Any = "") -> Any:
        if not self.app or not hasattr(self.app, "config"):
            return default
        cfg = self.app.config
        if isinstance(cfg, dict):
            return cfg.get(key, default)
        return getattr(cfg, key, default)

    def get_default_provider_name(self) -> str:
        name = (
            self._get_config("DEFAULT_EMAIL_BACKEND")
            or self._get_config("EMAIL_MODE")
            or self._get_config("EMAIL_TYPE")
            or "smtp"
        )
        return self._normalize_provider_name(name)

    def _normalize_provider_name(self, name: str) -> str:
        clean = (name or "smtp").strip().lower()
        if clean in ["amazon_ses", "aws_ses", "amazon-ses", "aws"]:
            return "ses"
        if clean in ["sendmail", "local_postfix", "postfix_local"]:
            return "postfix"
        if clean in ["multi_smtp", "smtp_accounts"]:
            return "smtp"
        return clean

    def _create_provider_instance(self, provider_name: str) -> "MailProvider":
        norm = self._normalize_provider_name(provider_name)

        if norm == "ses":
            from core.mail.ses_provider import SESProvider
            return SESProvider(
                aws_access_key_id=self._get_config("AWS_SES_ACCESS_KEY_ID") or self._get_config("AWS_ACCESS_KEY_ID"),
                aws_secret_access_key=self._get_config("AWS_SES_SECRET_ACCESS_KEY") or self._get_config("AWS_SECRET_ACCESS_KEY"),
                region_name=self._get_config("AWS_SES_REGION") or self._get_config("AWS_REGION", "us-east-1"),
                default_sender=self._get_config("AWS_SES_DEFAULT_SENDER") or None
            )
        elif norm == "postfix":
            from core.mail.postfix_provider import PostfixProvider
            return PostfixProvider(
                host=self._get_config("POSTFIX_HOST", "localhost"),
                port=int(self._get_config("POSTFIX_PORT", 25))
            )
        elif norm == "custom_module" or norm.startswith("custom:"):
            target_module = norm.split(":", 1)[1] if ":" in norm else self._get_config("CUSTOM_EMAIL_MODULE")
            from core.mail.custom_module_provider import CustomModuleMailProvider
            return CustomModuleMailProvider(app=self.app, target_module=target_module)
        elif norm == "smtp":
            from core.mail.multi_smtp_provider import MultiSmtpMailProvider
            return MultiSmtpMailProvider(app=self.app)
        else:
            # Vérifier si enregistré dans EmailServiceRegistry
            try:
                from base.services.email_service_registry import EmailServiceRegistry, validate_email_provider
                registry = EmailServiceRegistry.get_instance(self.app)
                desc = registry.get_service(norm)
                if desc:
                    if desc.provider is not None:
                        is_valid, _ = validate_email_provider(desc.provider)
                        if is_valid:
                            return desc.provider
                    if desc.module and desc.module != "base":
                        from core.mail.custom_module_provider import CustomModuleMailProvider
                        return CustomModuleMailProvider(app=self.app, target_module=desc.module)
            except Exception:
                pass

            from core.mail.multi_smtp_provider import MultiSmtpMailProvider
            return MultiSmtpMailProvider(app=self.app)

    def _initialize_default_provider(self) -> "MailProvider":
        default_name = self.get_default_provider_name()
        prov = self._create_provider_instance(default_name)
        self._providers[default_name] = prov
        return prov

    def get_provider(self, name: str | None = None) -> "MailProvider":
        """
        Retourne l'instance du provider d'e-mail demandé ou le provider par défaut.
        """
        if not name:
            return self.provider

        norm = self._normalize_provider_name(name)
        if norm in self._providers:
            return self._providers[norm]

        created = self._create_provider_instance(norm)
        self._providers[norm] = created
        return created

    def register_provider(self, name: str, provider: "MailProvider") -> None:
        """Enregistre un provider sous un identifiant donné."""
        norm = self._normalize_provider_name(name)
        self._providers[norm] = provider

    def unregister_provider(self, name: str) -> bool:
        norm = self._normalize_provider_name(name)
        if norm in self._providers:
            del self._providers[norm]
            return True
        return False

    def reload_providers(self) -> None:
        """Réinitialise les providers avec les paramètres de configuration actualisés."""
        self._providers.clear()
        self._default_provider = self._initialize_default_provider()

    async def send(self, message: "MailMessage", provider: str | None = None) -> None:
        """
        Envoie un e-mail unique via le provider spécifié ou le provider par défaut.
        """
        target_provider = self.get_provider(provider)
        start = time.monotonic()
        provider_name = type(target_provider).__name__

        logger.info(
            "[%s] Envoi d'un e-mail | Sujet : %r | De : %r | À : %r",
            provider_name,
            message.subject,
            message.sender,
            message.to,
        )

        try:
            await target_provider.connect()
            await target_provider.send(message)
        except MailException:
            elapsed = time.monotonic() - start
            logger.error(
                "[%s] Échec de l'envoi après %.3fs | Sujet : %r",
                provider_name,
                elapsed,
                message.subject,
            )
            raise
        except Exception as exc:
            elapsed = time.monotonic() - start
            logger.error(
                "[%s] Erreur inattendue après %.3fs : %s",
                provider_name,
                elapsed,
                exc,
            )
            raise SendException(
                f"Erreur inattendue lors de l'envoi via {provider_name} : {exc}",
                original=exc,
            ) from exc
        finally:
            await target_provider.disconnect()

        elapsed = time.monotonic() - start
        logger.info(
            "[%s] E-mail envoyé avec succès en %.3fs | Sujet : %r | Destinataires : %d",
            provider_name,
            elapsed,
            message.subject,
            len(message.all_recipients),
        )

    async def send_many(self, messages: list["MailMessage"], provider: str | None = None) -> None:
        """
        Envoie plusieurs e-mails en masse.
        """
        if not messages:
            return

        target_provider = self.get_provider(provider)
        provider_name = type(target_provider).__name__
        start = time.monotonic()
        success_count = 0

        logger.info(
            "[%s] Début d'envoi en masse : %d message(s)",
            provider_name,
            len(messages),
        )

        try:
            await target_provider.connect()
            await target_provider.send_many(messages)
            success_count = len(messages)
        except MailException:
            error_count = len(messages) - success_count
            logger.error(
                "[%s] Échec de l'envoi en masse | Succès : %d | Erreurs : %d",
                provider_name,
                success_count,
                error_count,
            )
            raise
        except Exception as exc:
            error_count = len(messages) - success_count
            logger.error(
                "[%s] Erreur inattendue en envoi en masse : %s",
                provider_name,
                exc,
            )
            raise SendException(
                f"Erreur inattendue lors de l'envoi en masse via {provider_name} : {exc}",
                original=exc,
            ) from exc
        finally:
            await target_provider.disconnect()

    async def test_connection(self, provider: str | None = None) -> bool:
        """
        Vérifie la connexion pour le provider spécifié ou le provider par défaut.
        """
        target_provider = self.get_provider(provider)
        provider_name = type(target_provider).__name__

        try:
            await target_provider.connect()
            result = await target_provider.verify_connection()
        except Exception as exc:
            logger.warning("[%s] Test de connexion échoué : %s", provider_name, exc)
            return False
        finally:
            await target_provider.disconnect()

        return bool(result)
