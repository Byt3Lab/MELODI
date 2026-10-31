"""
Tests for WebSocketManager in core/websocket/websocket_manager.py.
Tests the HTTP client communication with the standalone melodi_websocket microservice.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from core.websocket.websocket_manager import WebSocketManager


class MockApp:
    def __init__(self):
        self.config = MagicMock()
        self.config.WEBSOCKET_HOST = "127.0.0.1"
        self.config.WEBSOCKET_MODE = "native"
        self.websocket_port = 8002
        self.websocket_secret = "test_secret_123"
        self.running_port = 3000


@pytest.mark.anyio
async def test_target_url_resolution():
    app = MockApp()
    manager = WebSocketManager(app=app)
    url, secret = manager._get_target_url("/internal/broadcast")
    assert url == "http://127.0.0.1:8002/internal/broadcast"
    assert secret == "test_secret_123"


@pytest.mark.anyio
async def test_target_url_resolution_with_env(monkeypatch):
    monkeypatch.setenv("MELODI_WEBSOCKET_HOST", "ws-service.internal")
    monkeypatch.setenv("MELODI_WEBSOCKET_PORT", "9999")
    monkeypatch.setenv("MELODI_WEBSOCKET_SECRET", "custom_secret_xyz")

    app = MockApp()
    manager = WebSocketManager(app=app)
    url, secret = manager._get_target_url("/internal/broadcast")
    assert url == "http://ws-service.internal:9999/internal/broadcast"
    assert secret == "custom_secret_xyz"


@pytest.mark.anyio
async def test_broadcast_calls_emit():
    app = MockApp()
    manager = WebSocketManager(app=app)
    manager.emit = AsyncMock(return_value=True)

    res = await manager.broadcast("notification", {"text": "hello"}, user_ids=["u1"])
    assert res is True
    manager.emit.assert_awaited_once_with(
        event="notification",
        data={"text": "hello"},
        user_ids=["u1"],
        channels=None
    )


@pytest.mark.anyio
async def test_send_to_user():
    app = MockApp()
    manager = WebSocketManager(app=app)
    manager.emit = AsyncMock(return_value=True)

    res = await manager.send_to_user(123, "user_alert", {"msg": "hi"})
    assert res is True
    manager.emit.assert_awaited_once_with(
        event="user_alert",
        data={"msg": "hi"},
        user_ids=[123]
    )


@pytest.mark.anyio
async def test_send_to_channel():
    app = MockApp()
    manager = WebSocketManager(app=app)
    manager.emit = AsyncMock(return_value=True)

    res = await manager.send_to_channel("chat_room", "chat_msg", {"content": "salut"})
    assert res is True
    manager.emit.assert_awaited_once_with(
        event="chat_msg",
        data={"content": "salut"},
        channels=["chat_room"]
    )


@pytest.mark.anyio
async def test_emit_http_success():
    app = MockApp()
    manager = WebSocketManager(app=app)

    mock_response = MagicMock()
    mock_response.status_code = 200

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.return_value = mock_response
        mock_client_cls.return_value = mock_client

        res = await manager.emit("test_event", {"key": "val"})
        assert res is True
        mock_client.post.assert_awaited_once()


@pytest.mark.anyio
async def test_check_health():
    app = MockApp()
    manager = WebSocketManager(app=app)

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"status": "ok", "service": "melodi_websocket"}

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = mock_response
        mock_client_cls.return_value = mock_client

        health = await manager.check_health()
        assert health == {"status": "ok", "service": "melodi_websocket"}


@pytest.mark.anyio
async def test_check_health_scalable_mode():
    app = MockApp()
    manager = WebSocketManager(app=app)

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "status": "ok",
        "service": "melodi_websocket",
        "scale_mode": "scalable",
        "redis_status": "connected",
        "node_id": "node_abc123"
    }

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = mock_response
        mock_client_cls.return_value = mock_client

        health = await manager.check_health()
        assert health["scale_mode"] == "scalable"
        assert health["redis_status"] == "connected"
        assert health["node_id"] == "node_abc123"
