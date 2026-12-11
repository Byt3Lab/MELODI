from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ErrorSeverity(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ErrorSource(str, Enum):
    HTTP = "http"
    API = "api"
    TASK = "task"
    HOOK = "hook"
    FRONTEND = "frontend"
    MANUAL = "manual"
    INTERNAL = "internal"


@dataclass
class ErrorEvent:
    """Représentation normalisée, nettoyée et dédupliquable d'un événement d'erreur."""

    error_id: str
    fingerprint: str
    source: str
    severity: str
    module_slug: str
    module_version: str
    core_version: str
    error_code: str
    exception_type: str
    message: str
    stacktrace: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_payload(self) -> dict[str, Any]:
        return {
            "error_id": self.error_id,
            "fingerprint": self.fingerprint,
            "source": self.source,
            "severity": self.severity,
            "module_slug": self.module_slug,
            "module_version": self.module_version,
            "core_version": self.core_version,
            "error_code": self.error_code,
            "exception_type": self.exception_type,
            "message": self.message,
            "stacktrace": self.stacktrace,
            "context": self.context,
            "tags": self.tags,
            "occurred_at": self.occurred_at.isoformat(),
        }
