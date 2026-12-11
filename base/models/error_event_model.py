from __future__ import annotations

from datetime import datetime, timezone
from core.orm.model import BaseModel, Mapped, mapped_column, String, DateTime, Text, Integer
from ..config import BaseTables


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ErrorEventModel(BaseModel):
    """
    Journal local dédupliqué (par fingerprint) des bugs/erreurs capturés sur l'instance.
    Sert à la fois de vue d'administration locale (visualisation, gestion, suppression/purge)
    et d'outbox asynchrone pour la remontée périodique (15-30j aléatoire) ou manuelle vers MELODI Hub.
    """

    __tablename__ = BaseTables.ERROR_EVENTS

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    error_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="internal", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="error", index=True, nullable=False)
    module_slug: Mapped[str] = mapped_column(String(100), default="core", index=True, nullable=False)
    module_version: Mapped[str] = mapped_column(String(50), default="0.0.0", nullable=False)
    core_version: Mapped[str] = mapped_column(String(50), default="0.0.0", nullable=False)
    error_code: Mapped[str] = mapped_column(String(150), default="core.unknown_error", nullable=False)
    exception_type: Mapped[str] = mapped_column(String(150), default="Exception", nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stacktrace: Mapped[str] = mapped_column(Text, default="", nullable=False)
    context_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    tags_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    occurrences_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unsynced_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    storage_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, index=True, nullable=False)
    sync_status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)  # pending | synced | failed | ignored
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sync_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
