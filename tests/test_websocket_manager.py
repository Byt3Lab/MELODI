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


@pytest.mark.anyio
async def test_availability_initial_state():
    app = MockApp()
    manager = WebSocketManager(app=app)
    assert manager.is_available is False
    assert manager.status is None
    assert manager.connection_status is None


@pytest.mark.anyio
async def test_check_availability_success_emits_event():
    app = MockApp()
    app.hook_manager = MagicMock()
    app.hook_manager.event_listener = MagicMock()
    app.hook_manager.event_listener.notify = AsyncMock()

    manager = WebSocketManager(app=app)

    callback_called = []
    manager.on_available(lambda data: callback_called.append(data))

    mock_health = {"status": "ok", "service": "melodi_websocket"}
    with patch.object(manager, "check_health", new_callable=AsyncMock) as mock_check:
        mock_check.return_value = mock_health

        is_avail = await manager.check_availability()
        assert is_avail is True
        assert manager.is_available is True

        # Le statut est accessible UNIQUEMENT quand disponible
        status = manager.status
        assert status is not None
        assert status["available"] is True
        assert status["status"] == "connected"
        assert status["port"] == 8002
        assert status["details"] == mock_health

        # Vérifier que l'événement websocket.available a été émis sur hook_manager.event_listener
        assert app.hook_manager.event_listener.notify.await_count >= 1
        calls = [c.args for c in app.hook_manager.event_listener.notify.await_args_list]
        assert ("base", "websocket.available", status) in calls
        assert ("core", "websocket.available", status) in calls

        # Callback direct exécuté
        assert len(callback_called) == 1
        assert callback_called[0] == status


@pytest.mark.anyio
async def test_check_availability_failure_clears_status_and_emits_unavailable():
    app = MockApp()
    app.hook_manager = MagicMock()
    app.hook_manager.event_listener = MagicMock()
    app.hook_manager.event_listener.notify = AsyncMock()

    manager = WebSocketManager(app=app)

    unavailable_callbacks = []
    manager.on_unavailable(lambda data: unavailable_callbacks.append(data))

    # 1. Établir d'abord l'état disponible
    with patch.object(manager, "check_health", new_callable=AsyncMock) as mock_check:
        mock_check.return_value = {"status": "ok"}
        await manager.check_availability()
        assert manager.is_available is True
        assert manager.status is not None

    app.hook_manager.event_listener.notify.reset_mock()

    # 2. Simuler coupure du service (check_health renvoie None)
    with patch.object(manager, "check_health", new_callable=AsyncMock) as mock_check:
        mock_check.return_value = None

        is_avail = await manager.check_availability()
        assert is_avail is False
        assert manager.is_available is False

        # Exigence stricte : le statut de connexion doit être None quand indisponible !
        assert manager.status is None
        assert manager.connection_status is None

        # Vérifier que l'événement websocket.unavailable a été émis
        calls = [c.args for c in app.hook_manager.event_listener.notify.await_args_list]
        events_emitted = [args[1] for args in calls]
        assert "websocket.unavailable" in events_emitted

        # Callback direct exécuté
        assert len(unavailable_callbacks) == 1
        assert unavailable_callbacks[0]["available"] is False
        assert unavailable_callbacks[0]["status"] is None


@pytest.mark.anyio
async def test_state_change_debounce_no_redundant_events():
    app = MockApp()
    app.hook_manager = MagicMock()
    app.hook_manager.event_listener = MagicMock()
    app.hook_manager.event_listener.notify = AsyncMock()

    manager = WebSocketManager(app=app)

    with patch.object(manager, "check_health", new_callable=AsyncMock) as mock_check:
        mock_check.return_value = {"status": "ok"}

        # Premier check -> transition False -> True -> émission
        await manager.check_availability()
        assert app.hook_manager.event_listener.notify.await_count == 2  # base et core

        # Deuxième check identique -> pas de ré-émission
        await manager.check_availability()
        assert app.hook_manager.event_listener.notify.await_count == 2

        # Troisième check avec coupure -> transition True -> False -> émission
        mock_check.return_value = None
        await manager.check_availability()
        assert app.hook_manager.event_listener.notify.await_count == 4

        # Quatrième check toujours coupé -> pas de ré-émission
        await manager.check_availability()
        assert app.hook_manager.event_listener.notify.await_count == 4


@pytest.mark.anyio
async def test_monitoring_start_and_stop():
    app = MockApp()
    manager = WebSocketManager(app=app)

    with patch.object(manager, "check_availability", new_callable=AsyncMock) as mock_avail:
        manager.start_monitoring(interval=0.05)
        assert manager._monitor_task is not None
        assert not manager._monitor_task.done()

        import asyncio
        await asyncio.sleep(0.12)
        assert mock_avail.await_count >= 1

        manager.stop_monitoring()
        assert manager._monitor_task is None


@pytest.mark.anyio
async def test_websocket_available_injected_in_response_context():
    from core.routing.response import Response
    from core.page_builder import Component, Page

    app = MockApp()
    app.module_manager = MagicMock()
    app.module_manager.modules = {}
    manager = WebSocketManager(app=app)
    app.websocket_manager = manager

    mock_mod = MagicMock()
    mock_mod.name = "base"
    mock_mod.app = app
    mock_mod.module_template_context = {}

    session = {}
    resp = Response()
    resp.session = session
    resp.set_module(mock_mod)

    # 1. When websocket is unavailable
    assert manager.is_available is False
    comp = Component("base", "test", template_str="<div>OK</div>")
    page = Page("Test", comp)
    await resp.render_page(page)
    assert resp.global_template_context.get("websocket_available") is False

    # 2. When websocket is available
    manager._is_available = True
    page2 = Page("Test2", comp)
    await resp.render_page(page2)
    assert resp.global_template_context.get("websocket_available") is True


def test_ws_status_widget_has_d_none_by_default():
    from pathlib import Path
    widget_file = Path("base/widgets/ws_status.html")
    assert widget_file.exists()
    content = widget_file.read_text(encoding="utf-8")
    # Vérifie que le conteneur du widget a bien la classe d-none par défaut
    assert 'id="ws-status" class="d-none' in content


