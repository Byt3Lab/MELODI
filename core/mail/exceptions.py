"""
core/mail/exceptions.py
=======================
Hiérarchie d'exceptions typées du système d'envoi d'e-mails de MELODI.

Toutes les exceptions métier du package ``core.mail`` héritent de
:class:`MailException` afin de permettre un ``except MailException`` global
tout en autorisant une gestion fine par type d'erreur.
"""

from __future__ import annotations


class MailException(Exception):
    """
    Exception racine du système d'envoi d'e-mails.

    Toutes les exceptions spécifiques héritent de cette classe.
    Ne jamais lever cette classe directement — utiliser une sous-classe.

    Parameters
    ----------
    message : str
        Description humaine de l'erreur.
    original : BaseException | None
        Exception Python originale capturée, le cas échéant.
    """

    def __init__(self, message: str, original: BaseException | None = None) -> None:
        super().__init__(message)
        self.original = original

    def __str__(self) -> str:  # noqa: D105
        base = super().__str__()
        if self.original:
            return f"{base} (cause : {type(self.original).__name__}: {self.original})"
        return base


# --------------------------------------------------------------------------- #
#  Sous-classes spécialisées                                                   #
# --------------------------------------------------------------------------- #


class ConnectionException(MailException):
    """
    Levée lorsque la connexion au serveur de messagerie échoue ou est perdue.

    Cas typiques :
    - serveur SMTP inaccessible (timeout, refus de connexion)
    - perte de la connexion persistante en cours d'envoi
    - TLS/SSL non négociable

    Parameters
    ----------
    message : str
        Description de l'erreur de connexion.
    original : BaseException | None
        Exception réseau ou smtplib originale.
    """


class AuthenticationException(MailException):
    """
    Levée lorsque l'authentification auprès du serveur de messagerie échoue.

    Cas typiques :
    - identifiants SMTP incorrects
    - compte bloqué ou révoqué
    - mécanisme d'authentification non supporté

    Parameters
    ----------
    message : str
        Description de l'échec d'authentification.
    original : BaseException | None
        Exception smtplib ou boto3 originale.

    .. warning::
        Ne jamais inclure le mot de passe dans le ``message``.
    """


class InvalidRecipientException(MailException):
    """
    Levée lorsqu'une adresse e-mail destinataire est invalide ou rejetée.

    Cas typiques :
    - adresse syntaxiquement incorrecte (avant envoi, validation locale)
    - destinataire refusé par le serveur SMTP (code 5xx)

    Parameters
    ----------
    message : str
        Description de l'erreur de destinataire.
    recipient : str | None
        Adresse e-mail problématique, le cas échéant.
    original : BaseException | None
        Exception originale.
    """

    def __init__(
        self,
        message: str,
        recipient: str | None = None,
        original: BaseException | None = None,
    ) -> None:
        super().__init__(message, original)
        self.recipient = recipient

    def __str__(self) -> str:  # noqa: D105
        base = super().__str__()
        if self.recipient:
            return f"{base} [destinataire : {self.recipient}]"
        return base


class SendException(MailException):
    """
    Levée lorsque l'envoi d'un e-mail échoue après connexion et authentification.

    Cas typiques :
    - erreur SMTP lors de l'envoi (DATA, RCPT TO rejeté)
    - erreur réseau en cours de transmission
    - quota d'envoi dépassé côté provider

    Parameters
    ----------
    message : str
        Description de l'échec d'envoi.
    original : BaseException | None
        Exception smtplib ou boto3 originale.
    """


class AttachmentException(MailException):
    """
    Levée lorsqu'une pièce jointe est invalide ou ne peut pas être lue.

    Cas typiques :
    - fichier introuvable sur le disque
    - permissions insuffisantes
    - type MIME non déterminable
    - contenu binaire corrompu

    Parameters
    ----------
    message : str
        Description de l'erreur de pièce jointe.
    filename : str | None
        Nom du fichier problématique, le cas échéant.
    original : BaseException | None
        Exception originale (IOError, OSError…).
    """

    def __init__(
        self,
        message: str,
        filename: str | None = None,
        original: BaseException | None = None,
    ) -> None:
        super().__init__(message, original)
        self.filename = filename

    def __str__(self) -> str:  # noqa: D105
        base = super().__str__()
        if self.filename:
            return f"{base} [fichier : {self.filename}]"
        return base
