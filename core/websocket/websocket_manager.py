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
        """No-op. The melodi_websocket service runs on its own process."""
        logger.info("[WebSocketManager] Initialized. WebSocket connections are handled by the melodi_websocket service.")