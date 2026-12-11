from __future__ import annotations

from typing import Any


class MelodiError(Exception):
    """
    Exception de base universelle de MELODI.

    Tout module indépendant devrait utiliser cette hiérarchie pour distinguer
    clairement les erreurs métier attendues (non-reportables) des anomalies
    techniques ou d'intégration devant être suivies en production.
    """

    code: str = "core.unknown_error"
    http_status: int = 500
    severity: str = "error"  # debug | info | warning | error | critical
    reportable: bool = True
    user_message: str | None = None

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        http_status: int | None = None,
        severity: str | None = None,
        reportable: bool | None = None,
        user_message: str | None = None,
        context: dict[str, Any] | None = None,
        module: str | None = None,
    ):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        if severity is not None:
            self.severity = severity
        if reportable is not None:
            self.reportable = reportable
        if user_message is not None:
            self.user_message = user_message
        self.context: dict[str, Any] = dict(context) if isinstance(context, dict) else {}
        self.module = module


class MelodiBusinessError(MelodiError):
    """
    Erreur métier attendue (ex: solde insuffisant, facture déjà validée,
    transition d'état refusée). N'est jamais remontée au bug tracker.
    """

    code = "core.business_error"
    http_status = 400
    severity = "warning"
    reportable = False


class MelodiTechnicalError(MelodiError):
    """
    Défaillance technique interne devant être capturée et suivie en production.
    """

    code = "core.technical_error"
    http_status = 500
    severity = "error"
    reportable = True


class MelodiIntegrationError(MelodiError):
    """
    Erreur survenue lors d'une intégration externe ou inter-module
    (timeout, contrat cassé, réponse invalide d'un prestataire).
    """

    code = "core.integration_error"
    http_status = 502
    severity = "error"
    reportable = True
