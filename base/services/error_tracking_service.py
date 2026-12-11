from __future__ import annotations

import asyncio
import json
import os
import platform
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import delete, func, or_, select

from core.error_tracking import ErrorEvent
from core.service import Service
from core.utils import is_docker
from base.models.error_event_model import ErrorEventModel
from base.repositories.setting_repository import SettingRepository
from base.services.hub_client_service import HubClientService
from base.services.telemetry_service import TelemetryService


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    try:
        dt = datetime.fromisoformat(str(raw).strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _estimate_bytes(*parts: str | None) -> int:
    total = 256  # overhead colonnes fixes
    for p in parts:
        if p:
            total += len(str(p).encode("utf-8", errors="ignore"))
    return total


class ErrorTrackingService(Service):
    """
    Service local de persistance, gestion admin et remontée asynchrone vers MELODI Hub
    des bugs/erreurs capturés par `core.error_tracking`.

    Règles clés de protection des serveurs Hub :
    - Envoi automatique espacé aléatoirement entre 15 et 30 jours (`INTERVAL_MIN_DAYS`..`INTERVAL_MAX_DAYS`).
    - Aucun appel réseau au Hub si aucun bug en attente n'est répertorié localement.
    - Envoi manuel disponible dans l'administration dès qu'il existe au moins un bug en attente.
    - L'administrateur peut consulter, filtrer, ignorer, supprimer ou purger les erreurs locales
      pour libérer l'espace de stockage.
    """

    SCHEMA_VERSION = "1.0"
    STARTUP_JITTER_MIN_SECONDS = 60
    STARTUP_JITTER_MAX_SECONDS = 180
    INTERVAL_MIN_DAYS = 15
    INTERVAL_MAX_DAYS = 30
    RETRY_MIN_HOURS = 12
    RETRY_MAX_HOURS = 24
    SCHEDULER_POLL_SECONDS = 3600
    MAX_BATCH_SIZE = 100

    SETTING_ENABLED = "error_tracking_enabled"
    SETTING_AUTO_SYNC = "error_tracking_auto_sync"
    SETTING_LAST_SENT_AT = "error_tracking_last_sent_at"
    SETTING_NEXT_SEND_AT = "error_tracking_next_send_at"
    SETTING_LAST_STATUS = "error_tracking_last_status"
    SETTING_LAST_ERROR = "error_tracking_last_error"

    VALID_SYNC_STATUSES = ("pending", "synced", "failed", "ignored")

    def _repo(self) -> SettingRepository:
        return SettingRepository(self.module)

    async def is_enabled(self) -> bool:
        raw = await self._repo().get_setting(self.SETTING_ENABLED, "true")
        return str(raw).strip().lower() not in ("false", "0", "no", "off")

    async def set_enabled(self, enabled: bool) -> bool:
        await self._repo().set_setting(self.SETTING_ENABLED, "true" if enabled else "false")
        tracker = getattr(self.app, "error_tracker", None)
        if tracker is not None:
            tracker.set_enabled(bool(enabled))
        if not enabled:
            await self._repo().set_setting(self.SETTING_LAST_STATUS, "disabled")
        return bool(enabled)

    async def is_auto_sync_enabled(self) -> bool:
        raw = await self._repo().get_setting(self.SETTING_AUTO_SYNC, "true")
        return str(raw).strip().lower() not in ("false", "0", "no", "off")

    async def set_auto_sync_enabled(self, enabled: bool) -> bool:
        await self._repo().set_setting(self.SETTING_AUTO_SYNC, "true" if enabled else "false")
        return bool(enabled)

    async def get_instance_uuid(self) -> str:
        return await TelemetryService(self.module).get_instance_uuid()

    @classmethod
    def compute_next_send_at(
        cls,
        now: datetime | None = None,
        min_days: int | None = None,
        max_days: int | None = None,
    ) -> datetime:
        """Calcule la prochaine fenêtre d'envoi automatique aléatoire entre 15 et 30 jours."""
        ref = now or _utc_now()
        lo = (min_days if min_days is not None else cls.INTERVAL_MIN_DAYS) * 86400
        hi = (max_days if max_days is not None else cls.INTERVAL_MAX_DAYS) * 86400
        if hi < lo:
            hi = lo
        delay_seconds = random.randint(lo, hi)
        return ref + timedelta(seconds=delay_seconds)

    @classmethod
    def compute_retry_send_at(cls, now: datetime | None = None) -> datetime:
        ref = now or _utc_now()
        delay_seconds = random.randint(cls.RETRY_MIN_HOURS * 3600, cls.RETRY_MAX_HOURS * 3600)
        return ref + timedelta(seconds=delay_seconds)

    def is_dev_mode(self) -> bool:
        return TelemetryService(self.module).is_dev_mode()

    def is_local_mode(self) -> bool:
        return TelemetryService(self.module).is_local_mode()

    def get_block_reason(self) -> str | None:
        if self.is_dev_mode():
            return "Envoi au Hub désactivé automatiquement en mode développement (dev/debug)."
        if self.is_local_mode():
            return "Envoi direct vers le Hub désactivé : cette instance fonctionne en mode local."
        return None

    async def is_send_due(self, now: datetime | None = None) -> bool:
        if self.get_block_reason() is not None:
            return False
        if not await self.is_enabled() or not await self.is_auto_sync_enabled():
            return False
        ref = now or _utc_now()
        repo = self._repo()
        next_send = _parse_iso(await repo.get_setting(self.SETTING_NEXT_SEND_AT))
        if next_send is None:
            # Première exécution : on initialise une fenêtre aléatoire 15-30j si jamais encore envoyée,
            # ou on considère due uniquement si last_sent_at est absent ET des bugs existent.
            last_sent = _parse_iso(await repo.get_setting(self.SETTING_LAST_SENT_AT))
            return last_sent is None
        return ref >= next_send

    # ------------------------------------------------------------------
    # Sink local appelé par app.error_tracker
    # ------------------------------------------------------------------

    async def record_event(self, event: ErrorEvent) -> dict[str, Any]:
        """Persiste ou déduplique localement un ErrorEvent par fingerprint."""
        ctx_str = json.dumps(event.context or {}, ensure_ascii=False, default=str)
        tags_str = json.dumps(event.tags or {}, ensure_ascii=False, default=str)
        size_bytes = _estimate_bytes(event.message, event.stacktrace, ctx_str, tags_str, event.error_code)
        now = event.occurred_at or _utc_now()

        async with self.app.db.get_session() as session:
            stmt = select(ErrorEventModel).where(ErrorEventModel.fingerprint == event.fingerprint)
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()

            if existing is not None:
                existing.error_id = event.error_id
                existing.module_version = event.module_version or existing.module_version
                existing.core_version = event.core_version or existing.core_version
                existing.severity = event.severity or existing.severity
                existing.message = event.message
                if event.stacktrace:
                    existing.stacktrace = event.stacktrace
                existing.context_json = ctx_str
                existing.tags_json = tags_str
                existing.storage_bytes = size_bytes
                existing.occurrences_count = int(existing.occurrences_count or 0) + 1
                existing.last_seen_at = now
                if existing.sync_status != "ignored":
                    existing.unsynced_count = int(existing.unsynced_count or 0) + 1
                    existing.sync_status = "pending"
                await session.commit()
                return self.event_to_dict(existing, include_details=False)

            row = ErrorEventModel(
                id=str(uuid.uuid4()),
                error_id=event.error_id,
                fingerprint=event.fingerprint,
                source=event.source,
                severity=event.severity,
                module_slug=event.module_slug,
                module_version=event.module_version,
                core_version=event.core_version,
                error_code=event.error_code,
                exception_type=event.exception_type,
                message=event.message,
                stacktrace=event.stacktrace,
                context_json=ctx_str,
                tags_json=tags_str,
                occurrences_count=1,
                unsynced_count=1,
                storage_bytes=size_bytes,
                first_seen_at=now,
                last_seen_at=now,
                sync_status="pending",
                sync_attempts=0,
            )
            session.add(row)
            await session.commit()
            return self.event_to_dict(row, include_details=False)

    # ------------------------------------------------------------------
    # Consultation & gestion administrateur
    # ------------------------------------------------------------------

    @staticmethod
    def _safe_json_loads(raw: str | None) -> dict[str, Any]:
        if not raw:
            return {}
        try:
            val = json.loads(raw)
            return val if isinstance(val, dict) else {}
        except Exception:
            return {}

    @classmethod
    def event_to_dict(cls, row: ErrorEventModel, include_details: bool = False) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": row.id,
            "error_id": row.error_id,
            "fingerprint": row.fingerprint,
            "source": row.source,
            "severity": row.severity,
            "module_slug": row.module_slug,
            "module_version": row.module_version,
            "core_version": row.core_version,
            "error_code": row.error_code,
            "exception_type": row.exception_type,
            "message": row.message,
            "occurrences_count": int(row.occurrences_count or 0),
            "unsynced_count": int(row.unsynced_count or 0),
            "storage_bytes": int(row.storage_bytes or 0),
            "first_seen_at": row.first_seen_at.isoformat() if row.first_seen_at else None,
            "last_seen_at": row.last_seen_at.isoformat() if row.last_seen_at else None,
            "sync_status": row.sync_status,
            "last_synced_at": row.last_synced_at.isoformat() if row.last_synced_at else None,
            "sync_attempts": int(row.sync_attempts or 0),
            "last_sync_error": row.last_sync_error or "",
        }
        if include_details:
            data["stacktrace"] = row.stacktrace or ""
            data["context"] = cls._safe_json_loads(row.context_json)
            data["tags"] = cls._safe_json_loads(row.tags_json)
        return data

    async def get_stats(self) -> dict[str, Any]:
        async with self.app.db.get_session() as session:
            total_res = await session.execute(
                select(
                    func.count(ErrorEventModel.id),
                    func.coalesce(func.sum(ErrorEventModel.occurrences_count), 0),
                    func.coalesce(func.sum(ErrorEventModel.storage_bytes), 0),
                )
            )
            total_issues, total_occurrences, storage_bytes = total_res.one()

            pending_res = await session.execute(
                select(func.count(ErrorEventModel.id)).where(
                    ErrorEventModel.sync_status.in_(("pending", "failed")),
                    ErrorEventModel.unsynced_count > 0,
                )
            )
            pending_count = int(pending_res.scalar() or 0)

            synced_res = await session.execute(
                select(func.count(ErrorEventModel.id)).where(ErrorEventModel.sync_status == "synced")
            )
            synced_count = int(synced_res.scalar() or 0)

            ignored_res = await session.execute(
                select(func.count(ErrorEventModel.id)).where(ErrorEventModel.sync_status == "ignored")
            )
            ignored_count = int(ignored_res.scalar() or 0)

            mods_res = await session.execute(
                select(ErrorEventModel.module_slug).distinct().order_by(ErrorEventModel.module_slug.asc())
            )
            modules = [r[0] for r in mods_res.all() if r[0]]

        return {
            "total_issues": int(total_issues or 0),
            "total_occurrences": int(total_occurrences or 0),
            "pending_count": pending_count,
            "synced_count": synced_count,
            "ignored_count": ignored_count,
            "storage_bytes": int(storage_bytes or 0),
            "modules": modules,
        }

    async def list_events(
        self,
        *,
        module_slug: str | None = None,
        severity: str | None = None,
        sync_status: str | None = None,
        source: str | None = None,
        query: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit or 50), 200))
        offset = max(0, int(offset or 0))

        stmt = select(ErrorEventModel).order_by(ErrorEventModel.last_seen_at.desc())
        count_stmt = select(func.count(ErrorEventModel.id))

        filters = []
        if module_slug and module_slug != "all":
            filters.append(ErrorEventModel.module_slug == module_slug.strip())
        if severity and severity != "all":
            filters.append(ErrorEventModel.severity == severity.strip())
        if sync_status and sync_status != "all":
            filters.append(ErrorEventModel.sync_status == sync_status.strip())
        if source and source != "all":
            filters.append(ErrorEventModel.source == source.strip())
        if query and query.strip():
            q = f"%{query.strip()}%"
            filters.append(
                or_(
                    ErrorEventModel.error_id.ilike(q),
                    ErrorEventModel.fingerprint.ilike(q),
                    ErrorEventModel.error_code.ilike(q),
                    ErrorEventModel.exception_type.ilike(q),
                    ErrorEventModel.message.ilike(q),
                    ErrorEventModel.module_slug.ilike(q),
                )
            )

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        async with self.app.db.get_session() as session:
            total_filtered = int((await session.execute(count_stmt)).scalar() or 0)
            rows = list((await session.execute(stmt.limit(limit).offset(offset))).scalars().all())

        stats = await self.get_stats()
        return {
            "items": [self.event_to_dict(r, include_details=False) for r in rows],
            "total": total_filtered,
            "limit": limit,
            "offset": offset,
            "stats": stats,
        }

    async def get_event(self, event_id: str) -> dict[str, Any] | None:
        async with self.app.db.get_session() as session:
            row = await session.get(ErrorEventModel, event_id)
            if row is None:
                # Fallback recherche par error_id court (ERR-XXXX)
                res = await session.execute(
                    select(ErrorEventModel).where(ErrorEventModel.error_id == event_id)
                )
                row = res.scalar_one_or_none()
            if row is None:
                return None
            return self.event_to_dict(row, include_details=True)

    async def update_event_status(self, event_id: str, new_status: str) -> dict[str, Any] | None:
        status_clean = str(new_status or "").strip().lower()
        if status_clean not in self.VALID_SYNC_STATUSES:
            raise ValueError(f"Statut invalide '{new_status}'. Valeurs autorisées : {', '.join(self.VALID_SYNC_STATUSES)}.")

        async with self.app.db.get_session() as session:
            row = await session.get(ErrorEventModel, event_id)
            if row is None:
                return None
            row.sync_status = status_clean
            if status_clean == "pending" and int(row.unsynced_count or 0) == 0:
                row.unsynced_count = 1
            elif status_clean == "ignored":
                row.unsynced_count = 0
            await session.commit()
            return self.event_to_dict(row, include_details=False)

    async def delete_event(self, event_id: str) -> dict[str, Any]:
        async with self.app.db.get_session() as session:
            row = await session.get(ErrorEventModel, event_id)
            if row is None:
                return {"deleted": False, "freed_bytes": 0}
            freed = int(row.storage_bytes or 0)
            await session.delete(row)
            await session.commit()
            return {"deleted": True, "freed_bytes": freed}

    async def purge_events(
        self,
        *,
        mode: str = "synced",
        older_than_days: int = 30,
    ) -> dict[str, Any]:
        """
        Libère l'espace de stockage local en supprimant des erreurs selon le mode :
        - 'synced' : supprime toutes les erreurs déjà transmises au Hub
        - 'ignored' : supprime toutes les erreurs ignorées
        - 'older_than' : supprime les erreurs dont last_seen_at > older_than_days jours
        - 'all' : vide l'intégralité du journal d'erreurs local
        """
        mode_clean = str(mode or "synced").strip().lower()
        if mode_clean not in ("synced", "ignored", "older_than", "all"):
            raise ValueError("Mode de purge invalide (attendu: synced, ignored, older_than, all).")

        where_clause = None
        if mode_clean == "synced":
            where_clause = ErrorEventModel.sync_status == "synced"
        elif mode_clean == "ignored":
            where_clause = ErrorEventModel.sync_status == "ignored"
        elif mode_clean == "older_than":
            days = max(1, int(older_than_days or 30))
            cutoff = _utc_now() - timedelta(days=days)
            where_clause = ErrorEventModel.last_seen_at < cutoff

        async with self.app.db.get_session() as session:
            stat_stmt = select(
                func.count(ErrorEventModel.id),
                func.coalesce(func.sum(ErrorEventModel.storage_bytes), 0),
            )
            del_stmt = delete(ErrorEventModel)
            if where_clause is not None:
                stat_stmt = stat_stmt.where(where_clause)
                del_stmt = del_stmt.where(where_clause)

            count_val, bytes_val = (await session.execute(stat_stmt)).one()
            await session.execute(del_stmt)
            await session.commit()

        return {
            "mode": mode_clean,
            "deleted_count": int(count_val or 0),
            "freed_bytes": int(bytes_val or 0),
        }

    # ------------------------------------------------------------------
    # Statut & Synchronisation vers MELODI Hub (15-30j aléatoire + manuel)
    # ------------------------------------------------------------------

    async def get_sync_status(self) -> dict[str, Any]:
        repo = self._repo()
        hub_client = HubClientService(self.module)
        stats = await self.get_stats()
        block_reason = self.get_block_reason()
        pending_count = stats["pending_count"]

        can_send_now = True
        send_disabled_reason = ""
        if block_reason:
            can_send_now = False
            send_disabled_reason = block_reason
        elif pending_count == 0:
            can_send_now = False
            send_disabled_reason = "Aucun bug en attente d'envoi : aucun rapport n'est nécessaire."

        return {
            "enabled": await self.is_enabled(),
            "auto_sync": await self.is_auto_sync_enabled(),
            "instance_uuid": await self.get_instance_uuid(),
            "hub_url": await hub_client.get_hub_url(),
            "last_sent_at": await repo.get_setting(self.SETTING_LAST_SENT_AT, ""),
            "next_send_at": await repo.get_setting(self.SETTING_NEXT_SEND_AT, ""),
            "last_status": await repo.get_setting(self.SETTING_LAST_STATUS, "never"),
            "last_error": await repo.get_setting(self.SETTING_LAST_ERROR, ""),
            "is_dev_mode": self.is_dev_mode(),
            "is_local_mode": self.is_local_mode(),
            "blocked_reason": block_reason or "",
            "can_send_now": can_send_now,
            "send_disabled_reason": send_disabled_reason,
            "interval_min_days": self.INTERVAL_MIN_DAYS,
            "interval_max_days": self.INTERVAL_MAX_DAYS,
            "stats": stats,
        }

    async def _fetch_pending_rows(self, limit: int | None = None) -> list[ErrorEventModel]:
        batch_limit = limit or self.MAX_BATCH_SIZE
        async with self.app.db.get_session() as session:
            stmt = (
                select(ErrorEventModel)
                .where(
                    ErrorEventModel.sync_status.in_(("pending", "failed")),
                    ErrorEventModel.unsynced_count > 0,
                )
                .order_by(ErrorEventModel.last_seen_at.desc())
                .limit(batch_limit)
            )
            return list((await session.execute(stmt)).scalars().all())

    async def build_ingest_payload(self, rows: list[ErrorEventModel]) -> dict[str, Any]:
        instance_uuid = await self.get_instance_uuid()
        core_version = "2.0.0"
        mm = getattr(self.app, "module_manager", None)
        if mm is not None and hasattr(mm, "get_module_infos"):
            try:
                base_infos = mm.get_module_infos("base") or {}
                if base_infos.get("version"):
                    core_version = str(base_infos["version"])
            except Exception:
                pass

        events_payload = []
        for r in rows:
            events_payload.append({
                "fingerprint": r.fingerprint,
                "error_id": r.error_id,
                "source": r.source,
                "severity": r.severity,
                "module_slug": r.module_slug,
                "module_version": r.module_version,
                "core_version": r.core_version or core_version,
                "error_code": r.error_code,
                "exception_type": r.exception_type,
                "message": r.message,
                "stacktrace": r.stacktrace,
                "context": self._safe_json_loads(r.context_json),
                "tags": self._safe_json_loads(r.tags_json),
                "occurrences_count": int(r.unsynced_count or 1),
                "first_seen_at": r.first_seen_at.isoformat() if r.first_seen_at else None,
                "last_seen_at": r.last_seen_at.isoformat() if r.last_seen_at else None,
            })

        return {
            "schema_version": self.SCHEMA_VERSION,
            "instance_uuid": instance_uuid,
            "core_version": core_version,
            "environment": {
                "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
                "os": platform.system(),
                "is_docker": bool(is_docker(self.app)),
            },
            "events": events_payload,
        }

    async def send_pending_to_hub(
        self,
        *,
        manual: bool = False,
        ignore_block: bool = False,
    ) -> dict[str, Any]:
        """
        Envoie les erreurs locales en attente vers MELODI Hub (`POST /api/melodi_hub/v1/bugs/ingest`).

        Garanties :
        - Si aucune erreur n'est en attente, aucun appel réseau n'est effectué vers le Hub.
        - Après un envoi réussi, replanifie `next_send_at` aléatoirement entre 15 et 30 jours.
        """
        repo = self._repo()

        if not ignore_block:
            block_reason = self.get_block_reason()
            if block_reason is not None:
                return {"status": "blocked", "reason": block_reason, "sent_count": 0}

        if not manual:
            if not await self.is_enabled() or not await self.is_auto_sync_enabled():
                return {"status": "disabled", "reason": "Suivi ou synchronisation automatique désactivé.", "sent_count": 0}
            if not await self.is_send_due():
                return {"status": "not_due", "reason": "Fenêtre d'envoi aléatoire (15-30j) non atteinte.", "sent_count": 0}

        pending_rows = await self._fetch_pending_rows(limit=self.MAX_BATCH_SIZE)
        if not pending_rows:
            # Règle métier : pas besoin d'envoyer un rapport au Hub s'il n'y a aucun tracking répertorié !
            await repo.set_setting(self.SETTING_LAST_STATUS, "skipped_empty")
            await repo.set_setting(self.SETTING_LAST_ERROR, "")
            return {
                "status": "skipped",
                "reason": "Aucun bug en attente répertorié localement. Aucun appel envoyé au Hub.",
                "sent_count": 0,
            }

        payload = await self.build_ingest_payload(pending_rows)
        hub_client = HubClientService(self.module)
        hub_url = await hub_client.get_hub_url()
        endpoint = f"{hub_url}/api/melodi_hub/v1/bugs/ingest"
        headers = await hub_client.get_auth_headers()
        now = _utc_now()

        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, headers=headers) as client:
                res = await client.post(endpoint, json=payload)

            if res.status_code in (200, 201):
                body = {}
                try:
                    body = res.json()
                except Exception:
                    body = {}

                sent_ids = [r.id for r in pending_rows]
                async with self.app.db.get_session() as session:
                    rows_res = await session.execute(
                        select(ErrorEventModel).where(ErrorEventModel.id.in_(sent_ids))
                    )
                    for row in rows_res.scalars().all():
                        row.sync_status = "synced"
                        row.unsynced_count = 0
                        row.last_synced_at = now
                        row.sync_attempts = 0
                        row.last_sync_error = None
                    await session.commit()

                next_send = self.compute_next_send_at(now=now)
                await repo.set_setting(self.SETTING_LAST_SENT_AT, now.isoformat())
                await repo.set_setting(self.SETTING_NEXT_SEND_AT, next_send.isoformat())
                await repo.set_setting(self.SETTING_LAST_STATUS, "success")
                await repo.set_setting(self.SETTING_LAST_ERROR, "")
                return {
                    "status": "ok",
                    "sent_count": len(sent_ids),
                    "next_send_at": next_send.isoformat(),
                    "hub_response": body,
                }

            err_msg = f"Hub a renvoyé HTTP {res.status_code}"
        except Exception as e:
            err_msg = f"Erreur réseau vers le Hub : {e}"

        # Échec : marquer les rows en 'failed' et planifier retry
        failed_ids = [r.id for r in pending_rows]
        async with self.app.db.get_session() as session:
            rows_res = await session.execute(
                select(ErrorEventModel).where(ErrorEventModel.id.in_(failed_ids))
            )
            for row in rows_res.scalars().all():
                row.sync_status = "failed"
                row.sync_attempts = int(row.sync_attempts or 0) + 1
                row.last_sync_error = err_msg[:500]
            await session.commit()

        retry_at = self.compute_retry_send_at(now=now)
        await repo.set_setting(self.SETTING_NEXT_SEND_AT, retry_at.isoformat())
        await repo.set_setting(self.SETTING_LAST_STATUS, "error")
        await repo.set_setting(self.SETTING_LAST_ERROR, err_msg[:500])
        return {
            "status": "error",
            "error": err_msg,
            "sent_count": 0,
            "retry_at": retry_at.isoformat(),
        }

    async def run_scheduler_loop(self) -> None:
        """
        Tâche de fond asynchrone (démarrée au serving) qui vérifie périodiquement
        si la fenêtre aléatoire 15-30j est atteinte et si des bugs sont en attente.
        """
        jitter = random.randint(self.STARTUP_JITTER_MIN_SECONDS, self.STARTUP_JITTER_MAX_SECONDS)
        await asyncio.sleep(jitter)
        while True:
            try:
                if await self.is_send_due():
                    await self.send_pending_to_hub(manual=False)
            except asyncio.CancelledError:
                break
            except Exception:
                pass
            await asyncio.sleep(self.SCHEDULER_POLL_SECONDS)
