"""
core/mail/smtp_provider.py
==========================
Provider SMTP pour le système d'envoi d'e-mails de MELODI.

Utilise exclusivement les bibliothèques standard Python :
- ``smtplib`` pour la communication SMTP
- ``email.message.EmailMessage`` via :func:`~core.mail.utils.build_mime_message`

Fonctionnalités :
- Connexion persistante (réutilisée pour plusieurs envois)
- Reconnexion automatique en cas de perte de connexion
- Support TLS (STARTTLS) et SSL (SMTP_SSL)
- HTML, texte brut, pièces jointes, CC, BCC, Reply-To
- Validation des adresses avant envoi
- Journalisation complète sans jamais loger les mots de passe
- Exécution non bloquante via ``run_in_executor``
- Constructeurs alternatifs : ``from_dict``, ``from_json``, ``from_config``
"""

from __future__ import annotations

import asyncio
import json
import logging
import smtplib
import ssl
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
from core.mail.utils import build_mime_message, sanitize_recipients

if TYPE_CHECKING:
    from core.mail.message import MailMessage
    from core.config import Config

logger = logging.getLogger("core.mail.smtp")


@dataclass
class SMTPProvider(MailProvider):
    """
    Provider d'envoi d'e-mails via SMTP (standard Python ``smtplib``).

    Ce provider maintient une connexion SMTP persistante entre les appels
    successifs. Il se reconnecte automatiquement si la connexion est perdue.

    Attributes
    ----------
    host : str
        Nom d'hôte ou adresse IP du serveur SMTP.
    port : int
        Port du serveur SMTP (25, 465, 587…).
    username : str | None
        Identifiant de connexion SMTP. ``None`` si aucune auth n'est requise.
    password : str | None
        Mot de passe SMTP. Ne jamais logger cette valeur.
    use_tls : bool
        Si ``True``, utilise STARTTLS (connexion sur port 587 typiquement).
    use_ssl : bool
        Si ``True``, utilise SSL dès le début (connexion sur port 465).
    timeout : int
        Timeout de connexion en secondes. Par défaut 30.

    Examples
    --------
    >>> provider = SMTPProvider(
    ...     host="smtp.gmail.com",
    ...     port=587,
    ...     username="user@gmail.com",
    ...     password="app_password",
    ...     use_tls=True,
    ... )
    >>> service = MailService(provider)
    >>> await service.send(message)
    """

    host: str
    port: int
    username: str | None = None
    password: str | None = None
    use_tls: bool = False
    use_ssl: bool = False
    timeout: int = 30

    # Connexion interne — non exposée publiquement
    _connection: smtplib.SMTP | None = field(default=None, init=False, repr=False)

    # ------------------------------------------------------------------ #
    #  Interface MailProvider                                              #
    # ------------------------------------------------------------------ #

    async def connect(self) -> None:
        """
        Établit la connexion SMTP et effectue l'authentification si nécessaire.

        Si une connexion est déjà active et valide, cette méthode est
        idempotente (elle ne rouvre pas une nouvelle connexion).

        Raises
        ------
        ConnectionException
            Si la connexion TCP/TLS au serveur échoue.
        AuthenticationException
            Si les identifiants SMTP sont refusés par le serveur.
        """
        if self._is_connected():
            logger.debug("[SMTPProvider] Connexion déjà active — skip connect().")
            return

        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._connect_sync)
        except AuthenticationException:
            raise
        except ConnectionException:
            raise
        except Exception as exc:
            raise ConnectionException(
                f"Impossible de se connecter au serveur SMTP {self.host}:{self.port}",
                original=exc,
            ) from exc

    async def disconnect(self) -> None:
        """
        Ferme proprement la connexion SMTP.

        Idempotente : ne lève pas d'exception si aucune connexion n'est active.
        """
        if self._connection is None:
            return

        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._disconnect_sync)
        except Exception as exc:
            logger.warning("[SMTPProvider] Erreur lors de la déconnexion : %s", exc)
        finally:
            self._connection = None

    async def send(self, message: "MailMessage") -> None:
        """
        Envoie un e-mail via la connexion SMTP active.

        En cas de perte de connexion, une reconnexion automatique est tentée
        avant de renvoyer le message.

        Parameters
        ----------
        message : MailMessage
            Message à envoyer.

        Raises
        ------
        InvalidRecipientException
            Si aucun destinataire valide n'est présent.
        ConnectionException
            Si la reconnexion automatique échoue.
        SendException
            Si le serveur SMTP refuse d'envoyer le message.
        """
        all_recipients = sanitize_recipients(message.all_recipients)
        if not all_recipients:
            raise InvalidRecipientException(
                "Aucun destinataire valide (To, CC, BCC combinés)."
            )

        mime_msg = build_mime_message(message)

        # Ajout des BCC dans l'enveloppe SMTP sans les exposer dans les en-têtes
        bcc_recipients = sanitize_recipients(message.bcc)

        loop = asyncio.get_running_loop()
        start = time.monotonic()

        try:
            await loop.run_in_executor(
                None, self._send_sync, mime_msg, all_recipients, bcc_recipients
            )
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError):
            # Reconnexion automatique
            logger.warning(
                "[SMTPProvider] Connexion perdue — tentative de reconnexion…"
            )
            await self.connect()
            try:
                await loop.run_in_executor(
                    None, self._send_sync, mime_msg, all_recipients, bcc_recipients
                )
            except Exception as exc:
                raise SendException(
                    f"Échec de l'envoi après reconnexion automatique : {exc}",
                    original=exc,
                ) from exc
        except smtplib.SMTPRecipientsRefused as exc:
            refused = list(exc.recipients.keys())
            raise InvalidRecipientException(
                f"Destinataires refusés par le serveur SMTP : {refused}",
                recipient=", ".join(refused),
                original=exc,
            ) from exc
        except smtplib.SMTPException as exc:
            raise SendException(
                f"Erreur SMTP lors de l'envoi : {exc}",
                original=exc,
            ) from exc
        except Exception as exc:
            raise SendException(
                f"Erreur inattendue lors de l'envoi SMTP : {exc}",
                original=exc,
            ) from exc

        elapsed = time.monotonic() - start
        logger.debug(
            "[SMTPProvider] Message envoyé en %.3fs | À : %r | BCC : %d",
            elapsed,
            all_recipients,
            len(bcc_recipients),
        )

    async def send_many(self, messages: list["MailMessage"]) -> None:
        """
        Envoie plusieurs messages via la même connexion SMTP persistante.

        Les erreurs individuelles sont journalisées sans interrompre le reste
        de la liste.

        Parameters
        ----------
        messages : list[MailMessage]
            Liste des messages à envoyer.

        Raises
        ------
        ConnectionException
            Si la connexion est perdue et la reconnexion échoue.
        """
        for i, message in enumerate(messages):
            try:
                await self.send(message)
            except ConnectionException:
                # Erreur de connexion fatale — on propage
                logger.error(
                    "[SMTPProvider] Erreur de connexion fatale au message %d/%d — abandon.",
                    i + 1,
                    len(messages),
                )
                raise
            except Exception as exc:
                logger.error(
                    "[SMTPProvider] Échec de l'envoi du message %d/%d (%r) : %s",
                    i + 1,
                    len(messages),
                    getattr(message, "subject", "?"),
                    exc,
                )

    async def verify_connection(self) -> bool:
        """
        Vérifie la connexion SMTP en envoyant une commande NOOP.

        Returns
        -------
        bool
            ``True`` si le serveur répond au NOOP, ``False`` sinon.
        """
        if self._connection is None:
            return False

        loop = asyncio.get_running_loop()
        try:
            status, _ = await loop.run_in_executor(None, self._connection.noop)
            return status == 250
        except Exception as exc:
            logger.warning("[SMTPProvider] verify_connection() échoué : %s", exc)
            return False

    # ------------------------------------------------------------------ #
    #  Méthodes synchrones (exécutées dans un thread via run_in_executor) #
    # ------------------------------------------------------------------ #

    def _connect_sync(self) -> None:
        """Établit la connexion SMTP de façon synchrone."""
        logger.info(
            "[SMTPProvider] Connexion à %s:%d (SSL=%s, TLS=%s)…",
            self.host,
            self.port,
            self.use_ssl,
            self.use_tls,
        )

        try:
            if self.use_ssl:
                context = ssl.create_default_context()
                self._connection = smtplib.SMTP_SSL(
                    self.host, self.port, timeout=self.timeout, context=context
                )
            else:
                self._connection = smtplib.SMTP(
                    self.host, self.port, timeout=self.timeout
                )
                if self.use_tls:
                    context = ssl.create_default_context()
                    self._connection.starttls(context=context)

        except smtplib.SMTPException as exc:
            raise ConnectionException(
                f"Connexion SMTP échouée ({self.host}:{self.port}) : {exc}",
                original=exc,
            ) from exc
        except OSError as exc:
            raise ConnectionException(
                f"Connexion réseau échouée ({self.host}:{self.port}) : {exc}",
                original=exc,
            ) from exc

        # Authentification
        if self.username and self.password:
            try:
                self._connection.login(self.username, self.password)
                logger.info(
                    "[SMTPProvider] Authentification réussie pour l'utilisateur : %r",
                    self.username,
                )
            except smtplib.SMTPAuthenticationError as exc:
                self._connection = None
                raise AuthenticationException(
                    f"Échec d'authentification SMTP pour l'utilisateur '{self.username}'.",
                    original=exc,
                ) from exc

        logger.info("[SMTPProvider] Connexion établie avec succès.")

    def _disconnect_sync(self) -> None:
        """Ferme la connexion SMTP de façon synchrone."""
        if self._connection:
            try:
                self._connection.quit()
                logger.info("[SMTPProvider] Connexion SMTP fermée proprement.")
            except Exception:
                try:
                    self._connection.close()
                except Exception:
                    pass

    def _send_sync(
        self,
        mime_msg: Any,
        all_recipients: list[str],
        bcc_recipients: list[str],
    ) -> None:
        """
        Envoie le message MIME via la connexion SMTP active.

        Les BCC sont passés dans l'enveloppe SMTP mais pas dans les en-têtes
        du message (comportement correct selon RFC 5321).
        """
        if self._connection is None:
            raise ConnectionException("Aucune connexion SMTP active.")

        envelope_recipients = list(
            dict.fromkeys(all_recipients + bcc_recipients)
        )
        self._connection.send_message(
            mime_msg,
            to_addrs=envelope_recipients,
        )

    def _is_connected(self) -> bool:
        """Retourne ``True`` si une connexion SMTP active est disponible."""
        if self._connection is None:
            return False
        try:
            # NOOP léger pour tester la connexion
            status, _ = self._connection.noop()
            return status == 250
        except Exception:
            self._connection = None
            return False

    # ------------------------------------------------------------------ #
    #  Constructeurs alternatifs                                           #
    # ------------------------------------------------------------------ #

    @classmethod
    def from_dict(cls, config: dict[str, Any]) -> "SMTPProvider":
        """
        Crée un :class:`SMTPProvider` depuis un dictionnaire de configuration.

        Clés attendues :
        - ``host`` (str, obligatoire)
        - ``port`` (int, obligatoire)
        - ``username`` (str, optionnel)
        - ``password`` (str, optionnel)
        - ``tls`` / ``use_tls`` (bool, optionnel, défaut ``False``)
        - ``ssl`` / ``use_ssl`` (bool, optionnel, défaut ``False``)
        - ``timeout`` (int, optionnel, défaut ``30``)

        Parameters
        ----------
        config : dict[str, Any]
            Dictionnaire de configuration.

        Returns
        -------
        SMTPProvider
            Instance configurée.

        Raises
        ------
        ValueError
            Si ``host`` ou ``port`` sont absents ou invalides.
        """
        host = config.get("host") or config.get("smtp_host")
        port = config.get("port") or config.get("smtp_port")

        if not host:
            raise ValueError("La clé 'host' est obligatoire dans la configuration SMTP.")
        if not port:
            raise ValueError("La clé 'port' est obligatoire dans la configuration SMTP.")

        return cls(
            host=str(host),
            port=int(port),
            username=config.get("username") or config.get("smtp_username"),
            password=config.get("password") or config.get("smtp_password"),
            use_tls=bool(config.get("tls") or config.get("use_tls", False)),
            use_ssl=bool(config.get("ssl") or config.get("use_ssl", False)),
            timeout=int(config.get("timeout", 30)),
        )

    @classmethod
    def from_json(cls, path: str | Path) -> "SMTPProvider":
        """
        Crée un :class:`SMTPProvider` depuis un fichier JSON.

        Parameters
        ----------
        path : str | Path
            Chemin vers le fichier JSON de configuration.

        Returns
        -------
        SMTPProvider
            Instance configurée.

        Raises
        ------
        FileNotFoundError
            Si le fichier n'existe pas.
        ValueError
            Si le JSON est invalide ou les clés obligatoires sont absentes.
        """
        resolved = Path(path).resolve()
        if not resolved.exists():
            raise FileNotFoundError(
                f"Fichier de configuration SMTP introuvable : {resolved}"
            )

        try:
            config = json.loads(resolved.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Fichier de configuration SMTP invalide (JSON malformé) : {resolved}"
            ) from exc

        return cls.from_dict(config)

    @classmethod
    def from_config(cls, config: "Config") -> "SMTPProvider":
        """
        Crée un :class:`SMTPProvider` depuis l'objet de configuration MELODI.

        Lit le fichier ``config/mail_conf.json`` s'il existe, sinon utilise
        les variables d'instance de l'objet ``Config``.

        Parameters
        ----------
        config : Config
            Objet de configuration de l'application MELODI.

        Returns
        -------
        SMTPProvider
            Instance configurée.

        Raises
        ------
        ValueError
            Si aucune configuration SMTP n'est trouvable.
        """
        from core.utils import join_paths, path_exist, read_file, get_config
        import json as _json

        conf_raw = get_config("mail_conf")
        if conf_raw:
            try:
                conf_dict = _json.loads(conf_raw)
                smtp_conf = conf_dict.get("smtp") or conf_dict
                return cls.from_dict(smtp_conf)
            except Exception as exc:
                logger.warning("[SMTPProvider] Impossible de parser la config mail : %s", exc)

        path_mail = join_paths(config.PATH_DIR_CONFIG, "mail_conf.json")
        if path_exist(path_mail):
            try:
                raw = read_file(path_file=path_mail)
                conf_dict = _json.loads(raw)
                smtp_conf = conf_dict.get("smtp") or conf_dict
                return cls.from_dict(smtp_conf)
            except Exception as exc:
                logger.warning(
                    "[SMTPProvider] Impossible de lire mail_conf.json : %s — "
                    "utilisation des attributs Config.",
                    exc,
                )

        # Fallback sur les attributs de Config (si définis)
        host = getattr(config, "SMTP_HOST", None)
        port = getattr(config, "SMTP_PORT", None)

        if not host or not port:
            raise ValueError(
                "Configuration SMTP introuvable. Créer 'config/mail_conf.json' "
                "ou définir SMTP_HOST et SMTP_PORT dans la configuration."
            )

        return cls(
            host=str(host),
            port=int(port),
            username=getattr(config, "SMTP_USERNAME", None),
            password=getattr(config, "SMTP_PASSWORD", None),
            use_tls=bool(getattr(config, "SMTP_TLS", False)),
            use_ssl=bool(getattr(config, "SMTP_SSL", False)),
            timeout=int(getattr(config, "SMTP_TIMEOUT", 30)),
        )
