from __future__ import annotations

import asyncio
import json
import os
import platform
import socket
import sys
import time
from pathlib import Path
from typing import Any

import psutil
from sqlalchemy import text

from core import PATH_DIR_RACINE
from core.utils import get_local_ip


class ServerStatusService:
    """Collecte les métriques système et ERP (CPU, RAM, stockage, réseau, PostgreSQL, Python) via psutil."""

    _dir_cache: dict[str, Any] = {"ts": 0.0, "data": None}
    _DIR_CACHE_TTL = 15.0  # secondes

    def __init__(self, app=None, root_dir: str | Path | None = None):
        self.app = app
        self.root_dir = Path(root_dir or PATH_DIR_RACINE).resolve()

    @staticmethod
    def _dir_size_bytes(path: Path, exclude_names: set[str] | None = None) -> int:
        if not path.exists():
            return 0
        total = 0
        exclude = exclude_names or set()
        for root, dirs, files in os.walk(path):
            if exclude:
                dirs[:] = [d for d in dirs if d not in exclude]
            for f in files:
                try:
                    total += (Path(root) / f).stat().st_size
                except OSError:
                    pass
        return total

    def _compute_erp_disk_breakdown(self) -> dict[str, int]:
        now = time.time()
        if self._dir_cache["data"] is not None and (now - self._dir_cache["ts"]) < self._DIR_CACHE_TTL:
            return dict(self._dir_cache["data"])

        backups_dir = self.root_dir / "storage" / "backups"
        storage_dir = self.root_dir / "storage"

        backups_bytes = self._dir_size_bytes(backups_dir)
        storage_bytes = self._dir_size_bytes(storage_dir, exclude_names={"backups"})

        code_dirs = ("core", "base", "modules", "vendor", "scripts", "config")
        code_and_modules_bytes = sum(
            self._dir_size_bytes(self.root_dir / d, exclude_names={"__pycache__", ".git"})
            for d in code_dirs
        )

        data = {
            "code_and_modules_bytes": code_and_modules_bytes,
            "storage_bytes": storage_bytes,
            "backups_bytes": backups_bytes,
        }
        self._dir_cache = {"ts": now, "data": data}
        return dict(data)

    async def _query_database_stats(self) -> dict[str, Any]:
        stats: dict[str, Any] = {
            "connected": False,
            "size_bytes": 0,
            "version": None,
            "name": getattr(getattr(self.app, "config", None), "DB_NAME", None),
        }
        db = getattr(self.app, "db", None) if self.app else None
        if not db:
            return stats
        try:
            async with db.get_session() as session:
                size_res = await session.execute(text("SELECT pg_database_size(current_database())"))
                ver_res = await session.execute(text("SELECT version()"))
                name_res = await session.execute(text("SELECT current_database()"))
                stats["connected"] = True
                stats["size_bytes"] = int(size_res.scalar() or 0)
                raw_ver = str(ver_res.scalar() or "")
                stats["version"] = raw_ver.split(",")[0] if raw_ver else None
                stats["name"] = str(name_res.scalar() or stats["name"] or "")
        except Exception as e:
            stats["error"] = str(e)
        return stats

    def _read_melodi_version(self) -> str:
        for candidate in (self.root_dir / "core" / "infos.json", self.root_dir / "package.json"):
            if candidate.is_file():
                try:
                    data = json.loads(candidate.read_text(encoding="utf-8"))
                    if data.get("version"):
                        return str(data["version"])
                except Exception:
                    pass
        return "1.0.0"

    def _collect_psutil_metrics(self) -> dict[str, Any]:
        # CPU
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_freq = psutil.cpu_freq()
        try:
            load_avg = list(os.getloadavg())
        except (AttributeError, OSError):
            load_avg = []

        # Mémoire
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        proc = psutil.Process(os.getpid())
        proc_mem = proc.memory_info()

        # Disque global
        disk = psutil.disk_usage(str(self.root_dir))
        erp_disk = self._compute_erp_disk_breakdown()

        # Réseau
        net_io = psutil.net_io_counters(pernic=True) or {}
        net_addrs = psutil.net_if_addrs() or {}
        interfaces = []
        total_rx = 0
        total_tx = 0
        for iface, counters in net_io.items():
            ipv4 = None
            for addr in net_addrs.get(iface, []):
                if addr.family == socket.AF_INET:
                    ipv4 = addr.address
                    break
            total_rx += counters.bytes_recv
            total_tx += counters.bytes_sent
            interfaces.append(
                {
                    "name": iface,
                    "ipv4": ipv4,
                    "rx_bytes": counters.bytes_recv,
                    "tx_bytes": counters.bytes_sent,
                    "packets_recv": counters.packets_recv,
                    "packets_sent": counters.packets_sent,
                }
            )

        now = time.time()
        return {
            "cpu": {
                "percent": round(cpu_percent, 1),
                "cores_logical": psutil.cpu_count(logical=True) or 1,
                "cores_physical": psutil.cpu_count(logical=False) or 1,
                "freq_mhz": round(cpu_freq.current, 0) if cpu_freq else None,
                "load_avg": [round(x, 2) for x in load_avg],
            },
            "memory": {
                "total_bytes": vm.total,
                "used_bytes": vm.used,
                "available_bytes": vm.available,
                "percent": round(vm.percent, 1),
                "swap_total_bytes": swap.total,
                "swap_used_bytes": swap.used,
                "swap_percent": round(swap.percent, 1),
                "process_rss_bytes": proc_mem.rss,
            },
            "storage": {
                "mount_path": str(self.root_dir),
                "total_bytes": disk.total,
                "used_bytes": disk.used,
                "free_bytes": disk.free,
                "percent": round(disk.percent, 1),
                **erp_disk,
            },
            "network": {
                "hostname": socket.gethostname(),
                "local_ip": get_local_ip(),
                "total_rx_bytes": total_rx,
                "total_tx_bytes": total_tx,
                "interfaces": interfaces,
            },
            "uptime": {
                "system_seconds": max(0, int(now - psutil.boot_time())),
                "process_seconds": max(0, int(now - proc.create_time())),
            },
        }

    async def get_status(self) -> dict[str, Any]:
        sys_metrics, db_stats = await asyncio.gather(
            asyncio.to_thread(self._collect_psutil_metrics),
            self._query_database_stats(),
        )

        # Ajout taille BDD au breakdown stockage ERP
        storage = sys_metrics["storage"]
        storage["database_bytes"] = db_stats.get("size_bytes", 0)
        storage["erp_total_bytes"] = (
            storage["code_and_modules_bytes"]
            + storage["storage_bytes"]
            + storage["backups_bytes"]
            + storage["database_bytes"]
        )

        # Infos ERP / Runtime
        running_cfg = getattr(self.app, "running_config", {}) if self.app else {}
        mod_mgr = getattr(self.app, "module_manager", None) if self.app else None
        loaded_modules = len(getattr(mod_mgr, "modules", {}) or {}) if mod_mgr else 0
        modules_dir = self.root_dir / "modules"
        installed_modules = (
            sum(1 for d in modules_dir.iterdir() if d.is_dir() and (d / "infos.json").is_file())
            if modules_dir.is_dir()
            else loaded_modules
        )

        sys_metrics["network"]["http_port"] = running_cfg.get("port") or getattr(self.app, "running_port", None)
        sys_metrics["network"]["websocket_port"] = running_cfg.get("websocket_port") or getattr(self.app, "websocket_port", None)

        sys_metrics["database"] = db_stats
        sys_metrics["running_config"] = {
            "env": running_cfg.get("env", os.environ.get("MELODI_ENV", "dev")),
            "host": running_cfg.get("host", os.environ.get("MELODI_HOST", "0.0.0.0")),
            "port": running_cfg.get("port") or getattr(self.app, "running_port", None),
            "plateform": running_cfg.get("plateform", platform.system().lower()),
            "workers": running_cfg.get("workers", 1),
            "debug": bool(running_cfg.get("debug", False)),
        }
        sys_metrics["runtime"] = {
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "os": f"{platform.system()} {platform.release()}",
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "melodi_version": self._read_melodi_version(),
            "env": running_cfg.get("env", os.environ.get("MELODI_ENV", "dev")),
            "server_mode": getattr(getattr(self.app, "config", None), "SERVER_MODE", os.environ.get("MELODI_SERVER_MODE", "central")),
            "workers": running_cfg.get("workers", 1),
            "pid": os.getpid(),
            "modules_installed": installed_modules,
            "modules_loaded": loaded_modules,
        }
        return sys_metrics
