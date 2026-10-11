"""
core/mail/ses_provider.py
=========================
Provider Amazon SES pour le système d'envoi d'e-mails de MELODI.

Utilise ``boto3`` (import lazy) pour communiquer avec l'API Amazon SES.

Fonctionnalités :
- Sélection automatique entre ``send_email`` (sans PJ) et ``send_raw_email``
  (avec pièces jointes)
- HTML, texte brut, pièces jointes, CC, BCC, Reply-To
- Journalisation sans exposition des credentials AWS
- Constructeurs alternatifs : ``from_dict``, ``from_json``, ``from_config``

.. note::
    ``boto3`` n'est pas une dépendance obligatoire de MELODI. Ce provider
    effectue un import lazy et lève une erreur claire si boto3 n'est pas
    installé.

    Pour installer boto3 :
    ``pip install boto3``
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from core.mail.exceptions import (
    AuthenticationException,
    ConnectionException,
    InvalidRecipientException,
    SendException,
)
from core.mail.provider import MailProvider
from core.mail.utils import (
    build_mime_message,
    sanitize_recipients,
    validate_email,
)

if TYPE_CHECKING:
    from core.mail.message import MailMessage
    from core.config import Config

logger = logging.getLogger("core.mail.ses")


@dataclass
class SESProvider(MailProvider):
    """
    Provider d'envoi d'e-mails via Amazon SES (Simple Email Service).

    Ce provider utilise l'API AWS SES v1 via ``boto3``. Il choisit
    automatiquement l'API appropriée selon la présence de pièces jointes :

    - **Sans pièces jointes** : ``ses.send_email()`` (plus rapide, plus simple)
    - **Avec pièces jointes** : ``ses.send_raw_email()`` (message MIME complet)

    Attributes
    ----------
    aws_access_key_id : str | None
        Clé d'accès AWS. Si ``None``, boto3 utilise les credentials par défaut
        (variables d'environnement, IAM role, ~/.aws/credentials…).
    aws_secret_access_key : str | None
        Clé secrète AWS. Ne jamais logger cette valeur.
    region_name : str
        Région AWS de l'endpoint SES (ex. ``eu-west-1``, ``us-east-1``).
    default_sender : str | None
        Expéditeur par défaut si le message n'en spécifie pas.

    Examples
    --------
    >>> provider = SESProvider(
    ...     aws_access_key_id="AKIA...",
    ...     aws_secret_access_key="secret",
    ...     region_name="eu-west-1",
    ... )
    >>> service = MailService(provider)
    >>> await service.send(message)

    >>> # Avec credentials par défaut (IAM role, env vars…)
    >>> provider = SESProvider(region_name="us-east-1")
    """

    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    region_name: str = "eu-west-1"
    default_sender: str | None = None

    # Client boto3 interne
    _client: Any = field(default=None, init=False, repr=False)

    # ------------------------------------------------------------------ #
    #  Interface MailProvider                                              #
    # ------------------------------------------------------------------ #

    async def connect(self) -> None:
        """
        Initialise le client boto3 SES.

        Cette opération est non bloquante (la création du client boto3 est
        quasi-instantanée — elle ne crée pas de connexion réseau).

        Raises
        ------
        ConnectionException
            Si boto3 n'est pas installé ou si la configuration AWS est invalide.
        """
        if self._client is not None:
            logger.debug("[SESProvider] Client SES déjà initialisé — skip connect().")
            return

        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._init_client_sync)
        except ConnectionException:
            raise
        except Exception as exc:
            raise ConnectionException(
                f"Impossible d'initialiser le client Amazon SES : {exc}",
                original=exc,
            ) from exc

    async def disconnect(self) -> None:
        """
        Libère le client SES.

        Idempotente : ne lève pas d'exception si aucun client n'est actif.
        """
        self._client = None
        logger.debug("[SESProvider] Client SES libéré.")

    async def send(self, message: "MailMessage") -> None:
        """
        Envoie un e-mail via Amazon SES.

        Sélectionne automatiquement ``send_email`` ou ``send_raw_email``
        selon la présence de pièces jointes.

        Parameters
        ----------
        message : MailMessage
            Message à envoyer.

        Raises
        ------
        ConnectionException
            Si le client SES n'est pas initialisé.
        InvalidRecipientException
            Si aucun destinataire valide n'est fourni.
        SendException
            Si SES retourne une erreur lors de l'envoi.
        """
        if self._client is None:
            raise ConnectionException("Le client Amazon SES n'est pas initialisé. Appeler connect() d'abord.")

        clean_to = sanitize_recipients(message.to)
        if not clean_to:
            raise InvalidRecipientException("Aucun destinataire valide dans le champ 'To'.")

        # Détermination de l'expéditeur
        sender = message.sender or self.default_sender
        if not sender or not validate_email(sender):
            raise InvalidRecipientException(
                f"L'expéditeur '{sender}' est invalide ou non configuré.",
                recipient=sender,
            )

        loop = asyncio.get_running_loop()
        start = time.monotonic()

        try:
            if message.has_attachments:
                await loop.run_in_executor(None, self._send_raw_sync, message, sender, clean_to)
            else:
                await loop.run_in_executor(None, self._send_simple_sync, message, sender, clean_to)
        except InvalidRecipientException:
            raise
        except Exception as exc:
            raise SendException(
                f"Erreur lors de l'envoi via Amazon SES : {exc}",
                original=exc,
            ) from exc

        elapsed = time.monotonic() - start
        logger.debug(
            "[SESProvider] Message envoyé via SES en %.3fs | À : %r",
            elapsed,
            clean_to,
        )

    async def send_many(self, messages: list["MailMessage"]) -> None:
        """
        Envoie plusieurs e-mails via le même client SES.

        Parameters
        ----------
        messages : list[MailMessage]
            Liste des messages à envoyer.

        Raises
        ------
        ConnectionException
            Si le client SES n'est pas initialisé.
        """
        if not messages:
            return

        for i, message in enumerate(messages):
            try:
                await self.send(message)
            except ConnectionException:
                logger.error(
                    "[SESProvider] Erreur de connexion au message %d/%d — abandon.",
                    i + 1,
                    len(messages),
                )
                raise
            except Exception as exc:
                logger.error(
                    "[SESProvider] Échec de l'envoi du message %d/%d (%r) : %s",
                    i + 1,
                    len(messages),
                    getattr(message, "subject", "?"),
                    exc,
                )

    async def verify_connection(self) -> bool:
        """
        Vérifie la connexion SES en listant les identités vérifiées.

        Returns
        -------
        bool
            ``True`` si l'appel API SES réussit, ``False`` sinon.
        """
        if self._client is None:
            return False

        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._client.list_identities)
            return True
        except Exception as exc:
            logger.warning("[SESProvider] verify_connection() échoué : %s", exc)
            return False

    # ------------------------------------------------------------------ #
    #  Méthodes synchrones internes                                        #
    # ------------------------------------------------------------------ #

    def _init_client_sync(self) -> None:
        """Initialise le client boto3 SES de façon synchrone."""
        try:
            import boto3  # noqa: PLC0415
        except ImportError as exc:
            raise ConnectionException(
                "Le package 'boto3' est requis pour utiliser SESProvider. "
                "Installez-le avec : pip install boto3",
                original=exc,
            ) from exc

        kwargs: dict[str, Any] = {"region_name": self.region_name}

        if self.aws_access_key_id and self.aws_secret_access_key:
            kwargs["aws_access_key_id"] = self.aws_access_key_id
            kwargs["aws_secret_access_key"] = self.aws_secret_access_key
            logger.info(
                "[SESProvider] Client SES initialisé avec credentials explicites "
                "(key_id : %s…)", self.aws_access_key_id[:8]
            )
        else:
            logger.info(
                "[SESProvider] Client SES initialisé avec les credentials par défaut AWS "
                "(env vars / IAM role / ~/.aws/credentials)."
            )

        try:
            self._client = boto3.client("ses", **kwargs)
        except Exception as exc:
            raise ConnectionException(
                f"Impossible de créer le client boto3 SES : {exc}",
                original=exc,
            ) from exc

    def _send_simple_sync(
        self,
        message: "MailMessage",
        sender: str,
        clean_to: list[str],
    ) -> None:
        """
        Envoie un e-mail simple (sans pièces jointes) via ``send_email``.

        Parameters
        ----------
        message : MailMessage
            Message source.
        sender : str
            Adresse d'expédition validée.
        clean_to : list[str]
            Destinataires principaux validés.
        """
        clean_cc = sanitize_recipients(message.cc)
        clean_bcc = sanitize_recipients(message.bcc)

        destination: dict[str, Any] = {"ToAddresses": clean_to}
        if clean_cc:
            destination["CcAddresses"] = clean_cc
        if clean_bcc:
            destination["BccAddresses"] = clean_bcc

        body: dict[str, Any] = {}
        if message.text_body:
            body["Text"] = {"Data": message.text_body, "Charset": "UTF-8"}
        if message.html_body:
            body["Html"] = {"Data": message.html_body, "Charset": "UTF-8"}

        params: dict[str, Any] = {
            "Source": sender,
            "Destination": destination,
            "Message": {
                "Subject": {"Data": message.subject, "Charset": "UTF-8"},
                "Body": body,
            },
        }

        if message.reply_to and validate_email(message.reply_to):
            params["ReplyToAddresses"] = [message.reply_to]

        try:
            response = self._client.send_email(**params)
            logger.debug(
                "[SESProvider] send_email() OK | MessageId : %s",
                response.get("MessageId"),
            )
        except Exception as exc:
            # Détection des erreurs d'auth AWS
            exc_name = type(exc).__name__
            if "AccessDenied" in exc_name or "InvalidClientToken" in exc_name:
                raise AuthenticationException(
                    "Accès refusé par Amazon SES — vérifier les permissions IAM.",
                    original=exc,
                ) from exc
            raise

    def _send_raw_sync(
        self,
        message: "MailMessage",
        sender: str,
        clean_to: list[str],
    ) -> None:
        """
        Envoie un e-mail avec pièces jointes via ``send_raw_email``.

        Construit un message MIME complet et l'envoie sous forme brute.

        Parameters
        ----------
        message : MailMessage
            Message source.
        sender : str
            Adresse d'expédition validée.
        clean_to : list[str]
            Destinataires principaux validés.
        """
        clean_cc = sanitize_recipients(message.cc)
        clean_bcc = sanitize_recipients(message.bcc)

        mime_msg = build_mime_message(message)
        raw_bytes = mime_msg.as_bytes()

        all_recipients = list(
            dict.fromkeys(clean_to + clean_cc + clean_bcc)
        )

        try:
            response = self._client.send_raw_email(
                Source=sender,
                Destinations=all_recipients,
                RawMessage={"Data": raw_bytes},
            )
            logger.debug(
                "[SESProvider] send_raw_email() OK | MessageId : %s",
                response.get("MessageId"),
            )
        except Exception as exc:
            exc_name = type(exc).__name__
            if "AccessDenied" in exc_name or "InvalidClientToken" in exc_name:
                raise AuthenticationException(
                    "Accès refusé par Amazon SES — vérifier les permissions IAM.",
                    original=exc,
                ) from exc
            raise

    # ------------------------------------------------------------------ #
    #  Constructeurs alternatifs                                           #
    # ------------------------------------------------------------------ #

    @classmethod
    def from_dict(cls, config: dict[str, Any]) -> "SESProvider":
        """
        Crée un :class:`SESProvider` depuis un dictionnaire de configuration.

        Clés attendues :
        - ``aws_access_key_id`` (str, optionnel)
        - ``aws_secret_access_key`` (str, optionnel)
        - ``region_name`` (str, défaut ``"eu-west-1"``)
        - ``default_sender`` (str, optionnel)

        Parameters
        ----------
        config : dict[str, Any]
            Dictionnaire de configuration.

        Returns
        -------
        SESProvider
            Instance configurée.
        """
        return cls(
            aws_access_key_id=config.get("aws_access_key_id"),
            aws_secret_access_key=config.get("aws_secret_access_key"),
            region_name=str(config.get("region_name") or "eu-west-1"),
            default_sender=config.get("default_sender"),
        )

    @classmethod
    def from_json(cls, path: str | Path) -> "SESProvider":
        """
        Crée un :class:`SESProvider` depuis un fichier JSON.

        Parameters
        ----------
        path : str | Path
            Chemin vers le fichier JSON de configuration.

        Returns
        -------
        SESProvider
            Instance configurée.

        Raises
        ------
        FileNotFoundError
            Si le fichier n'existe pas.
        ValueError
            Si le JSON est invalide.
        """
        resolved = Path(path).resolve()
        if not resolved.exists():
            raise FileNotFoundError(
                f"Fichier de configuration SES introuvable : {resolved}"
            )

        try:
            config = json.loads(resolved.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Fichier de configuration SES invalide (JSON malformé) : {resolved}"
            ) from exc

        ses_conf = config.get("ses") or config
        return cls.from_dict(ses_conf)

    @classmethod
    def from_config(cls, config: "Config") -> "SESProvider":
        """
        Crée un :class:`SESProvider` depuis l'objet de configuration MELODI.

        Lit la section ``ses`` du fichier ``config/mail_conf.json``.

        Parameters
        ----------
        config : Config
            Objet de configuration de l'application MELODI.

        Returns
        -------
        SESProvider
            Instance configurée.

        Raises
        ------
        ValueError
            Si aucune configuration SES n'est trouvable.
        """
        from core.utils import join_paths, path_exist, read_file, get_config
        import json as _json

        conf_raw = get_config("mail_conf")
        if conf_raw:
            try:
                conf_dict = _json.loads(conf_raw)
                ses_conf = conf_dict.get("ses")
                if ses_conf:
                    return cls.from_dict(ses_conf)
            except Exception as exc:
                logger.warning("[SESProvider] Impossible de lire mail_conf : %s", exc)

        path_mail = join_paths(config.PATH_DIR_CONFIG, "mail_conf.json")
        if path_exist(path_mail):
            try:
                raw = read_file(path_file=path_mail)
                conf_dict = _json.loads(raw)
                ses_conf = conf_dict.get("ses")
                if ses_conf:
                    return cls.from_dict(ses_conf)
            except Exception as exc:
                logger.warning(
                    "[SESProvider] Impossible de lire mail_conf.json : %s",
                    exc,
                )

        # Fallback sur les attributs Config
        return cls(
            aws_access_key_id=getattr(config, "AWS_ACCESS_KEY_ID", None),
            aws_secret_access_key=getattr(config, "AWS_SECRET_ACCESS_KEY", None),
            region_name=str(getattr(config, "AWS_REGION", "eu-west-1")),
            default_sender=getattr(config, "AWS_SES_DEFAULT_SENDER", None),
        )
