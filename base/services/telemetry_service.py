from __future__ import annotations

import asyncio
import os
import platform
import random
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import psutil
from sqlalchemy import text

from core.module.module_manager import ModuleManager
from core.service import Service
from core.utils import is_docker
from base.repositories.setting_repository import SettingRepository
from base.services.hub_client_service import HubClientService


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


class TelemetryService(Service):
    """
    Collecte et envoie périodiquement des statistiques techniques anonymisées
    (zéro PII, zéro donnée métier) vers MELODI Hub.

    Planification :
    - Activée par défaut (opt-out via base_settings['telemetry_enabled']).
    - Premier envoi après le démarrage (jitter aléatoire de 30 à 120s).
    - Envois suivants espacés aléatoirement entre 2 et 7 jours (persisté dans
      base_settings['telemetry_next_send_at']) afin d'éviter toute surcharge du Hub.
    - Envoi manuel immédiat disponible depuis les paramètres Hub.
    """

    SCHEMA_VERSION = "1.0"
    STARTUP_JITTER_MIN_SECONDS = 30
    STARTUP_JITTER_MAX_SECONDS = 120
    INTERVAL_MIN_DAYS = 2
    INTERVAL_MAX_DAYS = 7
    RETRY_MIN_HOURS = 6
    RETRY_MAX_HOURS = 24
    SCHEDULER_POLL_SECONDS = 3600

    SETTING_ENABLED = "telemetry_enabled"
    SETTING_LAST_SENT_AT = "telemetry_last_sent_at"
    SETTING_NEXT_SEND_AT = "telemetry_next_send_at"
    SETTING_LAST_STATUS = "telemetry_last_status"
    SETTING_LAST_ERROR = "telemetry_last_error"

    def _repo(self) -> SettingRepository:
        return SettingRepository(self.module)

    async def is_enabled(self) -> bool:
        raw = await self._repo().get_setting(self.SETTING_ENABLED, "true")
        return str(raw).strip().lower() not in ("false", "0", "no", "off")

    async def set_enabled(self, enabled: bool) -> bool:
        await self._repo().set_setting(self.SETTING_ENABLED, "true" if enabled else "false")
        if not enabled:
            await self._repo().set_setting(self.SETTING_LAST_STATUS, "disabled")
        return enabled

    async def get_instance_uuid(self) -> str:
        repo = self._repo()
        current = await repo.get_setting("instance_uuid")
        if current and str(current).strip():
            return str(current).strip()
        new_uuid = str(uuid.uuid4())
        await repo.set_setting("instance_uuid", new_uuid)
        return new_uuid

    @classmethod
    def compute_next_send_at(
        cls,
        now: datetime | None = None,
        min_days: int | None = None,
        max_days: int | None = None,
    ) -> datetime:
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
        running_cfg = getattr(self.app, "running_config", None)
        if isinstance(running_cfg, dict):
            env_val = str(running_cfg.get("env") or "").strip().lower()
            if env_val in ("dev", "development", "local_dev"):
                return True
            if running_cfg.get("debug") is True:
                return True
        server_obj = getattr(self.app, "server", None)
        quart_app = getattr(server_obj, "app", None)
        if getattr(quart_app, "debug", False) is True:
            return True
        env_os = str(os.environ.get("MELODI_ENV") or "").strip().lower()
        if env_os in ("dev", "development"):
            return True
        return False

    def is_local_mode(self) -> bool:
        cfg = getattr(self.app, "config", None)
        server_mode = str(getattr(cfg, "SERVER_MODE", "") or "").strip().lower()
        dist_mode = str(getattr(cfg, "TYPE_DISTRIBUTION", "") or "").strip().lower()
        local_node_id = str(getattr(cfg, "LOCAL_NODE_ID", "") or "").strip()
        return server_mode == "local" or dist_mode == "local" or bool(local_node_id)

    def get_block_reason(self) -> str | None:
        if self.is_dev_mode():
            return "Envoi désactivé automatiquement : MELODI est lancé en mode développement (dev/debug)."
        if self.is_local_mode():
            return "Envoi direct vers le Hub désactivé : cette instance est en mode local (les statistiques sont remontées par le serveur central)."
        return None

    async def is_send_due(self, now: datetime | None = None) -> bool:
        if self.get_block_reason() is not None:
            return False
        if not await self.is_enabled():
            return False
        ref = now or _utc_now()
        repo = self._repo()
        last_sent = _parse_iso(await repo.get_setting(self.SETTING_LAST_SENT_AT))
        next_send = _parse_iso(await repo.get_setting(self.SETTING_NEXT_SEND_AT))
        if last_sent is None and next_send is None:
            return True
        if next_send is None:
            return True
        return ref >= next_send

    async def can_send_manual(self, now: datetime | None = None) -> tuple[bool, str | None]:
        block_reason = self.get_block_reason()
        if block_reason is not None:
            return False, block_reason
        ref = now or _utc_now()
        repo = self._repo()
        last_status = await repo.get_setting(self.SETTING_LAST_STATUS, "never")
        next_send = _parse_iso(await repo.get_setting(self.SETTING_NEXT_SEND_AT))
        if last_status == "success" and next_send is not None and ref < next_send:
            return False, (
                f"Les statistiques ont déjà été envoyées. "
                f"Prochain envoi autorisé à partir du {next_send.strftime('%d/%m/%Y %H:%M UTC')}."
            )
        return True, None

    async def get_status(self) -> dict[str, Any]:
        repo = self._repo()
        hub_client = HubClientService(self.module)
        can_send, cooldown_reason = await self.can_send_manual()
        block_reason = self.get_block_reason()
        return {
            "enabled": await self.is_enabled(),
            "instance_uuid": await self.get_instance_uuid(),
            "hub_url": await hub_client.get_hub_url(),
            "last_sent_at": await repo.get_setting(self.SETTING_LAST_SENT_AT, ""),
            "next_send_at": await repo.get_setting(self.SETTING_NEXT_SEND_AT, ""),
            "last_status": await repo.get_setting(self.SETTING_LAST_STATUS, "never"),
            "last_error": await repo.get_setting(self.SETTING_LAST_ERROR, ""),
            "is_dev_mode": self.is_dev_mode(),
            "is_local_mode": self.is_local_mode(),
            "blocked_reason": block_reason or "",
            "can_send_now": can_send,
            "cooldown_reason": cooldown_reason or "",
            "interval_min_days": self.INTERVAL_MIN_DAYS,
            "interval_max_days": self.INTERVAL_MAX_DAYS,
        }

    @staticmethod
    def _collect_hardware_metrics_sync() -> dict[str, Any]:
        try:
            vm = psutil.virtual_memory()
            ram_gb = round(vm.total / (1024 ** 3), 2)
        except Exception:
            ram_gb = None

        try:
            disk = psutil.disk_usage(os.getcwd())
            disk_gb = round(disk.total / (1024 ** 3), 2)
        except Exception:
            disk_gb = None

        try:
            cpu_cores = psutil.cpu_count(logical=True) or 1
        except Exception:
            cpu_cores = None

        now_ts = time.time()
        try:
            proc = psutil.Process(os.getpid())
            uptime_process = max(0, int(now_ts - proc.create_time()))
        except Exception:
            uptime_process = 0

        try:
            uptime_system = max(0, int(now_ts - psutil.boot_time()))
        except Exception:
            uptime_system = 0

        return {
            "cpu_cores_logical": cpu_cores,
            "ram_total_gb": ram_gb,
            "disk_total_gb": disk_gb,
            "uptime_process_seconds": uptime_process,
            "uptime_system_seconds": uptime_system,
        }

    async def _collect_db_and_usage_counts(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "db_version": None,
            "db_size_mb": None,
            "users_total": 0,
            "users_active": 0,
            "roles_count": 0,
            "local_instances": {
                "total": 0,
                "active": 0,
                "online_30d": 0,
                "modules": {},
            },
        }
        db = getattr(self.app, "db", None)
        if not db:
            return result

        db_provider = str(getattr(self.app.config, "DB_PROVIDER", "postgresql") or "postgresql").lower()
        try:
            from base.config import BaseTables

            async with db.get_session() as session:
                if db_provider != "sqlite":
                    try:
                        ver_res = await session.execute(text("SELECT version()"))
                        raw_ver = str(ver_res.scalar() or "")
                        result["db_version"] = raw_ver.split(",")[0][:120] if raw_ver else None
                    except Exception:
                        pass
                    try:
                        size_res = await session.execute(text("SELECT pg_database_size(current_database())"))
                        size_bytes = int(size_res.scalar() or 0)
                        result["db_size_mb"] = round(size_bytes / (1024 ** 2), 2)
                    except Exception:
                        pass
                else:
                    try:
                        ver_res = await session.execute(text("SELECT sqlite_version()"))
                        v = ver_res.scalar()
                        if v:
                            result["db_version"] = f"SQLite {v}"
                    except Exception:
                        pass

                try:
                    u_total = await session.execute(text(f"SELECT COUNT(*) FROM {BaseTables.USERS}"))
                    result["users_total"] = int(u_total.scalar() or 0)
                except Exception:
                    pass

                try:
                    u_active = await session.execute(
                        text(f"SELECT COUNT(*) FROM {BaseTables.USERS} WHERE is_active = TRUE")
                    )
                    result["users_active"] = int(u_active.scalar() or 0)
                except Exception:
                    result["users_active"] = result["users_total"]

                try:
                    r_total = await session.execute(text(f"SELECT COUNT(*) FROM {BaseTables.ROLES}"))
                    result["roles_count"] = int(r_total.scalar() or 0)
                except Exception:
                    pass

                # Anonymized stats for local servers managed by this central instance (zero PII)
                if not self.is_local_mode():
                    try:
                        import json as _json
                        ls_rows = await session.execute(
                            text(
                                f"SELECT status, last_heartbeat_at, last_sync_at, installed_modules "
                                f"FROM {BaseTables.LOCAL_SERVERS}"
                            )
                        )
                        all_ls = ls_rows.fetchall()
                        cutoff_30d = _utc_now() - timedelta(days=30)
                        ls_active = 0
                        ls_online_30d = 0
                        ls_modules: dict[str, int] = {}
                        for row in all_ls:
                            st = str(row[0] or "").lower()
                            if st == "active":
                                ls_active += 1
                            hb = row[1] or row[2]
                            if hb is not None:
                                hb_dt = hb if isinstance(hb, datetime) else _parse_iso(str(hb))
                                if hb_dt is not None:
                                    if hb_dt.tzinfo is None:
                                        hb_dt = hb_dt.replace(tzinfo=timezone.utc)
                                    if hb_dt >= cutoff_30d:
                                        ls_online_30d += 1
                            raw_mods = row[3]
                            if raw_mods:
                                try:
                                    parsed_mods = _json.loads(raw_mods) if isinstance(raw_mods, str) else raw_mods
                                    if isinstance(parsed_mods, list):
                                        for m in parsed_mods:
                                            m_name = m.get("name") if isinstance(m, dict) else str(m)
                                            m_name = str(m_name or "").strip()
                                            if m_name:
                                                ls_modules[m_name] = ls_modules.get(m_name, 0) + 1
                                except Exception:
                                    pass
                        result["local_instances"] = {
                            "total": len(all_ls),
                            "active": ls_active,
                            "online_30d": ls_online_30d,
                            "modules": ls_modules,
                        }
                    except Exception:
                        pass
        except Exception:
            pass

        return result

    async def collect_payload(self) -> dict[str, Any]:
        """
        Construit le rapport télémétrique strictement anonymisé (zéro PII / zéro donnée métier).
        """
        instance_uuid = await self.get_instance_uuid()
        now = _utc_now()
        repo = self._repo()

        # 1. Core info
        base_infos = {}
        try:
            base_infos = self.app.module_manager.get_module_infos("base") or {}
        except Exception:
            base_infos = {}
        core_version = str(
            base_infos.get("version") or getattr(self.app.config, "APP_VERSION", "1.0.0") or "1.0.0"
        )
        distribution_mode = str(
            getattr(self.app.config, "SERVER_MODE", None)
            or getattr(self.app.config, "TYPE_DISTRIBUTION", "central")
            or "central"
        ).lower()
        supervision_mode = str(getattr(self.app, "supervision_mode", "standalone") or "standalone")
        booted_mode = str(getattr(self.app, "booted_mode", "unknown") or "unknown")
        docker_flag = bool(is_docker(self.app))

        # 2. Environment info
        platform_info = HubClientService.get_system_platform_info()
        hw_metrics = await asyncio.to_thread(self._collect_hardware_metrics_sync)
        db_usage = await self._collect_db_and_usage_counts()

        db_provider = str(getattr(self.app.config, "DB_PROVIDER", "postgresql") or "postgresql").lower()
        cache_backend = str(
            await repo.get_setting("active_cache_service")
            or getattr(self.app.config, "CACHE_BACKEND", "local_memory")
            or "local_memory"
        )
        task_backend = str(
            await repo.get_setting("active_task_service")
            or getattr(self.app.config, "TASK_BACKEND", "internal")
            or "internal"
        )

        # 3. Usage preferences & Installed Languages in base/langs/ (non-PII)
        default_language = str(await repo.get_setting("default_language", "fr") or "fr").lower()

        def _scan_base_langs_sync() -> tuple[list[str], list[dict[str, Any]]]:
            import json as _json
            from pathlib import Path

            cfg_base = getattr(getattr(self.app, "config", None), "PATH_DIR_BASE_MODULE", None)
            langs_root = (Path(cfg_base) / "langs") if cfg_base else (Path(__file__).resolve().parent.parent / "langs")
            if not langs_root.is_dir():
                langs_root = Path(__file__).resolve().parent.parent / "langs"

            lang_meta: dict[str, dict[str, Any]] = {}
            if langs_root.is_dir():
                for child in sorted(langs_root.iterdir(), key=lambda p: p.name.lower()):
                    if not child.is_dir() or child.name.startswith(".") or child.name.startswith("_"):
                        continue
                    code = child.name.strip().lower()[:16]
                    name = code.upper()
                    native_name = name
                    infos_file = child / "infos.json"
                    if infos_file.is_file():
                        try:
                            meta = _json.loads(infos_file.read_text(encoding="utf-8"))
                            if isinstance(meta, dict):
                                code = str(meta.get("code") or code).strip().lower()[:16]
                                name = str(meta.get("name") or name)[:80]
                                native_name = str(meta.get("native_name") or name)[:80]
                        except Exception:
                            pass
                    lang_meta[code] = {
                        "code": code,
                        "name": name,
                        "native_name": native_name,
                        "is_default": code == default_language,
                    }

            if default_language and default_language not in lang_meta:
                lang_meta[default_language] = {
                    "code": default_language,
                    "name": default_language.upper(),
                    "native_name": default_language.upper(),
                    "is_default": True,
                }

            all_codes = sorted(lang_meta.keys())
            details = [lang_meta[c] for c in all_codes]
            return all_codes, details

        try:
            installed_languages, languages_detail = await asyncio.to_thread(_scan_base_langs_sync)
        except Exception:
            installed_languages = [default_language]
            languages_detail = [{
                "code": default_language,
                "name": default_language.upper(),
                "native_name": default_language.upper(),
                "is_default": True,
            }]

        # 4. Installed & Active modules
        modules_list: list[dict[str, Any]] = []
        try:
            raw_modules = self.app.module_manager.list_modules() or []
            for mod in raw_modules:
                mod_name = mod.get("name")
                if not mod_name:
                    continue
                infos = mod.get("infos") if isinstance(mod.get("infos"), dict) else {}
                version = str(infos.get("version") or mod.get("version") or "0.0.0")
                is_active = bool(mod.get("enabled", False) or mod.get("is_active", False))
                is_system = (
                    mod_name == "base"
                    or infos.get("type_distribution") == "core"
                    or bool(mod.get("is_system", False))
                )
                ns = ModuleManager.parse_module_namespace(mod_name)
                publisher = ns.get("publisher") or ("melodi" if mod_name == "base" else "unknown")
                modules_list.append({
                    "name": mod_name,
                    "publisher": publisher,
                    "version": version,
                    "is_active": is_active,
                    "is_system": is_system,
                })
        except Exception:
            pass

        modules_installed_count = len(modules_list)
        modules_active_count = sum(1 for m in modules_list if m["is_active"])

        return {
            "schema_version": self.SCHEMA_VERSION,
            "instance_uuid": instance_uuid,
            "reported_at": now.isoformat(),
            "core": {
                "version": core_version,
                "distribution_mode": distribution_mode,
                "supervision_mode": supervision_mode,
                "booted_mode": booted_mode,
                "is_docker": docker_flag,
            },
            "environment": {
                "os": platform_info.get("target_platform", "unknown"),
                "os_display": platform_info.get("os_display", platform.system()),
                "arch": platform_info.get("arch", platform.machine() or "unknown"),
                "python_version": platform.python_version(),
                "db_provider": db_provider,
                "db_version": db_usage.get("db_version"),
                "cpu_cores_logical": hw_metrics.get("cpu_cores_logical"),
                "ram_total_gb": hw_metrics.get("ram_total_gb"),
                "disk_total_gb": hw_metrics.get("disk_total_gb"),
                "cache_backend": cache_backend,
                "task_backend": task_backend,
            },
            "usage": {
                "users_total": db_usage.get("users_total", 0),
                "users_active": db_usage.get("users_active", 0),
                "roles_count": db_usage.get("roles_count", 0),
                "default_language": default_language,
                "installed_languages": installed_languages,
                "languages_detail": languages_detail,
                "local_instances": db_usage.get("local_instances", {"total": 0, "active": 0, "online_30d": 0, "modules": {}}),
                "uptime_process_seconds": hw_metrics.get("uptime_process_seconds", 0),
                "uptime_system_seconds": hw_metrics.get("uptime_system_seconds", 0),
                "db_size_mb": db_usage.get("db_size_mb"),
            },
            "counters": {
                "modules_installed_count": modules_installed_count,
                "modules_active_count": modules_active_count,
            },
            "modules": modules_list,
        }

    async def send_report(self, force: bool = False) -> dict[str, Any]:
        """
        Collecte et envoie le rapport télémétrique au serveur MELODI Hub configuré.
        Ne lève jamais d'exception non interceptée.
        """
        block_reason = self.get_block_reason()
        if block_reason is not None:
            return {"status": "blocked", "error": block_reason}

        if not force and not await self.is_enabled():
            return {"status": "disabled", "message": "La télémétrie est désactivée sur cette instance."}

        can_send, cooldown_reason = await self.can_send_manual()
        if not can_send:
            return {
                "status": "cooldown",
                "error": cooldown_reason,
                "next_send_at": await self._repo().get_setting(self.SETTING_NEXT_SEND_AT, ""),
            }

        hub_client = HubClientService(self.module)
        hub_url = await hub_client.get_hub_url()
        endpoint = f"{hub_url}/api/melodi_hub/v1/telemetry/report"
        headers = await hub_client.get_auth_headers()
        headers["Content-Type"] = "application/json"

        payload = await self.collect_payload()
        now = _utc_now()
        repo = self._repo()

        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:
                res = await client.post(endpoint, json=payload)
                if res.status_code in (200, 201):
                    next_send = self.compute_next_send_at(now=now)
                    await repo.set_setting(self.SETTING_LAST_SENT_AT, now.isoformat())
                    await repo.set_setting(self.SETTING_NEXT_SEND_AT, next_send.isoformat())
                    await repo.set_setting(self.SETTING_LAST_STATUS, "success")
                    await repo.set_setting(self.SETTING_LAST_ERROR, "")
                    return {
                        "status": "success",
                        "message": "Statistiques anonymisées envoyées avec succès à MELODI Hub.",
                        "sent_at": now.isoformat(),
                        "next_send_at": next_send.isoformat(),
                        "hub_url": hub_url,
                    }

                err_msg = f"Le Hub a répondu HTTP {res.status_code}"
                try:
                    err_body = res.json()
                    if isinstance(err_body, dict) and err_body.get("error"):
                        err_msg = str(err_body["error"])
                except Exception:
                    pass
                retry_at = self.compute_retry_send_at(now=now)
                await repo.set_setting(self.SETTING_NEXT_SEND_AT, retry_at.isoformat())
                await repo.set_setting(self.SETTING_LAST_STATUS, "error")
                await repo.set_setting(self.SETTING_LAST_ERROR, err_msg[:300])
                return {
                    "status": "error",
                    "error": err_msg,
                    "next_send_at": retry_at.isoformat(),
                    "hub_url": hub_url,
                }
        except Exception as e:
            err_msg = f"Impossible de contacter MELODI Hub ({hub_url}) : {str(e)}"
            retry_at = self.compute_retry_send_at(now=now)
            await repo.set_setting(self.SETTING_NEXT_SEND_AT, retry_at.isoformat())
            await repo.set_setting(self.SETTING_LAST_STATUS, "error")
            await repo.set_setting(self.SETTING_LAST_ERROR, err_msg[:300])
            return {
                "status": "error",
                "error": err_msg,
                "next_send_at": retry_at.isoformat(),
                "hub_url": hub_url,
            }

    async def run_scheduler_loop(self) -> None:
        """
        Boucle de fond asynchrone :
        1. Attend un délai aléatoire après le démarrage (30 à 120s).
        2. Vérifie si un envoi est dû (premier démarrage ou échéance aléatoire 2-7j dépassée).
        3. Vérifie ensuite toutes les heures sans bloquer la boucle d'événements.
        """
        try:
            startup_delay = random.randint(self.STARTUP_JITTER_MIN_SECONDS, self.STARTUP_JITTER_MAX_SECONDS)
            await asyncio.sleep(startup_delay)

            while True:
                try:
                    if await self.is_send_due():
                        await self.send_report(force=False)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    print(f"[MELODI Telemetry] Background send warning: {exc}")

                await asyncio.sleep(self.SCHEDULER_POLL_SECONDS)
        except asyncio.CancelledError:
            return


__all__ = ["TelemetryService"]
