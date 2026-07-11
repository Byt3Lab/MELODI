"""
core/mail/service.py
====================
Orchestrateur du système d'envoi d'e-mails de MELODI.

:class:`MailService` est le point d'entrée unique pour les modules métier.
Il reçoit un :class:`~core.mail.provider.MailProvider` par injection de
dépendance et ne connaît **aucun** détail d'implémentation des providers.

Usage typique dans un module métier :
::

    from core.mail import MailService, SMTPProvider, MailMessage

    provider = SMTPProvider.from_config(app.config)
    mail = MailService(provider)

    msg = MailMessage(
        subject="Votre facture",
        sender="noreply@erp.example.com",
        to=["client@example.com"],
        html_body="<h1>Bonjour</h1>",
    )
    await mail.send(msg)
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING

from core.mail.exceptions import MailException, SendException

if TYPE_CHECKING:
    from core.mail.message import MailMessage
    from core.mail.provider import MailProvider

logger = logging.getLogger("core.mail.service")


class MailService:
    """
    Orchestrateur d'envoi d'e-mails par injection de dépendance.

    Cette classe est le seul interlocuteur que les modules métier doivent
    connaître. Elle délègue intégralement à un :class:`MailProvider` injecté
    à la construction, ce qui la rend entièrement testable par mock.

    Parameters
    ----------
    provider : MailProvider
        Implémentation concrète du provider d'envoi (SMTP, SES, Postfix…).

    Attributes
    ----------
    provider : MailProvider
        Provider actif.

    Examples
    --------
    >>> service = MailService(SMTPProvider(host="smtp.example.com", port=587))
    >>> await service.test_connection()
    True
    >>> await service.send(message)
    """

    def __init__(self, provider: "MailProvider") -> None:
        self.provider = provider
        logger.debug(
            "MailService initialisé avec le provider : %s",
            type(provider).__name__,
        )

    # ------------------------------------------------------------------ #
    #  API publique                                                        #
    # ------------------------------------------------------------------ #

    async def send(self, message: "MailMessage") -> None:
        """
        Envoie un e-mail unique via le provider actif.

        Cette méthode gère :
        - l'ouverture et la fermeture de la connexion
        - la journalisation des destinataires et du temps d'envoi
        - la remontée propre des erreurs typées

        Parameters
        ----------
        message : MailMessage
            Message à envoyer.

        Raises
        ------
        SendException
            Si l'envoi échoue pour une raison quelconque.
        MailException
            Toute autre erreur levée par le provider.
        """
        start = time.monotonic()
        provider_name = type(self.provider).__name__

        logger.info(
            "[%s] Envoi d'un e-mail | Sujet : %r | De : %r | À : %r",
            provider_name,
            message.subject,
            message.sender,
            message.to,
        )

        try:
            await self.provider.connect()
            await self.provider.send(message)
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
            await self.provider.disconnect()

        elapsed = time.monotonic() - start
        logger.info(
            "[%s] E-mail envoyé avec succès en %.3fs | Sujet : %r | Destinataires : %d",
            provider_name,
            elapsed,
            message.subject,
            len(message.all_recipients),
        )

    async def send_many(self, messages: list["MailMessage"]) -> None:
        """
        Envoie plusieurs e-mails en réutilisant la même connexion.

        Les erreurs individuelles sont journalisées et n'interrompent pas
        l'envoi des messages suivants, sauf si une erreur de connexion fatale
        survient.

        Parameters
        ----------
        messages : list[MailMessage]
            Liste des messages à envoyer.

        Raises
        ------
        MailException
            Si la connexion ne peut pas être établie ou est perdue de manière
            irrécupérable en cours de traitement.
        """
        if not messages:
            logger.debug("send_many() appelé avec une liste vide — rien à envoyer.")
            return

        provider_name = type(self.provider).__name__
        start = time.monotonic()
        success_count = 0
        error_count = 0

        logger.info(
            "[%s] Début d'envoi en masse : %d message(s)",
            provider_name,
            len(messages),
        )

        try:
            await self.provider.connect()
            await self.provider.send_many(messages)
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
            await self.provider.disconnect()

        elapsed = time.monotonic() - start
        logger.info(
            "[%s] Envoi en masse terminé en %.3fs | Succès : %d | Erreurs : %d",
            provider_name,
            elapsed,
            success_count,
            error_count,
        )

    async def test_connection(self) -> bool:
        """
        Vérifie que la connexion au provider de messagerie est opérationnelle.

        Parameters
        ----------
        (aucun)

        Returns
        -------
        bool
            ``True`` si la connexion est fonctionnelle, ``False`` sinon.
        """
        provider_name = type(self.provider).__name__
        logger.info("[%s] Test de connexion…", provider_name)

        try:
            await self.provider.connect()
            result = await self.provider.verify_connection()
        except MailException as exc:
            logger.warning("[%s] Test de connexion échoué : %s", provider_name, exc)
            return False
        except Exception as exc:
            logger.warning(
                "[%s] Erreur inattendue lors du test de connexion : %s",
                provider_name,
                exc,
            )
            return False
        finally:
            await self.provider.disconnect()

        if result:
            logger.info("[%s] Test de connexion réussi.", provider_name)
        else:
            logger.warning("[%s] Test de connexion : connexion non fonctionnelle.", provider_name)

        return result
