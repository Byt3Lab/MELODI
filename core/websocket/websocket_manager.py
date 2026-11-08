from __future__ import annotations

import asyncio
import logging
import httpx
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from core import Application

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Client manager for real-time WebSocket communication.
    Exclusively delegates WebSocket connections and message fanout
    to the standalone `melodi_websocket` microservice using `httpx`.
    """

    def __init__(self, app: "Application", *args, **kwargs) -> None:
        self.app = app
        self._is_available: bool = False
        self._status: dict | None = None
        self._monitor_task: asyncio.Task | None = None
        self._monitor_interval: float = 10.0
        self._callbacks_available: list[Any] = []
        self._callbacks_unavailable: list[Any] = []

    @property
    def is_available(self) -> bool:
        """Retourne True si le service WebSocket est actuellement joignable et actif."""
        return self._is_available

    @property
    def status(self) -> dict | None:
        """
        Retourne le statut de la connexion au socket UNIQUEMENT lorsque le service est disponible.
        Retourne None lorsque le service est indisponible.
        """
        if not self._is_available:
            return None
        return self._status

    @property
    def connection_status(self) -> dict | None:
        """Alias pour status."""
        return self.status

    def _get_target_url(self, path: str = "/internal/broadcast") -> tuple[str, str]:
        """Resolves target service URL and secret key."""
        import os
        host = (
            os.environ.get("MELODI_WEBSOCKET_HOST")
            or os.environ.get("WEBSOCKET_HOST")
            or getattr(self.app.config, "WEBSOCKET_HOST", "127.0.0.1")
            or "127.0.0.1"
        )
        port = (
            os.environ.get("MELODI_WEBSOCKET_PORT")
            or os.environ.get("WEBSOCKET_PORT")
            or getattr(self.app, "websocket_port", None)
        )
        if not port and getattr(self.app, "running_port", None):
            port = self.app.running_port + 2
        port = int(port or 8002)

        secret = (
            os.environ.get("MELODI_WEBSOCKET_SECRET")
            or os.environ.get("WEBSOCKET_SECRET")
            or getattr(self.app, "websocket_secret", None)
            or "melodi_ws_secret_456"
        )
        return f"http://{host}:{port}{path}", secret

    async def emit(
        self,
        event: str,
        data: dict | None = None,
        user_ids: list[str | int] | None = None,
        channels: list[str] | None = None
    ) -> bool:
        """
        Emits a real-time event to the `melodi_websocket` service using `httpx.AsyncClient`.

        Parameters
        ----------
        event:
            Name of the event (e.g. "stock_updated", "notification").
        data:
            Payload dictionary.
        user_ids:
            Optional list of target user IDs.
        channels:
            Optional list of target channel names.
        """
        ws_mode = getattr(self.app.config, "WEBSOCKET_MODE", "native")
        if ws_mode == "custom_module":
            target_module = getattr(self.app.config, "CUSTOM_WEBSOCKET_MODULE", "")
            if target_module:
                payload = {
                    "event": event,
                    "data": data or {},
                    "user_ids": [str(u) for u in user_ids] if user_ids else None,
                    "channels": channels,
                    "server_url": getattr(self.app.config, "CUSTOM_WEBSOCKET_URL", "")
                }
                try:
                    res = await self.app.hook_manager.action.execute(target_module, "websocket_emit", payload)
                    return bool(res)
                except Exception as exc:
                    logger.warning("[WebSocketManager] Error executing custom websocket_emit on %s: %s", target_module, exc)
                    return False

        url, secret = self._get_target_url("/internal/broadcast")

        payload = {
            "event": event,
            "data": data or {}
        }
        if user_ids:
            payload["user_ids"] = [str(u) for u in user_ids]
        if channels:
            payload["channels"] = channels

        headers = {
            "Content-Type": "application/json",
            "X-Internal-Secret": secret
        }

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    logger.debug("[WebSocketManager] Emitted '%s' to melodi_websocket service at %s", event, url)
                    return True
                else:
                    logger.warning("[WebSocketManager] melodi_websocket at %s returned status %s: %s", url, response.status_code, response.text)
                    return False
        except Exception as exc:
            logger.warning("[WebSocketManager] Error emitting '%s' to melodi_websocket at %s: %s", event, url, exc)
            # Déclencher une vérification d'état asynchrone si une boucle d'événements tourne
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self.check_availability())
            except RuntimeError:
                pass
            return False

    async def check_health(self) -> dict | None:
        """Checks health status of `melodi_websocket` service using `httpx.AsyncClient`."""
        url, _ = self._get_target_url("/internal/health")
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    return response.json()
                logger.debug("[WebSocketManager] Health check for melodi_websocket at %s returned status %s", url, response.status_code)
                return None
        except Exception as exc:
            logger.debug("[WebSocketManager] Health check failed for melodi_websocket at %s: %s", url, exc)
            return None

    async def check_availability(self) -> bool:
        """
        Interroge l'état de santé du service WebSocket, met à jour l'état interne
        et émet les événements correspondants lors d'un changement de disponibilité.
        """
        health = await self.check_health()
        now_available = health is not None
        prev_available = self._is_available

        if now_available:
            url, _ = self._get_target_url("/internal/broadcast")
            host = (
                getattr(self.app.config, "WEBSOCKET_HOST", None)
                if self.app and hasattr(self.app, "config")
                else "127.0.0.1"
            ) or "127.0.0.1"
            port = (
                getattr(self.app, "websocket_port", None)
                if self.app
                else 8002
            ) or 8002
            ws_mode = (
                getattr(self.app.config, "WEBSOCKET_MODE", "native")
                if self.app and hasattr(self.app, "config")
                else "native"
            )

            import datetime
            self._status = {
                "available": True,
                "status": "connected",
                "mode": ws_mode,
                "host": host,
                "port": port,
                "broadcast_url": url,
                "details": health,
                "checked_at": datetime.datetime.now().isoformat()
            }
            self._is_available = True

            if not prev_available:
                await self._emit_state_change(available=True)
        else:
            self._is_available = False
            self._status = None

            if prev_available:
                await self._emit_state_change(available=False)

        return self._is_available

    async def _emit_state_change(self, available: bool) -> None:
        """
        Émet les événements inter-modules et exécute les callbacks enregistrés.
        """
        event_name = "websocket.available" if available else "websocket.unavailable"
        payload = self.status if available else {
            "available": False,
            "status": None,
            "reason": "Service WebSocket injoignable ou déconnecté"
        }

        # 1. Événement inter-module via HookManager
        if self.app and hasattr(self.app, "hook_manager") and hasattr(self.app.hook_manager, "event_listener"):
            try:
                await self.app.hook_manager.event_listener.notify("base", event_name, payload)
            except Exception as exc:
                logger.debug("[WebSocketManager] Failed to notify base event_listener for %s: %s", event_name, exc)
            try:
                await self.app.hook_manager.event_listener.notify("core", event_name, payload)
            except Exception as exc:
                logger.debug("[WebSocketManager] Failed to notify core event_listener for %s: %s", event_name, exc)

        # 2. EventBus persistant si présent
        if self.app and hasattr(self.app, "event_bus") and self.app.event_bus:
            try:
                await self.app.event_bus.publish("base", event_name, payload)
            except Exception as exc:
                logger.debug("[WebSocketManager] Failed to publish on event_bus for %s: %s", event_name, exc)

        # 3. Callbacks Python directs enregistrés
        callbacks = list(self._callbacks_available if available else self._callbacks_unavailable)
        for cb in callbacks:
            try:
                if asyncio.iscoroutinefunction(cb):
                    asyncio.create_task(cb(payload))
                else:
                    cb(payload)
            except Exception as exc:
                logger.error("[WebSocketManager] Error executing callback for %s: %s", event_name, exc)

    def on_available(self, callback: Any) -> None:
        """Enregistre un callback appelé dès que le service WebSocket devient disponible."""
        if callback not in self._callbacks_available:
            self._callbacks_available.append(callback)

    def on_unavailable(self, callback: Any) -> None:
        """Enregistre un callback appelé dès que le service WebSocket devient indisponible."""
        if callback not in self._callbacks_unavailable:
            self._callbacks_unavailable.append(callback)

    def start_monitoring(self, interval: float = 10.0) -> None:
        """Démarre la boucle de vérification périodique de l'état du service WebSocket."""
        self._monitor_interval = interval
        if self._monitor_task is None or self._monitor_task.done():
            try:
                loop = asyncio.get_running_loop()
                self._monitor_task = loop.create_task(self._monitor_loop())
            except RuntimeError:
                pass

    def stop_monitoring(self) -> None:
        """Arrête la tâche de surveillance en arrière-plan."""
        if self._monitor_task and not self._monitor_task.done():
            self._monitor_task.cancel()
            self._monitor_task = None

    async def _monitor_loop(self) -> None:
        """Boucle de surveillance périodique en arrière-plan."""
        while True:
            try:
                await self.check_availability()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug("[WebSocketManager] Error in monitor loop: %s", exc)
            await asyncio.sleep(self._monitor_interval)

    async def broadcast(
        self,
        message: str | dict | None = None,
        data: dict | None = None,
        user_ids: list[str | int] | None = None,
        channels: list[str] | None = None,
        event: str | None = None,
        **kwargs
    ) -> bool:
        """
        Broadcasts an event to all clients or specified targets via `melodi_websocket`.
        Accepts (message, data), (event, data), dict payloads, or keyword arguments.
        """
        event_name = event or (message if isinstance(message, str) else None)
        if isinstance(message, dict):
            event_name = message.get("event") or message.get("type") or event or "broadcast"
            event_data = message.get("data") if "data" in message else (data or message)
            return await self.emit(event=event_name, data=event_data, user_ids=user_ids, channels=channels)
        elif event_name:
            return await self.emit(event=event_name, data=data or {}, user_ids=user_ids, channels=channels)
        else:
            return await self.emit(event="broadcast", data={"message": message} if message else (data or {}), user_ids=user_ids, channels=channels)

    async def send_to_user(self, user_id: str | int, event: str, data: dict | None = None) -> bool:
        """Sends an event directly to a specific user via `melodi_websocket`."""
        return await self.emit(event=event, data=data, user_ids=[user_id])

    async def send_to_channel(self, channel: str, event: str, data: dict | None = None) -> bool:
        """Sends an event to a subscribed channel via `melodi_websocket`."""
        return await self.emit(event=event, data=data, channels=[channel])

    # Backward compatibility helpers
    async def send_message_to_all_clients(self, message: str | dict) -> bool:
        return await self.broadcast(message)

    async def send_message_to_client(self, user_id: str | int, message: str | dict) -> bool:
        if isinstance(message, dict):
            event_name = message.get("event") or "direct_message"
            return await self.send_to_user(user_id=user_id, event=event_name, data=message)
        return await self.send_to_user(user_id=user_id, event="direct_message", data={"message": message})

    async def send_to(self, user_id: str | int, message: str | dict) -> bool:
        return await self.send_message_to_client(user_id, message)

    def register_function(self, module_name: str, function_name: str, handler: Any) -> None:
        logger.debug("[WebSocketManager] Register function called for %s.%s", module_name, function_name)

    def start(self) -> None:
        """Initialise le gestionnaire et démarre la surveillance périodique de disponibilité."""
        logger.info("[WebSocketManager] Initialized. Monitoring WebSocket service availability.")
        self.start_monitoring(interval=self._monitor_interval)

    def stop(self) -> None:
        """Arrête la surveillance en arrière-plan."""
        logger.info("[WebSocketManager] Stopping WebSocketManager monitoring.")
        self.stop_monitoring()