from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time
import uuid
from typing import Any, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from core.application import Application

logger = logging.getLogger("core.deployment.restart_coordinator")


class RestartCoordinator:
    """
    Coordonne les redémarrages entre plusieurs nœuds MELODI en mode 'advanced'
    via un canal Redis Pub/Sub natif (alternative légère au superviseur externe).
    """

    DEFAULT_CHANNEL = "melodi:cluster:restart"

    def __init__(self, app: Application):
        self.app = app
        self.channel = os.environ.get("MELODI_RESTART_CHANNEL", self.DEFAULT_CHANNEL).strip() or self.DEFAULT_CHANNEL
        self._listener_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self._running = False

    def _get_redis_params(self) -> Dict[str, Any]:
        cfg = getattr(self.app, "config", None)
        host = os.environ.get("MELODI_REDIS_HOST") or getattr(cfg, "REDIS_HOST", "localhost") or "localhost"
        port_raw = os.environ.get("MELODI_REDIS_PORT") or getattr(cfg, "REDIS_PORT", 6379) or 6379
        try:
            port = int(str(port_raw).strip())
        except (ValueError, TypeError):
            port = 6379
        password = os.environ.get("MELODI_REDIS_PASSWORD") or getattr(cfg, "REDIS_PASSWORD", None) or None
        db_raw = os.environ.get("MELODI_REDIS_DB") or getattr(cfg, "REDIS_DB", 0) or 0
        try:
            db = int(str(db_raw).strip())
        except (ValueError, TypeError):
            db = 0
        return {"host": host, "port": port, "password": password, "db": db}

    async def start(self) -> bool:
        if self._running and self._listener_task and not self._listener_task.done():
            return True
        self._stop_event.clear()
        self._running = True
        self._listener_task = asyncio.create_task(self._listen_loop(), name="melodi-restart-coordinator")
        logger.info(f"[MELODI] RestartCoordinator démarré sur le canal Redis '{self.channel}'.")
        return True

    async def stop(self) -> None:
        self._running = False
        self._stop_event.set()
        if self._listener_task and not self._listener_task.done():
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
        self._listener_task = None

    async def broadcast_restart(self, reason: str = "manual", delay: float = 0.5) -> Dict[str, Any]:
        """Publie une demande de redémarrage synchronisé à tous les nœuds abonnés."""
        try:
            import redis.asyncio as aioredis
        except Exception as exc:
            return {"broadcasted": False, "error": f"redis.asyncio indisponible: {exc}"}

        params = self._get_redis_params()
        payload = {
            "restart_id": uuid.uuid4().hex,
            "origin_boot_id": getattr(self.app, "boot_id", ""),
            "reason": reason,
            "delay": max(0.2, float(delay)),
            "requested_at": time.time(),
        }
        client = None
        try:
            client = aioredis.Redis(**params, socket_connect_timeout=2.0, socket_timeout=2.0)
            subscribers = await client.publish(self.channel, json.dumps(payload))
            logger.info(
                f"[MELODI] Signal de redémarrage publié sur '{self.channel}' "
                f"(restart_id={payload['restart_id']}, destinataires={subscribers})."
            )
            return {
                "broadcasted": True,
                "channel": self.channel,
                "restart_id": payload["restart_id"],
                "subscribers": int(subscribers or 0),
            }
        except Exception as exc:
            logger.error(f"[MELODI] Impossible de diffuser le signal de redémarrage sur Redis : {exc}")
            return {"broadcasted": False, "error": str(exc)}
        finally:
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass

    async def handle_message(self, raw_data: Any) -> bool:
        """Traite un message reçu sur le canal Redis Pub/Sub. Retourne True si un restart local est planifié."""
        if isinstance(raw_data, bytes):
            raw_data = raw_data.decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
        except Exception:
            return False
        if not isinstance(payload, dict):
            return False

        origin_boot_id = str(payload.get("origin_boot_id") or "")
        local_boot_id = str(getattr(self.app, "boot_id", "") or "")
        if origin_boot_id and local_boot_id and origin_boot_id == local_boot_id:
            # Le nœud initiateur planifie déjà son propre redémarrage local
            return False

        base_delay = float(payload.get("delay") or 0.5)
        # Jitter pour lisser le redémarrage entre nœuds (rolling restart)
        staggered_delay = max(0.3, base_delay + random.uniform(0.5, 2.5))
        logger.warning(
            f"[MELODI] Redémarrage synchronisé reçu (restart_id={payload.get('restart_id')}, "
            f"origin={origin_boot_id}) — redémarrage local dans {staggered_delay:.2f}s."
        )
        self.app.schedule_restart(delay=staggered_delay, broadcast=False)
        return True

    async def _listen_loop(self) -> None:
        backoff = 1.0
        while self._running and not self._stop_event.is_set():
            client = None
            pubsub = None
            try:
                import redis.asyncio as aioredis

                params = self._get_redis_params()
                client = aioredis.Redis(**params, socket_connect_timeout=3.0)
                pubsub = client.pubsub()
                await pubsub.subscribe(self.channel)
                backoff = 1.0

                while self._running and not self._stop_event.is_set():
                    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                    if msg and msg.get("type") == "message":
                        await self.handle_message(msg.get("data"))
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning(f"[MELODI] RestartCoordinator déconnecté de Redis ({exc}), reconnexion dans {backoff:.0f}s...")
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
                except asyncio.TimeoutError:
                    pass
                backoff = min(30.0, backoff * 2.0)
            finally:
                if pubsub is not None:
                    try:
                        await pubsub.unsubscribe(self.channel)
                        await pubsub.aclose()
                    except Exception:
                        pass
                if client is not None:
                    try:
                        await client.aclose()
                    except Exception:
                        pass
