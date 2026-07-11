"""
core/mail/enums.py
==================
Énumérations partagées du système d'envoi d'e-mails de MELODI.
"""

from __future__ import annotations

from enum import Enum


class MailPriority(Enum):
    """
    Priorité d'un e-mail sortant.

    Cette valeur est transmise via l'en-tête ``X-Priority`` du message MIME.

    Valeurs
    -------
    LOW    : Priorité basse  (X-Priority: 5)
    NORMAL : Priorité normale (X-Priority: 3, valeur par défaut)
    HIGH   : Priorité haute  (X-Priority: 1)
    URGENT : Priorité urgente (X-Priority: 1, marqué comme important)

    Exemples
    --------
    >>> from core.mail.enums import MailPriority
    >>> MailPriority.HIGH.value
    'high'
    """

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    def to_x_priority(self) -> str:
        """
        Retourne la valeur numérique RFC 2156 de l'en-tête ``X-Priority``.

        Returns
        -------
        str
            '5' (low), '3' (normal), '1' (high), '1' (urgent).
        """
        _map: dict[MailPriority, str] = {
            MailPriority.LOW: "5",
            MailPriority.NORMAL: "3",
            MailPriority.HIGH: "1",
            MailPriority.URGENT: "1",
        }
        return _map[self]

    def to_importance(self) -> str:
        """
        Retourne la valeur de l'en-tête ``Importance`` (low / normal / high).

        Returns
        -------
        str
            'low', 'normal' ou 'high'.
        """
        _map: dict[MailPriority, str] = {
            MailPriority.LOW: "low",
            MailPriority.NORMAL: "normal",
            MailPriority.HIGH: "high",
            MailPriority.URGENT: "high",
        }
        return _map[self]
