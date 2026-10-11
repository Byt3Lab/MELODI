"""
core/mail/postfix_provider.py
==============================
Provider Postfix local pour le système d'envoi d'e-mails de MELODI.

Ce provider se connecte à un serveur Postfix tournant localement sur le port
25, sans authentification. Il hérite intégralement de :class:`SMTPProvider`
et n'en surcharge que la configuration par défaut, conformément au principe
DRY.

Usage typique :
::

    from core.mail import PostfixProvider, MailService

    provider = PostfixProvider()
    mail = MailService(provider)
    await mail.send(message)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from core.mail.smtp_provider import SMTPProvider

if TYPE_CHECKING:
    from core.config import Config

logger = logging.getLogger("core.mail.postfix")

_POSTFIX_DEFAULT_HOST = "localhost"
_POSTFIX_DEFAULT_PORT = 25
_POSTFIX_DEFAULT_TIMEOUT = 30


class PostfixProvider(SMTPProvider):
    """
    Provider SMTP pour un serveur Postfix local (port 25, sans authentification).

    Ce provider hérite entièrement de :class:`SMTPProvider`. Toute la logique
    d'envoi, de reconnexion et de gestion MIME est réutilisée sans duplication.

    La seule différence avec :class:`SMTPProvider` est la configuration par
    défaut (``localhost:25``, pas d'auth, pas de TLS/SSL).

    Parameters
    ----------
    host : str
        Hôte du serveur Postfix. Par défaut ``"localhost"``.
    port : int
        Port du serveur Postfix. Par défaut ``25``.
    timeout : int
        Timeout de connexion en secondes. Par défaut ``30``.

    Examples
    --------
    >>> provider = PostfixProvider()
    >>> service = MailService(provider)
    >>> await service.send(message)

    >>> # Postfix sur un hôte non-standard
    >>> provider = PostfixProvider(host="mail.internal", port=25)
    """

    def __init__(
        self,
        host: str = _POSTFIX_DEFAULT_HOST,
        port: int = _POSTFIX_DEFAULT_PORT,
        timeout: int = _POSTFIX_DEFAULT_TIMEOUT,
    ) -> None:
        super().__init__(
            host=host,
            port=port,
            username=None,
            password=None,
            use_tls=False,
            use_ssl=False,
            timeout=timeout,
        )
        logger.debug(
            "[PostfixProvider] Initialisé avec l'hôte %s:%d", self.host, self.port
        )

    # ------------------------------------------------------------------ #
    #  Constructeurs alternatifs                                           #
    # ------------------------------------------------------------------ #

    @classmethod
    def from_dict(cls, config: dict[str, Any]) -> "PostfixProvider":
        """
        Crée un :class:`PostfixProvider` depuis un dictionnaire de configuration.

        Clés optionnelles (valeurs par défaut appliquées si absentes) :
        - ``host`` (str, défaut ``"localhost"``)
        - ``port`` (int, défaut ``25``)
        - ``timeout`` (int, défaut ``30``)

        Parameters
        ----------
        config : dict[str, Any]
            Dictionnaire de configuration.

        Returns
        -------
        PostfixProvider
            Instance configurée.
        """
        return cls(
            host=str(config.get("host") or config.get("postfix_host") or _POSTFIX_DEFAULT_HOST),
            port=int(config.get("port") or config.get("postfix_port") or _POSTFIX_DEFAULT_PORT),
            timeout=int(config.get("timeout", _POSTFIX_DEFAULT_TIMEOUT)),
        )

    @classmethod
    def from_json(cls, path: str | Path) -> "PostfixProvider":
        """
        Crée un :class:`PostfixProvider` depuis un fichier JSON.

        Parameters
        ----------
        path : str | Path
            Chemin vers le fichier JSON de configuration.

        Returns
        -------
        PostfixProvider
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
                f"Fichier de configuration Postfix introuvable : {resolved}"
            )

        try:
            config = json.loads(resolved.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Fichier de configuration Postfix invalide (JSON malformé) : {resolved}"
            ) from exc

        postfix_conf = config.get("postfix") or config
        return cls.from_dict(postfix_conf)

    @classmethod
    def from_config(cls, config: "Config") -> "PostfixProvider":
        """
        Crée un :class:`PostfixProvider` depuis l'objet de configuration MELODI.

        Lit la section ``postfix`` du fichier ``config/mail_conf.json`` si
        présent. Sinon, utilise les valeurs par défaut (``localhost:25``).

        Parameters
        ----------
        config : Config
            Objet de configuration de l'application MELODI.

        Returns
        -------
        PostfixProvider
            Instance configurée (ou instance par défaut).
        """
        from core.utils import join_paths, path_exist, read_file, get_config
        import json as _json

        conf_raw = get_config("mail_conf")
        if conf_raw:
            try:
                conf_dict = _json.loads(conf_raw)
                postfix_conf = conf_dict.get("postfix")
                if postfix_conf:
                    return cls.from_dict(postfix_conf)
            except Exception as exc:
                logger.warning("[PostfixProvider] Impossible de lire mail_conf : %s", exc)

        path_mail = join_paths(config.PATH_DIR_CONFIG, "mail_conf.json")
        if path_exist(path_mail):
            try:
                raw = read_file(path_file=path_mail)
                conf_dict = _json.loads(raw)
                postfix_conf = conf_dict.get("postfix")
                if postfix_conf:
                    return cls.from_dict(postfix_conf)
            except Exception as exc:
                logger.warning(
                    "[PostfixProvider] Impossible de lire mail_conf.json : %s — "
                    "utilisation des valeurs par défaut.",
                    exc,
                )

        # Fallback : localhost:25 par défaut
        logger.info(
            "[PostfixProvider] Aucune configuration Postfix trouvée — "
            "utilisation de %s:%d.",
            _POSTFIX_DEFAULT_HOST,
            _POSTFIX_DEFAULT_PORT,
        )
        return cls()
